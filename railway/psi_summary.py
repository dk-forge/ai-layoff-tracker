"""Read-only: summarize one PageSpeed Insights JSON response from stdin. Exit 1 on an API error."""
import json
import sys

d = json.load(sys.stdin)
if "error" in d:
    print("ERROR", d["error"].get("code"), str(d["error"].get("message", ""))[:120])
    sys.exit(1)
lh = d["lighthouseResult"]
a = lh["audits"]
print(
    "score", round(lh["categories"]["performance"]["score"] * 100),
    "LCP", a["largest-contentful-paint"]["displayValue"],
    "TBT", a["total-blocking-time"]["displayValue"],
    "CLS", a["cumulative-layout-shift"]["displayValue"],
)
