"""Update a stored WARN row when its state list changes the count, instead of storing a second row.

Virginia's and Florida's public lists carry ONE entry per notice and change the headcount
in place. The dedup hash contains the count, so each change was stored as a new row and the
same layoff was counted twice (Host International Orlando 92, 117 and 122 for one notice;
ten Virginia notices on 29 Dec 2026).

Scope is deliberately narrow:
  * only the sources in KNOWN_UPDATE_IN_PLACE_HOSTS (every other state lists one row per
    department or site and MUST keep every row: Meta, Amazon, CNH Burlington ...);
  * identity is company + state + site + notice date + source; Florida's list gives no notice
    date in our rows, so there the effective date stands in for it;
  * nothing changes when the site or date is missing, when the incoming batch holds two
    entries for the same site (Freight Handlers has five Lakeland sites), when more than one
    stored row matches, or when the count moves by more than half: those are logged only;
  * a row an editor (or an earlier automatic update) has touched is pinned: a later change is logged for
    a person, never applied;
  * the old count, effective date and source go into the correction log through /edit, so every
    change can be undone, and the effective date is never touched.
Mode WARN_COUNT_UPDATE: "dry" (default, log only, nothing changes), "on", "off".
"""
from __future__ import annotations

import re

KNOWN_UPDATE_IN_PLACE_HOSTS = ("virginiaworks.gov", "reactwarn.floridajobs.org")
SHARP_CHANGE = 0.5


def _norm(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def _site(row):
    match = re.search(r" in (.+?)\.? \d[\d,]* employees", str(row.get("excerpt") or ""))
    return _norm(match.group(1)) if match else ""


def _date(value):
    return str(value or "")[:10]


def amended_excerpt(excerpt, old, new):
    """The stored excerpt with its count replaced ("117 employees affected" -> "118 ..."), or None."""
    text = str(excerpt or "")
    for shown_old, shown_new in ((str(old), str(new)), (f"{old:,}", f"{new:,}")):
        pattern = rf"(?<![\d,]){re.escape(shown_old)}( employees affected)"
        if re.search(pattern, text):
            return re.sub(pattern, lambda m: shown_new + m.group(1), text, count=1)
    return None


def known_source(row):
    url = str(row.get("source_url") or "").lower()
    return any(host in url for host in KNOWN_UPDATE_IN_PLACE_HOSTS)


def _identity_date(entry, stored):
    """The notice date when both rows have one, else the effective date when both have one."""
    if _date(entry.get("announcement_date")) and _date(stored.get("announcement_date")):
        return ("notice", _date(entry["announcement_date"]), _date(stored["announcement_date"]))
    if _date(entry.get("layoff_date")) and _date(stored.get("layoff_date")):
        return ("effective", _date(entry["layoff_date"]), _date(stored["layoff_date"]))
    return None


def _same_notice(entry, stored):
    if _norm(entry.get("company_name")) != _norm(stored.get("company_name")):
        return False
    if str(entry.get("state") or "").upper() != str(stored.get("state") or "").upper():
        return False
    site_a, site_b = _site(entry), _site(stored)
    if not site_a or site_a != site_b:
        return False
    if (stored.get("source_url") or "") != (entry.get("source_url") or ""):
        return False
    ident = _identity_date(entry, stored)
    return bool(ident and ident[1] == ident[2])


def _batch_key(entry):
    return (_norm(entry.get("company_name")), str(entry.get("state") or "").upper(), _site(entry),
            _date(entry.get("announcement_date")) or _date(entry.get("layoff_date")),
            entry.get("source_url") or "")


def plan_count_updates(entries, fetch_rows):
    """Return (kept, updates, notes).

    updates: dicts {id, old_count, new_count, old_effective, source_url, entry} for entries that
    replace a stored row's count. kept: entries that go on to the normal upsert. notes: log lines.
    fetch_rows(company, state) -> stored rows, or raises (the entry is then kept).
    """
    kept, updates, notes, cache = [], [], [], {}
    batch_count = {}
    for entry in entries:
        if known_source(entry):
            batch_count[_batch_key(entry)] = batch_count.get(_batch_key(entry), 0) + 1
    for entry in entries:
        if not known_source(entry):
            kept.append(entry)
            continue
        label = (f"{entry.get('company_name')} ({entry.get('state')}, {entry.get('job_count')} jobs, "
                 f"site {_site(entry) or '?'})")
        if not _site(entry) or not (_date(entry.get("announcement_date")) or _date(entry.get("layoff_date"))):
            notes.append(f"count update: site or date missing, unchanged: {label}")
            kept.append(entry)
            continue
        if batch_count.get(_batch_key(entry), 0) > 1:
            notes.append(f"count update: several entries for the same site in this read, unchanged: {label}")
            kept.append(entry)
            continue
        key = (_norm(entry.get("company_name")), str(entry.get("state") or "").upper())
        try:
            if key not in cache:
                cache[key] = fetch_rows(entry["company_name"], entry.get("state"))
            stored = [row for row in cache[key] if _same_notice(entry, row)]
        except Exception as exc:  # noqa: BLE001 - a failed read must never lose a notice
            notes.append(f"count update: could not read {key[0]} ({type(exc).__name__}), unchanged")
            kept.append(entry)
            continue
        if not stored:
            kept.append(entry)
            continue
        if len(stored) > 1:
            notes.append(f"count update: {len(stored)} stored rows match, unchanged: {label}; ids "
                         + ",".join(str(r.get("id")) for r in stored))
            kept.append(entry)
            continue
        row = stored[0]
        old, new = int(row.get("job_count") or 0), int(entry.get("job_count") or 0)
        if old == new:
            notes.append(f"count update: already stored with this count (row {row.get('id')}), skipped: {label}")
            continue
        if row.get("edited"):
            # Not kept: its hash carries the new count, so it would be inserted beside the pinned row.
            notes.append(f"count update: PENDING FOR A PERSON, row {row.get('id')} was corrected by hand (or updated "
                         f"before) and stays pinned at {old}; the list now says {new}, entry held back: {label}")
            continue
        if old <= 0 or abs(new - old) / old > SHARP_CHANGE:
            notes.append(f"count update: sharp change {old} -> {new}, needs a person, unchanged: {label}; row {row.get('id')}")
            kept.append(entry)
            continue
        excerpt = amended_excerpt(row.get("excerpt"), old, new)
        if excerpt is None:
            notes.append(f"count update: the excerpt of row {row.get('id')} does not show {old} employees, unchanged: {label}")
            kept.append(entry)
            continue
        updates.append({"id": row.get("id"), "old_count": old, "new_count": new, "new_excerpt": excerpt,
                        "old_effective": _date(row.get("layoff_date")),
                        "source_url": entry.get("source_url"), "entry": entry, "label": label})
    return kept, updates, notes


def update_reason(update, today):
    return (f"WARN count update in place: {update['old_count']} -> {update['new_count']} jobs, "
            f"effective {update['old_effective']} unchanged, source {update['source_url']}, read {today}; "
            f"the excerpt was reworded to match; "
            f"undo: edit job_count back to {update['old_count']} AND the excerpt's count back to {update['old_count']}")
