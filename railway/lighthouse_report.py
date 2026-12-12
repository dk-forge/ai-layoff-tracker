"""Summarise Lighthouse JSON files (lab data): score, vitals, LCP element, the
render-blocking, unused-CSS/JS and main-thread savings. Read-only; stdin-free."""
import json
import sys

KEYS = ("first-contentful-paint", "largest-contentful-paint", "total-blocking-time",
        "cumulative-layout-shift", "speed-index", "interactive", "total-byte-weight")


def summarise(path, label):
    d = json.load(open(path))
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
