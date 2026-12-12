"""Read-only: print what Google sees on the tracker hubs (title, meta description,
canonical, H1/H2 count, JSON-LD types, TTFB, HTML size). Writes nothing."""
import re, sys, time, json, urllib.request

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
BASE = "https://asktherecruiter.com/blog"
URLS = [
    "/ai-layoff-tracker/", "/company-layoffs/", "/company-layoffs/rockstar-games/",
    "/company-layoffs/linde/", "/talent-intelligence-tracker/",
    "/talent-intelligence-tracker/company/starbucks/",
]

def first(rx, html):
    m = re.search(rx, html, re.S | re.I)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else None

for path in URLS:
    url = BASE + path + "?cb=%d" % int(time.time())
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            ttfb = time.time() - t0
            html = r.read().decode("utf-8", "replace")
            status = r.status
    except Exception as e:  # noqa
        print(path, "ERROR", e)
        continue
    types = set()
    for blob in re.findall(r'<script[^>]+ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            j = json.loads(blob)
        except Exception:
            continue
        for n in (j.get("@graph", [j]) if isinstance(j, dict) else j):
            if isinstance(n, dict) and n.get("@type"):
                types.add(str(n["@type"]))
    print(json.dumps({
        "path": path, "status": status, "ttfb_s": round(ttfb, 2), "html_kb": len(html) // 1024,
        "title": first(r"<title[^>]*>(.*?)</title>", html),
        "meta_description": first(r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', html),
        "canonical": first(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\'](.*?)["\']', html),
        "h1": [re.sub(r"<[^>]+>|\s+", " ", h).strip() for h in re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)],
        "h2_count": len(re.findall(r"<h2", html, re.I)),
        "jsonld_types": sorted(types),
    }, indent=1))
