#!/usr/bin/env python3
"""Report-only: a smaller row that may be PART OF a bigger cut already counted.

Ueno Bank rows 183244 (7,000) and 188630 (4,000): the smaller figure is one
country's share of the bigger cut. `duplicate_shape_scan` cannot see it (it
needs counts within 2% of each other) and `data_integrity` containment only
works on declared pairs. This asks: same company, dates close, countries
compatible, smaller count. It FLAGS for review and never merges, writes or
calls a model.

    python3 railway/part_of_larger_cut_scan.py [--top 1000]
"""
from __future__ import annotations

import re
import sys

try:
    import duplicate_shape_scan as dss
except ModuleNotFoundError:
    from railway import duplicate_shape_scan as dss

WINDOW_DAYS = 60
#: The smaller row must be a real share of the bigger one, not noise.
MIN_SHARE, MAX_SHARE = 0.05, 0.90
_SUFFIX = re.compile(r"\b(inc|corp|corporation|co|ltd|llc|plc|group|holdings?|"
                     r"gmbh|ag|sa|nv|the)\b\.?")


def name_key(name):
    text = re.sub(r"\([^)]*\)", " ", str(name or "").lower())
    text = _SUFFIX.sub(" ", re.sub(r"[^a-z0-9 ]", " ", text))
    return " ".join(text.split())


def _same_company(a, b):
    ka, kb = name_key(a.get("company_name")), name_key(b.get('company_name'))
    return bool(ka and kb) and (ka == kb or ka in kb.split() or kb in ka.split()
                                or ka.startswith(kb + " ") or kb.startswith(ka + " "))


def is_part_of(small, big, window=WINDOW_DAYS):
    if small is big or small.get("id") == big.get("id"):
        return False
    ev_a, ev_b = small.get("event_id"), big.get("event_id")
    if ev_a and ev_a == ev_b:
        return False
    if str(small.get("source_type")).lower() == dss.WARN == str(big.get("source_type")).lower():
        return False
    s, b = int(small.get("job_count") or 0), int(big.get("job_count") or 0)
    if not (MIN_SHARE <= (s / b if b else 0) <= MAX_SHARE):
        return False
    if not dss.countries_compatible(small, big) or not _same_company(small, big):
        return False
    ds, db = dss.row_date(small), dss.row_date(big)
    return ds is not None and db is not None and abs((ds - db).days) <= window


def scan(rows, window=WINDOW_DAYS):
    usable = [r for r in rows if dss.eligible(r)]
    out = []
    for small in usable:
        for big in usable:
            if is_part_of(small, big, window):
                out.append({"small": small, "big": big})
    out.sort(key=lambda p: (-int(p["big"]["job_count"]), str(p["small"].get("id"))))
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    top = int(argv[argv.index("--top") + 1]) if "--top" in argv else dss.TOP_ROWS
    try:
        rows, complete = dss.fetch_top_rows(top=top)
    except dss.SweepAborted as exc:
        print(f"UNKNOWN: sweep aborted ({exc}); this is not a pass")
        return 3
    found = scan(rows)
    print(f"scanned {len(rows)} rows, complete={complete}, flagged {len(found)} (review only)")
    for p in found[:50]:
        s, b = p["small"], p["big"]
        print(f"  {s.get('id')} {s.get('company_name')} {s.get('job_count'):,} "
              f"inside? {b.get('id')} {b.get('company_name')} {b.get('job_count'):,}")
    return 0 if complete else 3


if __name__ == "__main__":
    sys.exit(main())
