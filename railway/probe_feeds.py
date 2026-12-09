#!/usr/bin/env python3
"""Probe candidate news feeds from a machine with real egress. READ-ONLY.

For each candidate in railway/data/feed_candidates.json: HTTP status, whether
the body parses as RSS/Atom, item count, and whether robots.txt allows the
path. Prints one line each. Writes nothing and wires nothing: a candidate
becomes a source only after this probe is clean, twice, per
railway/sources/national_feeds.py. Certificate verification is never bypassed.
"""
import json
import sys
import urllib.error
import urllib.parse
import urllib.robotparser
from urllib.request import Request, urlopen  # third-party news hosts only, never the WP host, so the blog read budget does not apply
import xml.etree.ElementTree as ET
from pathlib import Path

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")


def fetch(url, timeout=20):
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=timeout) as r:
        return r.status, r.read(5_000_000)


def robots_allows(url):
    p = urllib.parse.urlparse(url)
    rp = urllib.robotparser.RobotFileParser()
    try:
        status, body = fetch(f"{p.scheme}://{p.netloc}/robots.txt")
        rp.parse(body.decode("utf-8", "replace").splitlines())
        return "yes" if rp.can_fetch(UA, url) else "NO"
    except Exception as e:  # unreadable robots is UNKNOWN, never a pass
        return f"UNKNOWN({type(e).__name__})"


def probe(name, url):
    try:
        status, body = fetch(url)
    except urllib.error.HTTPError as e:
        return f"{name}: HTTP {e.code}"
    except Exception as e:
        return f"{name}: ERROR {type(e).__name__}"
    try:
        root = ET.fromstring(body)
    except ET.ParseError as e:
        return f"{name}: HTTP {status} NOT-XML ({e})"
    items = [el for el in root.iter() if el.tag.split('}')[-1] in ("item", "entry")]
    return f"{name}: HTTP {status} parses, items={len(items)}, robots={robots_allows(url)}"


def main():
    cands = json.loads(Path(__file__).with_name("data").joinpath("feed_candidates.json").read_text())
    for country, rows in cands.items():
        if country.startswith("_"):
            continue
        print(f"== {country}")
        for name, url in rows:
            print("  " + probe(name, url) + f"  <{url}>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
