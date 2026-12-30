"""Daily row-level snapshot of the published headline slices, so any movement of a
published total is explained row by row on the day it happens.

THE GAP THIS CLOSES. `headline_baseline.json` keeps only totals, so when the 2026
verified headline moved +1,446 jobs on +1 entry (30 Dec 2026) nobody could say which
rows moved it. This stores, for each slice, the aggregate AND the rows behind it
(id, jobs, dates, source type, company), always with the exact query basis it was
read on, so two snapshots are only ever compared like for like.

THE ROUTINE. `python3 row_snapshot.py` reads each slice (public, read-only, through the
shared blog read cache), compares it with the committed file, prints the rows behind the
move (added, removed, changed count: before and after) and overwrites ONE file. Git history
keeps the earlier days. A move is flagged ONLY when the rows do not add up to it: the
aggregate delta must equal the sum of the row deltas, and a snapshot's rows must sum to its
own aggregate. Exit 0 explained or first snapshot; 2 a move the rows do not explain; 3 could
not read (UNKNOWN, never an all-clear; the file is not overwritten).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import blog_read_cache as blog_reads
except ModuleNotFoundError:
    from railway import blog_read_cache as blog_reads

BASE = "https://asktherecruiter.com/blog/wp-json/layoffs/v1/"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36 AiLayoffTracker-rowsnapshot")
PATH = Path(__file__).resolve().parent / "row_snapshot.json"
PER_PAGE = 100
MAX_PAGES = 200
#: The slices the site publishes as year headlines, on the page's notice-date basis.
#: 2027 is empty until the year turns; recording it now means the first January rows
#: are explained too.
SLICES = {
    "verified_2026_notice": {"from": "2026-01-01", "to": "2026-12-31", "stage": "verified", "date_basis": "notice"},
    "verified_2027_notice": {"from": "2027-01-01", "to": "2027-12-31", "stage": "verified", "date_basis": "notice"},
}


class Unreadable(Exception):
    pass


def _get(path: str, params: dict, cachebust: str, timeout: int = 40):
    q = dict(params)
    q["cb"] = cachebust
    req = urllib.request.Request(BASE + path + "?" + urllib.parse.urlencode(q),
                                 headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with blog_reads.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:  # noqa: BLE001 - any fault is UNKNOWN, never zero rows
        raise Unreadable(f"{path}: {type(e).__name__}: {str(e)[:100]}") from e


def _aggregate(params: dict, cb: str) -> dict:
    """The headline (`totals`) and the rows the dedup folded into a fuller row (`excluded`).
    /query lists both kinds; /aggregate counts only the first, so the rows add up to
    totals + excluded, never to totals alone. An aggregate without `excluded` is UNKNOWN."""
    d = _get("aggregate", params, cb) or {}
    t, x = d.get("totals") or {}, d.get("excluded") or {}
    try:
        return {"jobs": int(t["jobs"]), "entries": int(t["entries"]),
                "excluded_jobs": int(x["jobs"]), "excluded_entries": int(x["entries"])}
    except (KeyError, TypeError, ValueError) as e:
        raise Unreadable("aggregate returned no totals/excluded block") from e


def _row(r: dict) -> list:
    return [int(r["job_count"] or 0), r.get("layoff_date") or "", r.get("announcement_date") or "",
            r.get("source_type") or "", (r.get("company_name") or "")[:40], r.get("state") or ""]


def read_slice(params: dict, cb: str, pause: float = 0.3, sleep=time.sleep) -> dict:
    """The aggregate, and the rows behind it, read on the same basis. The aggregate is read
    before and after the rows; if it moved in between the whole slice is read once more."""
    for attempt in range(2):
        # `obs` is a harmless extra query value: the shared blog read cache and the edge
        # both ignore `cb`, so without it the "after" aggregate could be the cached
        # "before" body and the movement check could never fire. Every observation, and
        # every retried sweep, is its own URL.
        before = _aggregate(dict(params, obs=f"{attempt}-before"), cb)
        rows: dict[str, list] = {}
        page, total = 1, None
        while True:
            if page > MAX_PAGES:
                raise Unreadable("more pages than the cap: the slice is not fully read")
            d = _get("query", dict(params, per_page=PER_PAGE, page=page, obs=f"{attempt}-rows"), cb)
            data = d.get("data")
            if not isinstance(data, list):
                raise Unreadable("query returned no data list")
            total = int(d.get("total", len(data)))
            for r in data:
                rows[str(r["id"])] = _row(r)
            if len(rows) >= total or not data:
                break
            page += 1
            sleep(pause)
        after = _aggregate(dict(params, obs=f"{attempt}-after"), cb)
        if before == after:
            break
    else:
        raise Unreadable("the aggregate kept moving while the rows were read")
    if len(rows) != total:
        raise Unreadable(f"read {len(rows)} of {total} rows")
    return {"params": dict(params), "aggregate": after, "rows": rows}


def reconcile(snap: dict) -> dict:
    """Do this slice's own rows add up to its own aggregate (counted + folded)?"""
    a = snap["aggregate"]
    jobs = sum(v[0] for v in snap["rows"].values())
    return {"rows_jobs": jobs, "rows_entries": len(snap["rows"]),
            "jobs_gap": a["jobs"] + a["excluded_jobs"] - jobs,
            "entries_gap": a["entries"] + a["excluded_entries"] - len(snap["rows"])}


def compare(old: dict | None, new: dict) -> dict:
    """The rows behind the move between two snapshots of one slice, and whether they add up."""
    own = reconcile(new)
    out = {"own": own, "first": old is None}
    if old is None:
        return out
    if old["params"] != new["params"]:
        out["basis_changed"] = {"before": old["params"], "after": new["params"]}
        return out
    o, n = old["rows"], new["rows"]
    added = {i: n[i] for i in n.keys() - o.keys()}
    removed = {i: o[i] for i in o.keys() - n.keys()}
    changed = {i: (o[i], n[i]) for i in o.keys() & n.keys() if o[i] != n[i]}
    row_jobs = (sum(v[0] for v in added.values()) - sum(v[0] for v in removed.values())
                + sum(b[0] - a[0] for a, b in changed.values()))
    oa, na = old["aggregate"], new["aggregate"]
    # The rows move with counted + folded; a shift between the two with no row change is a dedup fold.
    agg_jobs = (na["jobs"] + na["excluded_jobs"]) - (oa["jobs"] + oa["excluded_jobs"])
    agg_entries = (na["entries"] + na["excluded_entries"]) - (oa["entries"] + oa["excluded_entries"])
    fold_jobs, fold_entries = na["excluded_jobs"] - oa["excluded_jobs"], na["excluded_entries"] - oa["excluded_entries"]
    row_entries = len(added) - len(removed)
    out.update(added=added, removed=removed, changed=changed, agg_jobs=agg_jobs,
               row_jobs=row_jobs, agg_entries=agg_entries, row_entries=row_entries,
               total_jobs=na["jobs"] - oa["jobs"], total_entries=na["entries"] - oa["entries"],
               fold_jobs=fold_jobs, fold_entries=fold_entries,
               unexplained_jobs=agg_jobs - row_jobs, unexplained_entries=agg_entries - row_entries)
    return out


def unexplained(c: dict) -> list[str]:
    """Reasons to flag a slice. Empty means every move is accounted for by rows."""
    why = []
    own = c["own"]
    if own["jobs_gap"] or own["entries_gap"]:
        why.append(f"its rows do not add up to its own total ({own['rows_jobs']:,} jobs / "
                   f"{own['rows_entries']:,} entries in rows, {own['jobs_gap']:+,} / {own['entries_gap']:+,} against counted + folded)")
    if c.get("basis_changed"):
        why.append("the query basis changed since the last snapshot; totals are not comparable like for like")
    if c.get("unexplained_jobs") or c.get("unexplained_entries"):
        why.append(f"counted + folded moved {c['agg_jobs']:+,} jobs / {c['agg_entries']:+,} entries but the rows account for "
                   f"{c['row_jobs']:+,} / {c['row_entries']:+,}")
    return why


def _line(i: str, v: list) -> str:
    return f"{i} {v[4]} ({v[5]}, {v[3]}) {v[0]:,} jobs, date {v[1] or v[2]}"


def markdown(results: dict, shown: int = 25) -> str:
    out = ["# Row snapshot", ""]
    for name, c in results.items():
        out.append(f"## {name}")
        if c["first"]:
            out.append(f"First snapshot: {c['own']['rows_entries']:,} rows, {c['own']['rows_jobs']:,} jobs. Nothing to compare yet.")
        else:
            if c.get("basis_changed"):
                out.append("Basis changed; not compared.")
            else:
                out.append(f"Headline {c['total_jobs']:+,} jobs / {c['total_entries']:+,} entries. Counted + folded "
                           f"{c['agg_jobs']:+,} / {c['agg_entries']:+,}; rows account for {c['row_jobs']:+,} / {c['row_entries']:+,}.")
                if c["fold_jobs"] or c["fold_entries"]:
                    out.append(f"- Dedup fold: {c['fold_jobs']:+,} jobs / {c['fold_entries']:+,} entries moved into (or out of) the folded group.")
                for label, items in (("Added", c["added"]), ("Removed", c["removed"])):
                    for i, v in sorted(items.items(), key=lambda kv: -kv[1][0])[:shown]:
                        out.append(f"- {label}: {_line(i, v)}")
                for i, (a, b) in sorted(c["changed"].items(), key=lambda kv: -abs(kv[1][1][0] - kv[1][0][0]))[:shown]:
                    out.append(f"- Changed: {_line(i, b)} (was {a[0]:,} jobs, date {a[1] or a[2]})")
        why = unexplained(c)
        out.append("**FLAG: " + "; ".join(why) + "**" if why else "Every move is explained by rows.")
        out.append("")
    return "\n".join(out)


def load(path: Path = PATH) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save(snap: dict, path: Path = PATH) -> None:
    path.write_text(json.dumps(snap, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")


def run(path: Path = PATH, slices: dict | None = None, now: dt.datetime | None = None, read=read_slice) -> tuple[int, str]:
    now = now or dt.datetime.now(dt.timezone.utc)
    cb = now.strftime("%Y%m%d%H%M")
    prev = load(path) or {}
    new_slices, results = {}, {}
    try:
        for name, params in (slices or SLICES).items():
            new_slices[name] = read(params, cb)
            results[name] = compare((prev.get("slices") or {}).get(name), new_slices[name])
    except Unreadable as e:
        return 3, f"UNKNOWN: {e}. The snapshot was not written and nothing is cleared by this run."
    md = markdown(results)
    save({"note": "Daily row snapshot of the published headline slices (railway/row_snapshot.py). "
                  "Overwritten daily; git history keeps the earlier days.",
          "written_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "slices": new_slices}, path)
    return (2 if any(unexplained(c) for c in results.values()) else 0), md


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=str(PATH))
    ap.add_argument("--summary")
    a = ap.parse_args(argv)
    code, md = run(Path(a.path))
    print(md)
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as f:
            f.write(md + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
