"""Read-only: print what Google sees on the tracker hubs (title, meta description,
canonical, H1/H2 count, JSON-LD types, fetch time, HTML size). Writes nothing.

Exit 0 when every page was read with status 200, 2 when a page answered with a
non-200 status, 3 (UNKNOWN) when a page could not be read at all. Reads go through
blog_read_cache like every other production read of the blog host, so the
timing is of a possibly cached read and can understate real TTFB.
"""
import json
import re
import sys
from html.parser import HTMLParser

import requests

import blog_read_cache as reads

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
BASE = "https://asktherecruiter.com/blog"
URLS = [
    "/ai-layoff-tracker/", "/ai-layoffs-2026-drivers-and-outlook/", "/company-layoffs/", "/company-layoffs/rockstar-games/",
    "/company-layoffs/linde/", "/talent-intelligence-tracker/",
    "/talent-intelligence-tracker/company/starbucks/",
    # rollup page types (gap check 2026-12-13)
    "/ai-layoff-tracker/report/2026/", "/ai-layoff-tracker/report/2026-11/",
    "/country-layoffs/united-states/", "/state-layoffs/california/",
    "/industry-layoffs/technology/",
]


class Head(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self.meta_description = None
        self.canonical = None
        self.h1 = []
        self.h2_count = 0
        self.ld = []
        self._in = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "meta" and a.get("name", "").lower() == "description":
            self.meta_description = a.get("content")
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical = a.get("href")
        elif tag == "h2":
            self.h2_count += 1
        elif tag in ("title", "h1") or (tag == "script" and "ld+json" in a.get("type", "")):
            self._in, self._buf = tag, []

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag != self._in:
            return
        text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        if tag == "title" and self.title is None:
            self.title = text
        elif tag == "h1":
            self.h1.append(text)
        elif tag == "script":
            self.ld.append("".join(self._buf))
        self._in = None


def ld_types(blobs):
    types = set()
    for blob in blobs:
        try:
            j = json.loads(blob)
        except ValueError:
            continue
        for n in (j.get("@graph", [j]) if isinstance(j, dict) else j):
            if isinstance(n, dict) and n.get("@type"):
                types.add(str(n["@type"]))
    return sorted(types)


def heavy_blocks(html, top=8):
    """The largest inline script/style blocks: bytes, tag, id/type, first 80 chars."""
    out = []
    for m in re.finditer(r"<(script|style)([^>]*)>(.*?)</\1>", html, re.S | re.I):
        body = m.group(3)
        attrs = m.group(2)
        ident = re.search(r'(?:id|type)=["\']([^"\']+)', attrs)
        out.append((len(body), m.group(1).lower(), ident.group(1) if ident else "",
                    re.sub(r"\s+", " ", body[:80])))
    out.sort(reverse=True)
    return [{"bytes": b, "tag": t, "id_or_type": i, "starts": st} for b, t, i, st in out[:top]]


def main():
    unreadable = bad_status = 0
    for path in URLS:
        try:
            r = reads.get(BASE + path, getter=requests.get, headers={"User-Agent": UA}, timeout=30)
        except Exception as e:  # noqa: BLE001 - report and carry on to the next page
            print(json.dumps({"path": path, "error": str(e)[:200]}))
            unreadable += 1
            continue
        if r.status_code != 200:
            bad_status += 1
        h = Head()
        h.feed(r.text)
        print(json.dumps({
            "path": path, "status": r.status_code,
            "fetch_s": round(r.elapsed.total_seconds(), 2) if hasattr(r, "elapsed") else None,
            "html_kb": len(r.text) // 1024, "title": h.title,
            "meta_description": h.meta_description, "canonical": h.canonical,
            "h1": h.h1, "h2_count": h.h2_count,
            "inline_total_kb": sum(b["bytes"] for b in heavy_blocks(r.text, 10**6)) // 1024,
            "heaviest_inline": heavy_blocks(r.text),
            "links_to_analysis": "ai-layoffs-2026-drivers-and-outlook/" in r.text, "jsonld_types": ld_types(h.ld),
        }, indent=1))
    if unreadable:
        print("UNKNOWN: %d page(s) could not be read" % unreadable)
        return 3
    return 2 if bad_status else 0


if __name__ == "__main__":
    sys.exit(main())
