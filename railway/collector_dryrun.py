"""Run ONE custom WARN collector read-only and show what it keeps and drops (todo#3253).

`WARN GA: 2689 notices kept` says a scrape ran, not that it read today's rows.
This calls the same fetcher the import calls (sources/warn_custom.CUSTOM_STATES),
writes nothing and posts nothing, and prints the count, the date range, the
newest rows, and what `_entry` REJECTED and why (blank date, bad count, date out
of range), so a collector that silently drops the newest notices is visible.

    python3 railway/collector_dryrun.py GA [newest_n]
"""
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    state = argv[1].upper()
    try:
        newest_n = max(1, min(int(argv[2]), 50)) if len(argv) > 2 else 10
    except ValueError:
        print("newest_n must be a number")
        return 2
    from railway.sources import warn_custom as wc

    fetcher = wc.CUSTOM_STATES.get(state)
    if fetcher is None:
        print(f"no custom collector for {state}; known: {', '.join(sorted(wc.CUSTOM_STATES))}")
        return 2

    rejects = collections.Counter()
    samples = []
    real_entry = wc._entry

    def spy(st, company, jobs, date, city="", kind="", detail_url=""):
        out = real_entry(st, company, jobs, date, city, kind, detail_url)
        if out is None:
            why = ("blank company" if not (company or "").strip()
                   else "jobs <= 0 or > 100000" if not (0 < (jobs or 0) <= 100000)
                   else "blank date" if not date
                   else "date outside 2015..2028")
            rejects[why] += 1
            if len(samples) < 8:
                samples.append((why, str(company)[:60], jobs, date))
        return out

    wc._entry = spy
    try:
        entries = fetcher()
    finally:
        wc._entry = real_entry
    dates = sorted(e["layoff_date"] for e in entries if e.get("layoff_date"))
    print(f"{state}: kept={len(entries)} rejected={sum(rejects.values())} "
          f"min_date={dates[0] if dates else None} max_date={dates[-1] if dates else None}")
    for why, n in rejects.most_common():
        print(f"  rejected {n}: {why}")
    for s in samples:
        print(f"  rejected sample: {s}")
    newest = sorted(entries, key=lambda e: e.get("layoff_date") or "", reverse=True)[:newest_n]
    for e in newest:
        print(f"  newest: {e.get('layoff_date')} {e.get('job_count')} {e.get('company_name')}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
