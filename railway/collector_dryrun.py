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


def _diagnose(state, wc):
    """GA only: say what the landing page returned (status, size, nonce-shaped text)."""
    if state != "GA":
        return
    import re
    import requests
    r = wc.blog_reads.get("https://www.tcsg.edu/warn-public-view/", getter=requests.get,
                          headers=wc.UA, timeout=wc.TIMEOUT)
    t = r.text
    print(f"  landing: status={r.status_code} bytes={len(t)} final_url={r.url}")
    print(f"  title: {re.findall(r'<title>(.*?)</title>', t, re.S)[:1]}")
    m = (re.search(r'"action":"gv_datatables_data"[^}]*?"nonce":"([0-9a-f]{10})"', t)
         or re.search(r'"nonce":"([0-9a-f]{10})"[^}]*?"action":"gv_datatables_data"', t))
    if m:
        p = requests.post("https://www.tcsg.edu/wp-admin/admin-ajax.php",
                          data={"action": "gv_datatables_data", "view_id": "77460",
                                "post_id": "77462", "nonce": m.group(1), "getData": "false",
                                "draw": "1", "start": "0", "length": "-1"},
                          headers={**wc.UA, "Referer": "https://www.tcsg.edu/warn-public-view/"},
                          timeout=120)
        print(f"  ajax: status={p.status_code} bytes={len(p.text)} head={p.text[:400]!r}")
    i = t.find("gv_datatables_data")
    if i >= 0:
        print(f"  ajax_cfg: {t[max(0, i - 300):i + 900]!r}")
    for needle in ("gv_datatables_data", "nonce", "gravityview", "cf-challenge", "Just a moment"):
        for m in list(re.finditer(needle, t))[:2]:
            print(f"  {needle}: ...{t[max(0, m.start() - 60):m.end() + 90]!r}")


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
    except Exception as exc:  # show WHY a collector is broken, then exit non-zero
        print(f"{state}: FETCH FAILED: {type(exc).__name__}: {exc}")
        _diagnose(state, wc)
        return 1
    finally:
        wc._entry = real_entry
    if not entries:
        print(f"{state}: fetcher returned ZERO rows without raising")
        _diagnose(state, wc)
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
