"""Validate a local robots/sitemap snapshot and list its URLs by page type."""

import argparse
from datetime import date, datetime
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

BASE = "https://asktherecruiter.com/blog/"
INDEX = "sitemap_index.xml"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
REQUIRED_CHILDREN = {
    "company-layoffs-sitemap.xml",
    "layoff-reports-sitemap.xml",
    "layoff-editions-sitemap.xml",
    "layoff-digest-sitemap.xml",
    "layoff-logs-sitemap.xml",
}
PAGE_TYPES = (
    (r"company-layoffs/", "company_hub"),
    (r"company-layoffs/[^/]+/", "company"),
    (r"country-layoffs/[^/]+/", "country"),
    (r"state-layoffs/[^/]+/", "state"),
    (r"industry-layoffs/[^/]+/", "industry"),
    (r"layoff/[^/]+/", "layoff_entry"),
    (r"ai-layoff-tracker/report/archive/", "report_archive"),
    (r"ai-layoff-tracker/report/\d{4}/", "report_year"),
    (r"ai-layoff-tracker/report/\d{4}-Q[1-4]/", "report_quarter"),
    (r"ai-layoff-tracker/report/\d{4}-\d{2}/", "report_month"),
    (r"ai-layoff-tracker/editions/", "editions_hub"),
    (r"ai-layoff-tracker/editions/weekly/[^/]+/", "weekly_edition"),
    (r"ai-layoff-tracker/digest/", "digest_hub"),
    (r"ai-layoff-tracker/digest/\d{4}-\d{2}-\d{2}/", "public_digest"),
    (r"ai-layoff-tracker/corrections/", "corrections"),
    (r"ai-layoff-tracker/update-log/", "update_log"),
)
LASTMOD = re.compile(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2}))?")


def read_entries(path, root_tag, entry_tag):
    try:
        # Sitemap protocol limits each uncompressed file to 50 MB and 50,000 entries.
        with path.open("rb") as stream:
            data = stream.read(52_428_801)
        if len(data) > 52_428_800:
            raise ValueError(f"{path.name}: exceeds 50 MB")
        root = ET.fromstring(data)
    except (OSError, ET.ParseError) as exc:
        raise ValueError(f"{path.name}: {exc}") from exc
    if root.tag != NS + root_tag or not 1 <= len(root) <= 50_000:
        raise ValueError(f"{path.name}: expected a nonempty {root_tag} within the entry limit")

    for entry in root:
        locs = entry.findall(NS + "loc")
        dates = entry.findall(NS + "lastmod")
        if entry.tag != NS + entry_tag or len(locs) != 1 or len(locs[0]) or len(dates) > 1:
            raise ValueError(f"{path.name}: malformed {entry_tag} entry")
        url = locs[0].text or ""
        if (not url.startswith(BASE) or len(url) > 2048 or "#" in url
                or any(char.isspace() or ord(char) < 32 for char in url)):
            raise ValueError(f"{path.name}: expected an absolute blog URL, got {url!r}")

        lastmod = None
        if dates:
            lastmod = dates[0].text or ""
            try:
                if len(dates[0]) or not LASTMOD.fullmatch(lastmod):
                    raise ValueError
                parser = datetime.fromisoformat if "T" in lastmod else date.fromisoformat
                parser(lastmod)
            except ValueError:
                raise ValueError(f"{path.name}: invalid lastmod for {url}: {lastmod!r}") from None
        yield url, lastmod


def inventory(snapshot, expected_urls=()):
    robots = (snapshot / "robots.txt").read_text(encoding="utf-8-sig")
    directives = (line.partition("#")[0].partition(":") for line in robots.splitlines())
    sitemap_lines = {value.strip() for key, _, value in directives if key.strip().lower() == "sitemap"}
    if BASE + INDEX not in sitemap_lines:
        raise ValueError(f"robots.txt does not advertise {BASE}{INDEX}")

    children = set()
    for url, _ in read_entries(snapshot / INDEX, "sitemapindex", "sitemap"):
        name = url.removeprefix(BASE)
        if not re.fullmatch(r"[a-zA-Z0-9_-]+\.xml", name) or name == INDEX:
            raise ValueError(f"{INDEX}: unexpected sitemap location {url}")
        if name in children:
            raise ValueError(f"{INDEX}: duplicate child {url}")
        children.add(name)
    missing = REQUIRED_CHILDREN - children
    if missing:
        raise ValueError(f"{INDEX}: missing child sitemaps: {', '.join(sorted(missing))}")

    groups = {}
    seen = set()
    for name in sorted(children):
        # Native post, page and taxonomy maps can be split into numbered files.
        native_type = re.sub(r"-sitemap\d*\.xml$", "", name)
        for url, lastmod in read_entries(snapshot / name, "urlset", "url"):
            if url in seen:
                raise ValueError(f"{name}: duplicate URL {url}")
            seen.add(url)
            path = urlsplit(url).path.removeprefix("/blog/")
            page_type = next((label for pattern, label in PAGE_TYPES if re.fullmatch(pattern, path)), native_type)
            groups.setdefault(page_type, []).append({"url": url, "lastmod": lastmod, "sitemap": BASE + name})

    missing_urls = set(expected_urls) - seen
    if missing_urls:
        raise ValueError("Indexable URLs missing from sitemaps: " + ", ".join(sorted(missing_urls)))
    return {key: sorted(rows, key=lambda row: row["url"]) for key, rows in sorted(groups.items())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="directory with root robots.txt, sitemap index and XML children")
    parser.add_argument("--expected-urls", type=Path, help="independent list of indexable URLs, one per line")
    args = parser.parse_args()
    try:
        expected = args.expected_urls.read_text(encoding="utf-8").split() if args.expected_urls else ()
        groups = inventory(args.snapshot, expected)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps({name: {"count": len(rows), "urls": rows} for name, rows in groups.items()}, indent=2))


if __name__ == "__main__":
    main()
