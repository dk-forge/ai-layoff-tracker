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

import json
import os
import re
import sys
import unicodedata

try:
    import duplicate_shape_scan as dss
except ModuleNotFoundError:
    from railway import duplicate_shape_scan as dss

WINDOW_DAYS = 60          # daily list
WEEKLY_WINDOW_DAYS = 365  # weekly list (Oracle: 133 days apart)
#: One verdict per judged pair. Four verdicts: "inside", "partly_inside" (carries
#: "overlap": the number of jobs counted twice), "separate", "unsure".
#: [{"small": id, "big": id, "verdict": ..., "overlap": n, "by": who, "on": date}]
#: A pair is only suppressed once judged inside, partly_inside or separate;
#: "unsure" keeps it in the list. Nothing here drops a pair by itself.
JUDGED_VERDICTS = {"inside", "partly_inside", "separate"}
VERDICTS = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "part_of_cut_verdicts.json")
#: The smaller row must be a real share of the bigger one, not noise.
MIN_SHARE, MAX_SHARE = 0.05, 0.90
_SUFFIX = re.compile(r"\b(inc|corp|corporation|co|ltd|llc|plc|group|holdings?|"
                     r"gmbh|ag|sa|nv|the)\b\.?")


def name_key(name):
    text = unicodedata.normalize("NFKC", str(name or "")).casefold()
    text = re.sub(r"\([^)]*\)", " ", text)
    # keep letters and digits of every script; drop punctuation only
    text = _SUFFIX.sub(" ", re.sub(r"[^\w ]|_", " ", text))
    return " ".join(text.split())


def _same_company(a, b):
    ka, kb = name_key(a.get("company_name")), name_key(b.get('company_name'))
    return bool(ka and kb) and (ka == kb or ka in kb.split() or kb in ka.split()
                                or ka.startswith(kb + " ") or kb.startswith(ka + " "))


def load_judged(path=VERDICTS):
    try:
        with open(path) as fh:
            return {(str(v["small"]), str(v["big"])) for v in json.load(fh)
                    if v["verdict"] in JUDGED_VERDICTS
                    and (v["verdict"] != "partly_inside" or int(v["overlap"]) > 0)}
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def is_part_of(small, big, window=WINDOW_DAYS, dateless=False):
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
    if dateless:   # exactly one side has no date: cannot be window-checked
        return (ds is None) != (db is None)
    return ds is not None and db is not None and abs((ds - db).days) <= window


#: The daily list is capped so a reviewer can finish it; largest effect first.
DAILY_CAP = 10


def capped(found, cap=DAILY_CAP):
    """Largest effect on the total first (the smaller row's job count)."""
    ranked = sorted(found, key=lambda p: (-int(p["small"]["job_count"]),
                                          str(p["small"].get("id"))))
    return ranked[:cap], max(0, len(ranked) - cap)


def scan(rows, window=WINDOW_DAYS, dateless=False, judged=None):
    judged = load_judged() if judged is None else judged
    usable = [r for r in rows if dss.eligible(r)]
    out = []
    for small in usable:
        for big in usable:
            if (str(small.get("id")), str(big.get("id"))) in judged:
                continue
            if is_part_of(small, big, window, dateless):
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
    weekly = "--weekly" in argv
    found = scan(rows, WEEKLY_WINDOW_DAYS if weekly else WINDOW_DAYS)
    nodate = scan(rows, dateless=True)
    print(f"scanned {len(rows)} rows, complete={complete}, window="
          f"{WEEKLY_WINDOW_DAYS if weekly else WINDOW_DAYS}d, flagged {len(found)} "
          f"+ {len(nodate)} dateless (review only)")
    shown, more = capped(found if weekly else found + nodate)
    if more:
        print(f"  ({more} more not shown: daily cap {DAILY_CAP}, largest effect first)")
    for p in shown:
        s, b = p["small"], p["big"]
        print(f"  {s.get('id')} {s.get('company_name')} {s.get('job_count'):,} "
              f"inside? {b.get('id')} {b.get('company_name')} {b.get('job_count'):,}")
    return 0 if complete else 3


if __name__ == "__main__":
    sys.exit(main())
