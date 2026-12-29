"""Stop a WARN notice that is re-dated every day from becoming a new row every day.

Virginia's list gave Haynes Furniture (83 jobs, notice dated 2026-10-30) an
"effective" date equal to the day it was read. The dedup hash contains the
effective date, so each daily run stored the same notice again: 58 rows, 4,814
jobs counted for an 83-job notice, and one more row every morning.

A notice is the same notice when company, state, job count, filing date and
source are the same. This guard looks only at fresh-looking entries (effective
date at or around the run day, filed at least a week earlier, the shape the bug
produces) and drops one only when the live data already holds a stored
copy of it under another effective date within the last 60 days when the source is a known
re-dating one (Virginia), otherwise only when three copies on different days exist. (The
three-copy rule alone let the first two repeats through, and Haynes came back on 29 Dec once
the old copies were removed. One copy is NOT enough for other sources: the NY list shows real
notices with the same filing date and size under two effective dates, e.g. Mezz57th 7 and 23
Dec, so those stay in and are only logged.) Two sites of one notice share an effective date, so they are never
mistaken for a repeat, and when both rows name their site and the sites differ it is a
separate layoff. It never touches an entry it cannot compare: any
failed read keeps the entry, so a bad read can only fall back to the old
behaviour, never lose a notice.
"""
from __future__ import annotations

import datetime
import re

WINDOW_DAYS = 2        # effective date within this many days of the run day
MIN_FILED_DAYS = 7     # filed at least this long before it takes effect
EVIDENCE_DAYS = 60     # ...and stay on record this long, so suppressing the copies does not erase the proof
EVIDENCE_ROWS = 3      # ...as this many stored copies on different days (any source)
KNOWN_REDATING_WINDOW_DAYS = 400   # the original copy of a re-dated notice never ages out of the check
KNOWN_REDATING_HOSTS = ("virginiaworks.gov",)   # sources proven to re-date a notice daily: ONE stored copy is enough



def _day(value):
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def looks_rolling(entry, today):
    """True when an entry has the shape of a re-dated notice."""
    if entry.get("source_type") != "warn":
        return False
    effective, filed = _day(entry.get("layoff_date")), _day(entry.get("announcement_date"))
    if not effective or not filed:
        return False
    if abs((effective - today).days) > WINDOW_DAYS:
        return False
    return (effective - filed).days >= MIN_FILED_DAYS


def _site(row):
    """The site the excerpt names ("Layoff at X in Dayton. 199 employees ..."), lowercased, or ''."""
    match = re.search(r" in (.+?)\.? \d[\d,]* employees", str(row.get("excerpt") or ""))
    return match.group(1).strip().lower() if match else ""


def _sites_differ(a, b):
    """Two named sites are different places only when neither name contains the other.

    The first Haynes import stored "Virginia VA" and today's reads "Virginia Beach VA";
    that is one site, so a name that is a word-for-word part of the other does not count.
    """
    if not a or not b:
        return False
    first, second = set(a.split()), set(b.split())
    return not (first <= second or second <= first)


def same_notice(entry, stored):
    """The stored row is this notice under another effective date."""
    if str(stored.get("layoff_date") or "")[:10] == str(entry.get("layoff_date") or "")[:10]:
        return False
    same_name = (str(stored.get("company_name") or "").strip().lower()
                 == str(entry.get("company_name") or "").strip().lower())
    if _sites_differ(_site(stored), _site(entry)):
        return False
    return (same_name
            and str(stored.get("state") or "").upper() == str(entry.get("state") or "").upper()
            and int(stored.get("job_count") or 0) == int(entry.get("job_count") or 0)
            and str(stored.get("announcement_date") or "")[:10] == str(entry.get("announcement_date") or "")[:10]
            and (stored.get("source_url") or "") == (entry.get("source_url") or ""))


def _known_redating(entry):
    url = str(entry.get("source_url") or "").lower()
    return any(host in url for host in KNOWN_REDATING_HOSTS)


def matching_days(entry, stored_rows, today, window=EVIDENCE_DAYS):
    days = set()
    for row in stored_rows:
        if not same_notice(entry, row):
            continue
        day = _day(row.get("layoff_date"))
        if day and 0 <= (today - day).days <= window:
            days.add(day)
    return days


def shows_daily_pattern(entry, stored_rows, today):
    """Several stored copies of this notice, each on a different recent day.

    Two sites filed together with the same size and the same filing date look
    identical field for field, so one earlier match proves nothing. A source that
    re-dates a notice daily leaves a copy for most days of the last week.
    """
    if _known_redating(entry):
        # the first copy stays the proof for as long as the notice is re-dated: 61 days on 31 Dec 2026
        return len(matching_days(entry, stored_rows, today, KNOWN_REDATING_WINDOW_DAYS)) >= 1
    return len(matching_days(entry, stored_rows, today)) >= EVIDENCE_ROWS


def drop_rolling_repeats(entries, today, fetch_rows):
    """Return (kept_entries, dropped_entries).

    fetch_rows(company, state) -> list of stored rows for that company, or raises.
    """
    kept, dropped, cache = [], [], {}
    for entry in entries:
        if not looks_rolling(entry, today):
            kept.append(entry)
            continue
        key = (str(entry.get("company_name") or "").strip().lower(), str(entry.get("state") or "").upper())
        try:
            if key not in cache:
                cache[key] = fetch_rows(entry["company_name"], entry.get("state"))
            stored = cache[key]
        except Exception as exc:  # noqa: BLE001 - a failed read must never lose a notice
            print(f"rolling_notice_guard: could not read {key[0]} ({type(exc).__name__}); kept")
            kept.append(entry)
            continue
        if shows_daily_pattern(entry, stored, today):
            dropped.append(entry)
        else:
            if matching_days(entry, stored, today):
                print(f"rolling_notice_guard: possible repeat KEPT, not certain: {entry.get('company_name')} "
                      f"({entry.get('state')}, {entry.get('job_count')} jobs, filed {entry.get('announcement_date')}, "
                      f"effective {entry.get('layoff_date')}); {len(matching_days(entry, stored, today))} earlier copy/copies")
            kept.append(entry)
    return kept, dropped
