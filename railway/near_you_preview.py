"""Dry-run render of the "Near you" digest section from LIVE rows (todo#3738). Sends nothing.

    python3 railway/near_you_preview.py OUT_DIR [--from 2026-12-22 --to 2026-12-29]

For three sample readers (San Francisco Bay, New York, a weekly reader with two places) it reads
the public layoff API (no key, read only), runs the real PHP functions of
includes/digest-near-you.php (scope chain state -> country, rows only as stored) and writes one
HTML file per reader into OUT_DIR, wrapped in a plain email frame. Open them at 1280 and 375 px.
No recipient, no credential, no send.

The email also admits rows by `updated_at` (a row edited in the window); the public API has no such
filter, so a preview can omit a row that was only edited, never one announced in the window.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request

import blog_read_cache  # noqa: E402
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "wordpress-plugin" / "ai-layoff-tracker" / "includes" / "digest-near-you.php"
API = "https://asktherecruiter.com/blog/wp-json/layoffs/v1/query"
UA = "Mozilla/5.0 (X11; Linux x86_64) near-you-preview"

READERS = {
    "sf-bay-daily": {"cadence": "daily", "places": [("gn:sf", "San Francisco Bay Area (shown as California)")]},
    "new-york-daily": {"cadence": "daily", "places": [("gn:nyc", "New York")]},
    "multi-place-weekly": {"cadence": "weekly", "places": [("gn:nyc", "New York"), ("DE", "Germany")]},
}
RESOLVE = {
    "gn:sf": {"city": "San Francisco", "state": "US-CA", "country": "US"},
    "gn:nyc": {"city": "New York", "state": "US-NY", "country": "US"},
    "DE": {"city": "", "state": "", "country": "DE"},
}
LOC = {"countries": {"US": {"n": "United States"}, "DE": {"n": "Germany"}},
       "admin": {"US-CA": {"n": "California"}, "US-NY": {"n": "New York"}}}

HARNESS = r"""<?php
define('ABSPATH', '/');
function esc_html($s) { return htmlspecialchars((string) $s, ENT_QUOTES); }
function esc_url($s) { return htmlspecialchars((string) $s, ENT_QUOTES); }
$RES = json_decode(%s, true);
function alt_locations_resolve($p) { global $RES; return $RES[$p] ?? null; }
require %s;
$in = json_decode(file_get_contents('php://stdin'), true);
$scopes = alt_near_you_scopes($in['signup_places'], $in['loc']);
$sec = alt_near_you_sections(alt_near_you_pick_each($scopes, function ($s) use ($in) { return $in['rows'][$s['level'] . ':' . ($s['level'] === 'state' ? $s['state'] : $s['country'])] ?? array(); }));
echo json_encode(array('scopes' => $scopes, 'html' => $sec ? $sec['html'] : null, 'text' => $sec ? $sec['text'] : null));
"""


def fetch_rows(scope: dict, start: str, end: str) -> list[dict]:
    q = {"from": start, "to": end, "sort": "job_count", "order": "desc", "per_page": 5,
         "date_basis": "notice"}  # same window column as the email: COALESCE(announcement_date, layoff_date)
    q["state" if scope["level"] == "state" else "country"] = scope["state"] if scope["level"] == "state" else scope["country"]
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers={"User-Agent": UA})
    with blog_read_cache.urlopen(req, timeout=30) as r:
        data = json.load(r)["data"]
    return [{"company": d["company_name"], "job_count": d["job_count"],
             "d": d.get("announcement_date") or d["layoff_date"],
             "eff": d.get("layoff_date") or "", "ann": d.get("announcement_date") or "", "st": d.get("source_type") or "", "url": d.get("source_url") or ""} for d in data]


def render(reader: dict, start: str, end: str) -> dict:
    choices = {"place": {"value": reader["places"][0][0]},
               "other": [{"value": v} for v, _ in reader["places"][1:]]}
    code = HARNESS % (json.dumps(json.dumps(RESOLVE)), json.dumps(str(MOD)))
    first = _php(code, {"signup_places": json.dumps(choices), "loc": LOC, "rows": {}})
    rows = {}
    for s in first["scopes"]:
        key = s["level"] + ":" + (s["state"] if s["level"] == "state" else s["country"])
        rows[key] = fetch_rows(s, start, end)
    return _php(code, {"signup_places": json.dumps(choices), "loc": LOC, "rows": rows})


def _php(code: str, payload: dict) -> dict:
    p = subprocess.run([shutil.which("php") or "php", "-r", code.replace("<?php", "", 1)],
                       input=json.dumps(payload), capture_output=True, text=True, timeout=30)
    if p.returncode != 0:
        raise RuntimeError(p.stderr + p.stdout)
    return json.loads(p.stdout)


FRAME = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title></head>
<body style="margin:0;background:#f4f5f7;font-family:Arial,Helvetica,sans-serif;color:#1b1f24;">
<div style="max-width:600px;margin:0 auto;background:#fff;padding:20px 22px;line-height:1.5;font-size:16px;">
<p style="margin:0 0 4px;font-size:13px;color:#555;">DRY RUN, nothing was sent. {cadence} edition, sample reader: {who}. Rows read live {start} to {end}.</p>
<h1 style="font-size:20px;margin:12px 0;">AI Layoff Tracker</h1>
{section}
<p style="font-size:13px;color:#555;margin-top:18px;">The shared World sections follow here in the real email.</p>
</div></body></html>"""


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    out = Path(argv[0]); out.mkdir(parents=True, exist_ok=True)
    args = argv[1:]
    end = args[args.index("--to") + 1] if "--to" in args else __import__("datetime").date.today().isoformat()
    start = args[args.index("--from") + 1] if "--from" in args else (
        __import__("datetime").date.fromisoformat(end) - __import__("datetime").timedelta(days=7)).isoformat()
    for name, reader in READERS.items():
        res = render(reader, start, end)
        section = res["html"] or "<p>No stored rows for this reader's places in this window: no Near you section.</p>"
        who = " + ".join(n for _, n in reader["places"])
        (out / f"{name}.html").write_text(FRAME.format(title=name, cadence=reader["cadence"].title(), who=who,
                                                      start=start, end=end, section=section), encoding="utf-8")
        (out / f"{name}.txt").write_text((res["text"] or "(no section)") + "\n", encoding="utf-8")
        print(name, [s["level"] + ":" + s["name"] for s in res["scopes"]], "section" if res["html"] else "none")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
