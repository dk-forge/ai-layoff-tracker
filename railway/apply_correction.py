"""Apply a signed-off editorial correction to specific published rows.

The audit protocol (docs/RUNBOOK.md "quarterly source-verification audit")
produces a short list of rows whose stored facts do not match their own cited
source. Published corrections governance says a numeric change ALWAYS needs a
human sign-off, so this is deliberately a manual, dispatch-only tool: it never
runs on a schedule and it refuses to do anything without a written reason.

Seven actions, matching the things a review can conclude:

    trash        - the row's number is not supported by its source at all (the
                   count belongs to a different event, or the source states no
                   count). The row is removed and its dedup hash SUPPRESSED, so
                   the nightly re-scrape of the same page cannot resurrect it.
    edit         - the row is real but a field is wrong. /edit pins the row and
                   suppresses the original hash so an import cannot revert it.
    move-sources - the row is right and its ATTACHED EVIDENCE is wrong: source
                   links describing a different event were merged onto it (the
                   pre-2.20.161 count-blind fuzzy merge). /move-source-reports
                   moves the named links to the row whose event they describe
                   and appends to the public corrections log. --ids names the
                   ONE row the links leave; --fields {"to_id": N, "urls": [...]}.
                   The server refuses to move a row's OWN source_url this way
                   (that is an /edit, not a move) - a row that duplicates
                   another event needs `merge`, below, not this.
    merge        - the rows are REAL duplicates: two differently-sourced rows
                   reporting the SAME event (the kind the ordinary dedup hash
                   never catches across two spellings of one company, e.g.
                   "Volvo" vs "Volvo Cars"). /merge-events folds the duplicate
                   row's own citation and every other report on its event into
                   the keeper's event, then deletes the duplicate row and
                   suppresses its hash - one call, so a row that is about to
                   be removed never loses its receipt. --fields
                   {"keeper_id": N, "duplicate_ids": [...]}. This is the same
                   route the daily cross-source dedup (dedupe_llm.py) already
                   drives for automatic merges; this CLI reaches it for a
                   one-off, signed-off correction.
    add          - a real event the ingest lost and cannot re-read (its URLs are
                   already held as source reports, so the seen-URL pre-check
                   skips them forever). The row goes through /add, the same door
                   every collector uses, so every server guard runs: exact hash,
                   suppression list, the count-aware fuzzy merge, the rebadge
                   guard. --fields is the entry JSON; the dedup hash is derived
                   here exactly as extractor.py derives it, never typed.
    restore-merged - source-proven rows that /merge-events removed incorrectly.
                   Unlike add, this requires the ORIGINAL source-specific hash
                   and succeeds only when that hash is still suppressed with a
                   `merged:` reason. The server inserts first, then unsuppresses.

    superset     - the rows are all real and all correctly sourced, and they
                   are ONE programme announced in stages (1,800, then 5,800,
                   then 9,000). Nothing is removed or edited: --ids are declared
                   MEMBERS of the programme total named in --fields
                   {"primary": N}, so each keeps its own row and receipt and
                   the programme is counted once. The declaration is stored
                   server-side and re-applied after every reconcile clean slate
                   (includes/declared-supersets.php). --verify-company is
                   REQUIRED here: every id must be visible under it, and the
                   server separately requires one company key unless --fields
                   carries "allow_key_mismatch": true, which is recorded.
                   {"remove": true} withdraws a declaration; a member being
                   withdrawn need not still be a live row under
                   --verify-company (that is often the whole reason for the
                   withdrawal) as long as it is a currently declared member
                   of the named primary - checked against the public
                   /declared-supersets route instead.

Every path fails loudly (non-zero exit) on any not-found or rejected id, so a
correction that silently did nothing can never be reported as applied.

    WP_SITE_URL=... WP_API_KEY=... python3 railway/apply_correction.py \
        --ids 70289 --action trash --reason "audit #1: source states no count" \
        --verify-company Starbucks

Add --apply to actually write; without it the run is a DRY RUN that only shows
what would change.
"""

try:
    import blog_read_cache as blog_reads
except ModuleNotFoundError:
    from railway import blog_read_cache as blog_reads
import argparse
import hashlib
import json
import os
import re
import sys
import time
import uuid

import requests

UA = {"User-Agent": "AiLayoffTracker/1.0 (+https://asktherecruiter.com)"}
TIMEOUT = 45


def dedup_hash(company_name, layoff_date, job_count):
    """The extractor's dedup hash, byte for byte (extractor.py, "Dedup hash").

    Kept here rather than imported because extractor.py imports openai at
    module level and this tool runs on the minimal lock. tests pin the two
    formulas against each other by executing both.
    """
    hash_input = f"{company_name.lower().strip()}{layoff_date or ''}{int(job_count)}"
    return hashlib.md5(hash_input.encode("utf-8")).hexdigest()


def _rows_for(site, company):
    """Current published rows for a company, keyed by table id."""
    if not company:
        return {}
    try:
        # cb= is not optional: /query responses are cached, and a stale hit
        # made the first real correction report "STILL PRESENT" after the row
        # had in fact been trashed — a false alarm on a fail-loudly check.
        r = blog_reads.get(f"{site}/wp-json/layoffs/v1/query",
                         params={"company": company, "per_page": 200,
                                 "cb": str(uuid.uuid4())},
                         headers=UA, timeout=TIMEOUT, getter=requests.get)
        if r.status_code != 200:
            return {}
        return {int(x["id"]): x for x in r.json().get("data", []) if x.get("id")}
    except Exception:
        return {}


def _event_sources(site, row_id):
    """Every retained source report on a row's event (public route), or None
    when the read failed - None is UNKNOWN and is printed as such, never as
    "no sources"."""
    try:
        r = blog_reads.get(f"{site}/wp-json/layoffs/v1/event/{int(row_id)}/sources",
                         params={"cb": str(uuid.uuid4())}, headers=UA, timeout=TIMEOUT, getter=requests.get)
        if r.status_code != 200:
            return None
        return list(r.json().get("sources") or [])
    except Exception:
        return None


def _totals(site):
    """The published worldwide headline (jobs, entries), or None when unread."""
    try:
        r = blog_reads.get(f"{site}/wp-json/layoffs/v1/aggregate",
                         params={"cb": str(uuid.uuid4())}, headers=UA, timeout=TIMEOUT, getter=requests.get)
        if r.status_code != 200:
            return None
        t = r.json().get("totals") or {}
        return int(t.get("jobs", 0)), int(t.get("entries", 0))
    except Exception:
        return None


def _print_sources(label, sources, moving=None):
    if sources is None:
        print(f"  {label}: UNKNOWN (the /event/<id>/sources read failed)")
        return
    print(f"  {label}: {len(sources)} source report(s)")
    for s in sources:
        url = str(s.get("source_url") or "")
        tag = ""
        if moving is not None:
            tag = "MOVE  " if url in moving else "stay  "
        print(f"    {tag}{s.get('source_name')}  {url[:90]}")
        ex = (s.get("excerpt") or "").replace("\n", " ")
        if ex:
            print(f"          \"{ex[:110]}\"")


def _fail(msg):
    print(f"::error:: {msg}")
    return 1


def run_move_sources(site, key, ids, fields, reason, apply):
    if len(ids) != 1:
        return _fail("move-sources takes exactly one id: the row the links leave")
    from_id = ids[0]
    to_id = int(fields.get("to_id") or 0)
    urls = [str(u).strip() for u in (fields.get("urls") or []) if str(u).strip()]
    if not to_id or to_id == from_id:
        return _fail("--fields must carry to_id, a different row than --ids")
    if not urls:
        return _fail("--fields must carry a non-empty urls list")

    before_from = _event_sources(site, from_id)
    before_to = _event_sources(site, to_id)
    print(f"{'APPLY' if apply else 'DRY RUN'}: move-sources {from_id} -> {to_id} — {reason}")
    _print_sources(f"before  row {from_id}", before_from, moving=set(urls))
    _print_sources(f"before  row {to_id}", before_to)
    if before_from is not None:
        held = {str(s.get("source_url") or "") for s in before_from}
        missing = [u for u in urls if u not in held]
        if missing:
            print(f"  {len(missing)} requested url(s) are NOT attached to row {from_id}:")
            for u in missing:
                print(f"    {u[:110]}")
            return _fail("refusing: every url must be a report currently held by the from-row")
    print(f"  would move {len(urls)} link(s); the rows' own facts (count, date, country) are untouched")

    if not apply:
        print("DRY RUN — nothing written. Re-run with --apply to commit.")
        return 0
    if not key:
        print("WP_API_KEY required to apply")
        return 1
    r = requests.post(f"{site}/wp-json/layoffs/v1/move-source-reports",
                      json={"from_id": from_id, "to_id": to_id, "urls": urls, "reason": reason},
                      headers={"X-Layoff-API-Key": key, **UA}, timeout=TIMEOUT)
    if r.status_code != 200:
        print(f"FAILED: HTTP {r.status_code} {r.text[:400]}")
        return 1
    out = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    print("response:", json.dumps(out, indent=2)[:1200])
    missed = list(out.get("not_found") or []) + list(out.get("refused") or [])
    if missed or len(out.get("moved") or []) != len(urls):
        return _fail(f"links not moved: {missed or 'count mismatch'}")

    time.sleep(3)
    _print_sources(f"after   row {from_id}", _event_sources(site, from_id))
    _print_sources(f"after   row {to_id}", _event_sources(site, to_id))
    return 0


def run_merge(site, key, fields, reason, apply):
    keeper_id = int(fields.get("keeper_id") or 0)
    duplicate_ids = sorted({int(i) for i in (fields.get("duplicate_ids") or []) if int(i)})
    if not keeper_id or not duplicate_ids:
        return _fail('merge needs --fields {"keeper_id": N, "duplicate_ids": [...]}')
    if keeper_id in duplicate_ids:
        return _fail("the keeper cannot also be one of its own duplicates")
    if not key:
        return _fail("WP_API_KEY required even for a dry run: the server is what judges a merge")

    print(f"{'APPLY' if apply else 'DRY RUN'}: merge {duplicate_ids} -> keeper {keeper_id} — {reason}")
    _print_sources(f"before  row {keeper_id}", _event_sources(site, keeper_id))
    for dup_id in duplicate_ids:
        _print_sources(f"before  row {dup_id}", _event_sources(site, dup_id))
    print(f"  would fold {len(duplicate_ids)} duplicate row(s)' evidence into row {keeper_id}, "
          "then remove them (their own facts are discarded; the keeper's are untouched)")

    if not apply:
        print("DRY RUN — nothing written. Re-run with --apply to commit.")
        return 0
    r = requests.post(f"{site}/wp-json/layoffs/v1/merge-events",
                      json={"merges": [{"keeper_id": keeper_id, "duplicate_ids": duplicate_ids}],
                            "reason": reason},
                      headers={"X-Layoff-API-Key": key, **UA}, timeout=TIMEOUT)
    if r.status_code != 200:
        return _fail(f"merge failed: HTTP {r.status_code} {r.text[:400]}")
    out = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    print("response:", json.dumps(out, indent=2)[:1200])
    missed = list(out.get("not_found") or []) + list(out.get("rejected") or [])
    merged = sorted(int(i) for i in (out.get("merged_rows") or []))
    if missed or merged != duplicate_ids:
        return _fail(f"not every duplicate was merged: missed={missed or 'none'} merged={merged}")

    time.sleep(3)
    _print_sources(f"after   row {keeper_id}", _event_sources(site, keeper_id))
    return 0


def _rows_q(site, company):
    """Rows matching q=<company>, keyed by id, or None when the read failed.
    None is UNKNOWN and is never read as "no such rows"."""
    try:
        r = blog_reads.get(f"{site}/wp-json/layoffs/v1/query",
                         params={"q": company, "per_page": 200, "cb": str(uuid.uuid4())},
                         headers=UA, timeout=TIMEOUT, getter=requests.get)
        if r.status_code != 200:
            return None
        return {int(x["id"]): x for x in r.json().get("data", []) if x.get("id")}
    except Exception:
        return None


def _declared_members(site):
    """Current declared-superset records, keyed by member id, or None when the
    read failed - None is UNKNOWN and is never read as "nothing declared"."""
    try:
        r = blog_reads.get(f"{site}/wp-json/layoffs/v1/declared-supersets",
                         params={"cb": str(uuid.uuid4())}, headers=UA, timeout=TIMEOUT, getter=requests.get)
        if r.status_code != 200:
            return None
        return {int(d["member_id"]): d for d in r.json().get("declarations", []) if d.get("member_id")}
    except Exception:
        return None


def run_superset(site, key, ids, fields, reason, company, apply, pause=3):
    primary = int(fields.get("primary") or 0)
    remove = bool(fields.get("remove"))
    allow = bool(fields.get("allow_key_mismatch"))
    if not ids or primary < 1:
        return _fail('superset needs --ids (the members) and --fields {"primary": <row id>}')
    if primary in ids:
        return _fail("the primary cannot also be one of its own members")
    if not company.strip():
        return _fail("superset requires --verify-company: it is the guard against a mistyped id")
    if not key:
        return _fail("WP_API_KEY required even for a dry run: the server is what judges a declaration")

    verb = "withdraw" if remove else "declare"
    print(f"{'APPLY' if apply else 'DRY RUN'}: superset {verb} {ids} -> primary {primary} - {reason}")
    rows = _rows_q(site, company)
    if rows is None:
        return _fail(f"could not read /query?q={company}; UNKNOWN is not a pass, nothing sent")

    if remove:
        # A withdrawal's whole point can be that the member row is already
        # gone (merged away, trashed) - declared_superset_findings() itself
        # tells a reviewer to withdraw exactly in that case, so a member that
        # no longer lives under --verify-company must not refuse this. The
        # typo guard instead becomes: is the id a currently declared member
        # of this exact primary?
        declared = _declared_members(site)
        if declared is None:
            return _fail("could not read /declared-supersets; UNKNOWN is not a pass, nothing sent")
        for i in ids:
            row = rows.get(i)
            d = declared.get(i)
            if row:
                print(f"  member  id={i}  {row.get('company_name')}  {row.get('job_count')} jobs  "
                      f"{row.get('layoff_date')}  {row.get('country')}  {row.get('source_type')}")
            elif d and int(d.get("primary_id") or 0) == primary:
                print(f"  member  id={i}  (not a live row; declared member of primary {primary}, "
                      f"member_exists={d.get('member_exists')}, job_count={d.get('member_job_count')})")
        if primary in rows:
            row = rows[primary]
            print(f"  primary id={primary}  {row.get('company_name')}  {row.get('job_count')} jobs  "
                  f"{row.get('layoff_date')}  {row.get('country')}  {row.get('source_type')}")
        missing = [i for i in ids if i not in rows
                   and not (declared.get(i) and int(declared[i].get("primary_id") or 0) == primary)]
        if missing:
            return _fail(f"id(s) {missing} are not rows matching --verify-company {company!r} "
                         f"and are not currently declared members of primary {primary}; refusing")
    else:
        missing = [i for i in ids + [primary] if i not in rows]
        for i in ids + [primary]:
            row = rows.get(i)
            tag = "primary" if i == primary else "member "
            if row:
                print(f"  {tag} id={i}  {row.get('company_name')}  {row.get('job_count')} jobs  "
                      f"{row.get('layoff_date')}  {row.get('country')}  {row.get('source_type')}")
        if missing:
            return _fail(f"id(s) {missing} are not rows matching --verify-company {company!r}; refusing")

    before = _totals(site)
    print("  headline before: " + ("UNKNOWN (aggregate unread)" if before is None
          else f"worldwide {before[0]:,} jobs over {before[1]:,} entries"))

    payload = {"members": ids, "primary": primary, "reason": reason,
               "reviewer": str(fields.get("reviewer") or ""),
               "apply": "1" if apply else "0",
               "remove": "1" if remove else "0",
               "allow_key_mismatch": "1" if allow else "0"}
    time.sleep(pause)
    r = requests.post(f"{site}/wp-json/layoffs/v1/declare-superset", json=payload,
                      headers={"X-Layoff-API-Key": key, **UA}, timeout=TIMEOUT)
    if r.status_code != 200:
        return _fail(f"/declare-superset answered HTTP {r.status_code} {r.text[:400]}")
    out = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    shown = {k: v for k, v in out.items() if k != "rows"}
    print("response:", json.dumps(shown, indent=2)[:2000])
    if out.get("rejected"):
        return _fail(f"refused, nothing written: {out['rejected']}")
    done = set(out.get("removed" if remove else "declared") or []) | set(out.get("unchanged") or [])
    if done != set(ids):
        return _fail(f"server accounted for {sorted(done)}, asked for {sorted(ids)}")
    moved = int(out.get("jobs_moved") or 0)
    sign = "+" if remove else "-"
    print(f"  jobs that {'would ' if not apply else ''}leave the headline sum: {sign}{moved:,} "
          "(entries fall by the same number of rows: /aggregate counts only non-member rows)")
    if not apply:
        print("DRY RUN - nothing written. Re-run with --apply to commit.")
        return 0
    if bool(out.get("dry_run")):
        return _fail("asked to apply and the server answered dry_run; nothing was written")
    time.sleep(pause)
    after = _totals(site)
    if after is None or before is None:
        print("  headline after: UNKNOWN (aggregate unread); verify by hand")
    else:
        print(f"  headline after: worldwide {after[0]:,} jobs over {after[1]:,} entries "
              f"(moved {after[0] - before[0]:+,} jobs, {after[1] - before[1]:+,} entries)")
    return 0


ADD_REQUIRED = ("company_name", "job_count", "layoff_date", "source_url", "source_name")
RESTORE_REQUIRED = ADD_REQUIRED + ("dedup_hash", "original_id")


def run_restore_merged(site, key, entries, reason, apply):
    if not isinstance(entries, list) or not entries:
        return _fail("restore-merged needs --fields to be a non-empty JSON array")
    for pos, entry in enumerate(entries, 1):
        if not isinstance(entry, dict):
            return _fail(f"restore entry {pos} is not an object")
        missing = [field for field in RESTORE_REQUIRED if not entry.get(field)]
        if missing:
            return _fail(f"restore entry {pos} missing {', '.join(missing)}")
        if not re.fullmatch(r"[a-fA-F0-9]{32}", str(entry["dedup_hash"])):
            return _fail(f"restore entry {pos} has an invalid dedup_hash")

    jobs = sum(int(entry["job_count"]) for entry in entries)
    print(f"{'APPLY' if apply else 'DRY RUN'}: restore-merged — {reason}")
    print(f"  {len(entries)} source-proven row(s), {jobs:,} jobs total")
    for entry in entries:
        print(f"    old id={entry['original_id']}  {entry['company_name']}  "
              f"{int(entry['job_count']):,}  {entry['layoff_date']}  "
              f"{entry.get('country') or '(country blank)'}  {entry['dedup_hash']}")
    if not apply:
        print("DRY RUN — nothing written. Re-run with --apply to commit.")
        return 0
    if not key:
        return _fail("WP_API_KEY required to apply")
    r = requests.post(f"{site}/wp-json/layoffs/v1/restore-merged-rows",
                      json={"entries": entries, "reason": reason},
                      headers={"X-Layoff-API-Key": key, **UA}, timeout=TIMEOUT)
    if r.status_code != 200:
        return _fail(f"restore failed: HTTP {r.status_code} {r.text[:400]}")
    out = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    print("response:", json.dumps(out, indent=2)[:4000])
    rejected = list(out.get("rejected") or [])
    restored = list(out.get("restored") or [])
    if rejected or len(restored) != len(entries) or int(out.get("jobs_restored") or 0) != jobs:
        return _fail(f"restore was incomplete: restored={len(restored)}/{len(entries)}, rejected={rejected}")
    return 0


def run_add(site, key, fields, reason, apply):
    for k in ADD_REQUIRED:
        if not fields.get(k):
            return _fail(f"add needs {', '.join(ADD_REQUIRED)}; missing {k}")
    entry = dict(fields)
    entry["job_count"] = int(entry["job_count"])
    entry.setdefault("source_type", "news")
    entry.setdefault("verification_level", "bronze")
    entry.setdefault("review_status", "provisional")
    entry["dedup_hash"] = dedup_hash(entry["company_name"], entry["layoff_date"], entry["job_count"])

    print(f"{'APPLY' if apply else 'DRY RUN'}: add — {reason}")
    print("  row as it will be sent to /add (server normalises country/industry through the fixed vocabularies):")
    for k, v in entry.items():
        print(f"    {k:26} {json.dumps(v, ensure_ascii=False)[:160]}")
    before = _totals(site)
    if before is None:
        print("  headline before: UNKNOWN (aggregate unread)")
    else:
        print(f"  headline before: worldwide {before[0]:,} jobs over {before[1]:,} entries")
        print(f"  headline after (if stored): worldwide {before[0] + entry['job_count']:,} jobs over {before[1] + 1:,} entries")
    peers = _rows_for(site, entry["company_name"])
    same = [p for p in peers.values() if str(p.get("layoff_date") or "")[:4] == str(entry["layoff_date"])[:4]]
    print(f"  same-company rows this year: {len(same)} (the count-aware fuzzy merge and the rebadge guard run server-side)")
    for p in same:
        print(f"    id={p['id']}  {p.get('company_name')}  {p.get('job_count')} jobs  {p.get('layoff_date')}  {p.get('country')}")

    if not apply:
        print("DRY RUN — nothing written. Re-run with --apply to commit.")
        return 0
    if not key:
        print("WP_API_KEY required to apply")
        return 1
    from wp_poster import post_to_wordpress   # the ONE poster every collector uses
    verdict = post_to_wordpress(entry)
    if verdict != "posted":
        return _fail(f"/add answered {verdict!r}; nothing stored (a 409 names the row that absorbed it above)")
    time.sleep(3)
    after_rows = _rows_for(site, entry["company_name"])
    new = [p for p in after_rows.values() if p.get("job_count") == entry["job_count"]
           and p.get("layoff_date") == entry["layoff_date"]]
    for p in new:
        print(f"  stored  id={p['id']}  {p.get('company_name')}  {p.get('job_count')} jobs  "
              f"{p.get('layoff_date')}  {p.get('country')}  {p.get('industry')}")
    if not new:
        return _fail("/add said posted but the row is not readable back under its company")
    after = _totals(site)
    if after is not None:
        print(f"  headline after: worldwide {after[0]:,} jobs over {after[1]:,} entries")
    return 0



def write_before_state(path, action, ids, before):
    """Write the rows as they stood before a correction, as JSON evidence.

    The workflow uploads this file as an artifact so a later headline
    incident can be reconciled row by row (us_all_time, 2026-11-10)."""
    if not path:
        return
    rows = []
    for i in ids:
        row = before.get(i) or {}
        rows.append({"id": i, "visible": bool(row), "company_name": row.get("company_name"),
                     "job_count": row.get("job_count"), "layoff_date": row.get("layoff_date"),
                     "country": row.get("country"), "source_url": row.get("source_url")})
    with open(path, "w") as fh:
        json.dump({"action": action, "rows": rows}, fh, indent=2)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True, help="comma-separated table row ids (0 for add)")
    ap.add_argument("--action", required=True, choices=("trash", "edit", "move-sources", "merge", "add", "restore-merged", "superset"))
    ap.add_argument("--reason", required=True, help="why (recorded on the suppression list / corrections log)")
    ap.add_argument("--fields", default="", help='edit: JSON of fields; move-sources: {"to_id", "urls"}; merge: {"keeper_id", "duplicate_ids"}; add: the entry JSON')
    ap.add_argument("--verify-company", default="", help="company filter used to show before/after")
    ap.add_argument("--apply", action="store_true", help="actually write (otherwise dry run)")
    a = ap.parse_args()

    site = os.environ.get("WP_SITE_URL", "").rstrip("/")
    key = os.environ.get("WP_API_KEY", "")
    if not site:
        print("WP_SITE_URL required")
        return 1
    if not a.reason.strip():
        print("a written reason is required — corrections are never anonymous")
        return 1

    ids = [int(x) for x in a.ids.replace(" ", "").split(",") if x]
    fields = {}
    if a.action in ("edit", "move-sources", "merge", "add", "restore-merged", "superset"):
        try:
            fields = json.loads(a.fields or "{}")
        except ValueError as exc:
            print(f"--fields is not valid JSON: {exc}")
            return 1
        if not fields:
            print(f"--fields is required for {a.action}")
            return 1
    if a.action == "move-sources":
        return run_move_sources(site, key, ids, fields, a.reason, a.apply)
    if a.action == "merge":
        return run_merge(site, key, fields, a.reason, a.apply)
    if a.action == "add":
        return run_add(site, key, fields, a.reason, a.apply)
    if a.action == "superset":
        return run_superset(site, key, ids, fields, a.reason, a.verify_company, a.apply)
    if a.action == "restore-merged":
        return run_restore_merged(site, key, fields, a.reason, a.apply)

    before = _rows_for(site, a.verify_company)
    print(f"{'APPLY' if a.apply else 'DRY RUN'}: {a.action} {ids} — {a.reason}")
    for i in ids:
        row = before.get(i)
        if row:
            print(f"  before  id={i}  {row.get('company_name')}  {row.get('job_count')} jobs  "
                  f"{row.get('layoff_date')}  country={row.get('country')}  {str(row.get('source_url'))[:70]}")
        else:
            print(f"  before  id={i}  (not visible under --verify-company; it may still exist)")
    if a.action == "edit":
        print(f"  would set: {fields}")
    write_before_state(os.environ.get("BEFORE_STATE_PATH", ""), a.action, ids, before)

    if not a.apply:
        print("DRY RUN — nothing written. Re-run with --apply to commit.")
        return 0
    if not key:
        print("WP_API_KEY required to apply")
        return 1

    if a.action == "trash":
        payload = {"ids": ids, "reason": a.reason}
        url = f"{site}/wp-json/layoffs/v1/trash"
    else:
        payload = {"reason": a.reason, "edits": [{"id": i, "fields": fields} for i in ids]}
        url = f"{site}/wp-json/layoffs/v1/edit"

    r = requests.post(url, json=payload,
                      headers={"X-Layoff-API-Key": key, **UA}, timeout=TIMEOUT)
    if r.status_code != 200:
        print(f"FAILED: HTTP {r.status_code} {r.text[:400]}")
        return 1
    out = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    print("response:", json.dumps(out, indent=2)[:900])

    # Fail loudly: an id the API could not find or accept means the correction
    # did NOT happen, however healthy the HTTP status looked.
    missed = list(out.get("not_found") or []) + list(out.get("rejected") or [])
    if missed:
        print(f"::error:: ids not applied: {missed}")
        return 1

    # Re-read a few times: the write is committed, but a cache layer can still
    # serve the pre-correction page for a moment.
    after = _rows_for(site, a.verify_company)
    if a.action == "trash" and any(i in after for i in ids):
        for _ in range(4):
            time.sleep(6)
            after = _rows_for(site, a.verify_company)
            if not any(i in after for i in ids):
                break
    for i in ids:
        row = after.get(i)
        if a.action == "trash":
            print(f"  after   id={i}  {'STILL PRESENT (!)' if row else 'gone — correction applied'}")
            if row:
                return 1
        elif row:
            print(f"  after   id={i}  {row.get('company_name')}  {row.get('job_count')} jobs  "
                  f"{row.get('layoff_date')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
