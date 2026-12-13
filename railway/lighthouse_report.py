"""Summarise Lighthouse JSON files (lab data): score, vitals, LCP element, the
render-blocking, unused-CSS/JS and main-thread savings. Read-only; stdin-free."""
import json
import sys

KEYS = ("first-contentful-paint", "largest-contentful-paint", "total-blocking-time",
        "cumulative-layout-shift", "speed-index", "interactive", "total-byte-weight")


def summarise(paths, label):
    """paths: comma-separated JSON files (repeat runs). One run on a shared box
    swings about 15 points, so the detail shown is the MEDIAN-score run."""
    runs = sorted((json.load(open(q)) for q in paths.split(",")),
                  key=lambda r: r["categories"]["performance"]["score"] or 0)
    d = runs[len(runs) // 2]
    if len(runs) > 1:
        print("== %s: %d runs, scores %s, median shown" % (
            label, len(runs), [round((r["categories"]["performance"]["score"] or 0) * 100) for r in runs]))
    a = d["audits"]
    print("==", label, "(lab data, mobile profile)")
    print("performance score:", d["categories"]["performance"]["score"])
    for k in KEYS:
        print(" ", k, a[k].get("displayValue"))
    lcp = a.get("largest-contentful-paint-element", {}).get("details", {}).get("items", [])
    for it in lcp[:1]:
        for sub in it.get("items", [])[:1]:
            node = sub.get("node", {})
            print("  LCP element:", node.get("selector"), "|", (node.get("snippet") or "")[:100])
    for k in ("render-blocking-resources", "unused-css-rules", "unused-javascript",
              "unminified-javascript", "bootup-time", "mainthread-work-breakdown",
              "layout-shifts", "third-party-summary"):
        au = a.get(k)
        if not au:
            continue
        items = au.get("details", {}).get("items", [])
        print(" ", k, "-", au.get("displayValue", ""), "|", len(items), "items")
        for it in items[:4]:
            name = it.get("url") or it.get("groupLabel") or it.get("entity") or it.get("node", {}).get("selector") or ""
            val = it.get("wastedBytes") or it.get("wastedMs") or it.get("total") or it.get("score") or ""
            print("     ", str(name)[:90], val)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        label, _, path = arg.partition("=")
        summarise(path, label)
