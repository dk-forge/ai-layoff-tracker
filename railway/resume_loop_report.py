"""Print the layoff-to-resume click counts (dk-forge/todo#2983).

Reads GET /layoffs/v1/resume-clicks?days=N (keyed) and prints totals per
medium (company-page, digest-email) and the companies whose line was followed
most. Stdlib only, read-only, no paid call.

    WP_SITE_URL=https://asktherecruiter.com/blog WP_API_KEY=... \\
        python3 railway/resume_loop_report.py --days 28

Exit 0 printed a reading. Exit 3 means it could not read one (no key, host
unreachable): that is UNKNOWN, never zero clicks. Read `human` and `bot`
apart, and the two media apart: a mail scanner with a browser user agent is
counted as human, which inflates digest-email and not company-page. See
includes/resume-click.php for what is and is not counted.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

try:  # Every production read of the host spends the shared read budget.
    import blog_read_cache as blog_reads
except ModuleNotFoundError:  # pragma: no cover - imported as railway.<module>
    from railway import blog_read_cache as blog_reads

UA = "AiLayoffTracker/1.0 (+https://asktherecruiter.com)"
TIMEOUT = 30
TOP = 15


def _fetch(url: str, headers: dict, timeout: int) -> dict:
    req = urllib.request.Request(url, headers=headers)
    with blog_reads.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _count(row: object, key: str) -> bool:
    value = row.get(key) if isinstance(row, dict) else None
    return type(value) is int and value >= 0


def is_reading(payload: object) -> bool:
    """True only for a complete reading; anything less is UNKNOWN, never zero."""
    if not isinstance(payload, dict):
        return False
    totals, rows = payload.get("totals"), payload.get("by_slug")
    return (isinstance(payload.get("from"), str) and isinstance(payload.get("to"), str)
            and isinstance(totals, dict) and isinstance(rows, list)
            and all(_count(totals.get(m), k) for m in ("company-page", "digest-email")
                    for k in ("human", "bot"))
            and all(_count(r, "human") for r in rows))


def summarize(payload: dict) -> str:
    lines = [f"Layoff-to-resume clicks, {payload.get('from')} to {payload.get('to')}"]
    for medium in ("company-page", "digest-email"):
        t = (payload.get("totals") or {}).get(medium) or {}
        lines.append(f"  {medium:<13} {int(t.get('human', 0))} human  {int(t.get('bot', 0))} bot")
    rows = [r for r in (payload.get("by_slug") or []) if int(r.get("human", 0)) > 0][:TOP]
    if rows:
        lines.append(f"Most followed (human, top {TOP}):")
        for r in rows:
            lines.append(f"  {int(r['human']):>5}  {r.get('medium', '')}  {r.get('slug', '')}")
    else:
        lines.append("No human click counted in this window.")
    return "\n".join(lines)


def main(argv=None, env=None, fetch=_fetch) -> int:
    env = os.environ if env is None else env
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=int, default=28)
    args = ap.parse_args(argv)
    site = (env.get("WP_SITE_URL") or "https://asktherecruiter.com/blog").rstrip("/")
    key = env.get("WP_API_KEY") or ""
    if not key:
        print("UNKNOWN: WP_API_KEY is not set, so the count could not be read.")
        return 3
    url = f"{site}/wp-json/layoffs/v1/resume-clicks?days={max(1, min(400, args.days))}"
    try:
        payload = fetch(url, {"X-Layoff-API-Key": key, "User-Agent": UA}, TIMEOUT)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        print(f"UNKNOWN: could not read the count ({type(exc).__name__}).")
        return 3
    if not is_reading(payload):
        print("UNKNOWN: the answer was not a complete click reading.")
        return 3
    print(summarize(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
