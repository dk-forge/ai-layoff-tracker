"""Weekly finish line: is this tracker at 100%? Shown, not claimed.

Owner ruling 2026-11-18 ("set finish lines"). PASS means ALL of:
  1. every public page returns 200
  2. no broken internal links
  3. every number shown has a source link
  4. a UTM-tagged sign-up CTA is visible at phone (390px) AND desktop (1280px)
  5. the data was refreshed within 7 days (from a data endpoint, never page metadata)

No LLM, no key, no database write. Stdlib plus headless Chrome through cdp.py
(the same client contrast_audit uses), so nothing new is installed.

The SAME file lives in dk-forge/ai-layoff-tracker (railway/finish_line.py) and
dk-forge/talent-intelligence-tracker (finish_line.py). Change both.

Usage:
  python3 finish_line.py --name "AI Layoff Tracker" \
      --base https://asktherecruiter.com/blog/talent-intelligence-tracker/ \
      --json finish_line_status.json --summary "$GITHUB_STEP_SUMMARY"
Exit 0 = PASS, 1 = FAIL (UNKNOWN counts as FAIL: "could not check" is never a pass).
"""
from __future__ import annotations

try:
    import blog_read_cache as blog_reads
except ModuleNotFoundError:
    from railway import blog_read_cache as blog_reads

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

UA = "dk-forge-finish-line/1.0 (+weekly self-check)"
HOST = "asktherecruiter.com"
FRESH_DAYS = 7
PHONE, DESKTOP = 390, 1280

#: The shared hourly blog-read cap (blog_read_cache.ReadLimited) refused the
#: read: no request reached the site, so the page/link is NOT CHECKED, not
#: broken. link_check.py already carries this exact fix for the same cache
#: (its NOT_CHECKED, "2026-11-24..28 this read as 'BROKEN 0'"); finish_line's
#: own fetch lacked it, so run 46360027755 reported 25 cap refusals as
#: "broken internal links".
NOT_CHECKED = -1
SKIP_PATH = re.compile(r"/(wp-json|wp-admin|wp-login|feed|xmlrpc)\b|\.(xml|json|csv|png|jpe?g|webp|svg|pdf|css|js)$", re.I)

# What counts as "a number shown": grouped thousands, percentages, money, any
# 3+ digit figure, and 1-2 digit COUNTS ("42 jobs added") - a small number
# followed by a lowercase word that is not a time unit or "of". Dates such as
# "31 July" / "Nov 18," and clock times are not counts and stay out. Years are
# dropped in the page (YEARISH). Shared with the tests through this constant.
NUM_PATTERN = (r"(?:[$\u20ac\u00a3]\s?)?\b\d{1,3}(?:,\d{3})+\b|\b\d+(?:\.\d+)?\s?%"
               r"|[$\u20ac\u00a3]\s?\d+(?:\.\d+)?\s?(?:[kKmMbB]n?|million|billion)?|\b\d{3,}\b"
               r"|\b\d{1,2}(?=\s[a-z])(?!\s(?:days?|hours?|minutes?|weeks?|months?|years?|am|pm|of)\b)")

# Run in the page: numbers shown without a source link nearby.
NUMBERS_JS = r"""
(() => {
  const SKIP = 'script,style,noscript,nav,header,footer,form,button,select,option,svg,[aria-hidden="true"],.screen-reader-text';
  const NUM = new RegExp(__NUM__, 'g');
  const YEARISH = /^(19|20)\d{2}$/;
  const BLOCK = 'li,tr,p,dd,dt,td,th,figure,figcaption,blockquote,h1,h2,h3,h4,h5,h6,div';
  // The ROW or CARD a number belongs to: structural containers first, so a
  // badge strip inside a card (e.g. .tit-card-badges in li.tit-card) never
  // stands in for the card that carries the source link.
  const CARD_STRUCT = 'tr,li,article,figure';
  const CARD_CLASS = '[class*="card"]:not([class*="card-"]),[class*="stat"],[class*="kpi"]';
  const OWN_CTA = /^https?:\/\/(www\.)?asktherecruiter\.com\/(?!blog\/)/i;
  const sourced = (el) => {
    if (!el) return false;
    for (const a of el.querySelectorAll('a[href]')) {
      // A citation is an OUTBOUND link (another host) or one explicitly marked as a
      // source; a same-site permalink ("Full entry on this site") or nav is not.
      const h = a.getAttribute('href') || '';
      // Skip only OUR sign-up CTA (by destination or class); publisher links
      // that happen to carry utm_ parameters are still real citations.
      if (h.startsWith('#') || OWN_CTA.test(h) || /\b(cta|signup|sign-up)\b/i.test(a.className || '')) continue;
      const marked = /\b(source|citation|cite)\b/i.test((a.className || '') + ' ' + (a.getAttribute('rel') || ''))
        || /\b(card-src|source|citation)\b/i.test(a.parentElement ? (a.parentElement.className || '') : '');
      let other = false;
      try { other = new URL(a.href, location.href).host !== location.host; } catch (e) { other = false; }
      if (other || marked) return true;
    }
    return false;
  };
  // THE ONE SOURCE LINE (owner decision 2026-12-29): a page or section that
  // carries a "Source: how we count" link (class src-how) covers the totals the
  // tracker computes itself. A figure from one filing or article still has to
  // carry its own link; that case never relies on this.
  const covered = (el) => {
    // A row, list item, article or figure is ONE entry from one filing or article:
    // it carries its own source link, and the section line never stands in for it.
    // Only a table or list that a template marks data-own-totals (our own computed
    // numbers) is covered by the line; anything unmarked stays an entry, so a
    // filing row that lost its link still fails. data-entry forces an entry anywhere.
    if (el.closest('[data-entry]')) return false;
    const entry = el.closest('tr,li,article,figure');
    if (entry && !entry.closest('[data-own-totals]')) return false;
    for (let n = el; n && n !== document.body; n = n.parentElement) {
      if (n.matches && n.matches('section,[data-src-scope]')) return Array.from(n.querySelectorAll('a.src-how')).some((a) => a.closest('section,[data-src-scope]') === n);
    }
    return false;
  };
  const root = document.querySelector('main, article, #content, .entry-content') || document.body;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const out = []; let total = 0; const seen = new Set();
  while (walker.nextNode()) {
    const t = walker.currentNode; const p = t.parentElement;
    if (!p || p.closest(SKIP) || p.closest('a')) continue;
    const st = getComputedStyle(p); if (st.display === 'none' || st.visibility === 'hidden') continue;
    // Judge the BLOCK's whole text, not this text node: "<strong>42</strong> jobs"
    // or a value span beside its label span only reads as a count together.
    const block = p.closest(BLOCK) || p;
    if (seen.has(block)) continue; seen.add(block);
    // innerText is '' for a rendered block with no visible words (an empty paragraph
    // that only wraps a script); textContent would then read the script's code.
    const blockText = (block.innerText != null ? block.innerText : (block.textContent || '')).replace(/\s+/g, ' ');
    const hits = (blockText.match(NUM) || []).filter(n => !YEARISH.test(n.trim()));
    if (!hits.length) continue;
    total += 1;
    const card = block.closest(CARD_STRUCT) || block.closest(CARD_CLASS);
    if (sourced(block) || sourced(card) || covered(block)) continue;
    out.push((block.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 120));
  }
  return JSON.stringify({total, unsourced: out});
})()
"""

def numbers_js() -> str:
    return NUMBERS_JS.replace("__NUM__", json.dumps(NUM_PATTERN))


# Run in the page: is a UTM-tagged CTA to the product visible at this width?
CTA_JS = r"""
(() => {
  for (const a of document.querySelectorAll('a[href*="utm_"]')) {
    let u; try { u = new URL(a.href); } catch (e) { continue; }
    if (!/(^|\.)asktherecruiter\.com$/.test(u.hostname) || u.pathname.startsWith('/blog')) continue;
    const r = a.getBoundingClientRect(); const st = getComputedStyle(a);
    if (r.width > 0 && r.height > 0 && st.visibility !== 'hidden' && st.display !== 'none' && parseFloat(st.opacity || '1') > 0)
      return a.href;
  }
  return '';
})()
"""


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []
        self.dates: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        if tag == "time" and a.get("datetime"):
            self.dates.append(a["datetime"])


def parse(html: str) -> _Links:
    p = _Links()
    p.feed(html)
    return p


def normalise(href: str, page_url: str) -> str | None:
    """Absolute URL without fragment, or None for mailto/tel/js/anchors."""
    href = href.strip()
    if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
        return None
    url, _ = urllib.parse.urldefrag(urllib.parse.urljoin(page_url, href))
    return url if url.startswith(("http://", "https://")) else None


def is_internal(url: str) -> bool:
    host = urllib.parse.urlsplit(url).hostname or ""
    return host == HOST or host.endswith("." + HOST)


def in_scope(url: str, base) -> bool:
    """A page of THIS tracker (crawled), as opposed to a link we only check.
    `base` is one prefix or a tuple of them (the tracker home plus its sibling
    route families, e.g. /blog/company-layoffs/)."""
    u = urllib.parse.urlsplit(url)
    bases = (base,) if isinstance(base, str) else tuple(base)
    return url.startswith(bases) and not u.query and not SKIP_PATH.search(u.path)


def data_date(payload, key: str, today: dt.date) -> dt.date | None:
    """Newest date held under `key` anywhere in a JSON payload (e.g. /status
    last_updated, or every row's captured_at). This is the DATA's date: page
    metadata such as JSON-LD dateModified is rewritten on every request and
    would hide stale data, so it is never used."""
    found = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == key and isinstance(v, str):
                    m = DATE_RE.search(v)
                    if m:
                        try:
                            d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                        except ValueError:
                            continue
                        if d <= today:
                            found.append(d)
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(payload)
    return max(found) if found else None


def fetch_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with blog_reads.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 - UNKNOWN, reported as FAIL
        return None


DATE_RE = re.compile(r"(?<!\d)(20\d{2})-([01]\d)-([0-3]\d)(?!\d)")


def fetch(url: str, timeout: int = 30) -> tuple[int, str]:
    """GET once; a network error or 5xx is retried twice with a pause, so one
    slow answer from a shared host is not reported as a broken page."""
    for attempt in range(3):
        status, body = _fetch_once(url, timeout)
        # 429 is the host pacing this crawler, not a broken link (run 44386255585:
        # 320 feed links answered 429 mid-crawl and 200 on their own): back off
        # and ask again. A link still 429 after the retries stays reported.
        # NOT_CHECKED (the hourly read cap) never sent a request, so retrying
        # within the same hour cannot help - return it as-is immediately.
        if status == 200 or status == NOT_CHECKED or (0 < status < 500 and status != 429):
            return status, body
        pause = (20 if status == 429 else 3) * (attempt + 1)
        global _PAUSE_BUDGET
        if status == 429:
            # A host that keeps pacing us must not run the job past its timeout
            # (no report at all): past 30 minutes of 429 back-off, report as is.
            if _PAUSE_BUDGET < pause:
                return status, body
            _PAUSE_BUDGET -= pause
        time.sleep(pause)
    return status, body


_PAUSE_BUDGET = 1800  # seconds of 429 back-off per run


def iri_to_uri(url: str) -> str:
    """Percent-encode a link the way a browser does before requesting it.
    urllib refuses raw non-ASCII (country=Türkiye) and the old check counted
    that refusal as a broken link with status 0 (run 44386250165). Existing
    %-escapes and reserved characters are kept."""
    return urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%~")


def _fetch_once(url: str, timeout: int, body_types: tuple = ("html",)) -> tuple[int, str]:
    req = urllib.request.Request(iri_to_uri(url), headers={"User-Agent": UA})
    try:
        with blog_reads.urlopen(req, timeout=timeout) as r:
            ctype = r.headers.get("Content-Type", "")
            body = r.read().decode("utf-8", "replace") if any(t in ctype for t in body_types) else ""
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, ""
    except blog_reads.ReadLimited:
        return NOT_CHECKED, ""
    except Exception as e:  # noqa: BLE001 - network failure is a result, not a crash
        return 0, f"{type(e).__name__}"


def crawl(base, max_pages: int, max_links: int, delay: float, get=fetch, scope=()):
    """BFS over the tracker's pages from one start URL or several (the home and
    each sibling route family). Returns (pages, bad_pages, bad_links, truncated,
    not_checked) - not_checked is the hourly read cap refusing a read, which is
    UNKNOWN, never counted as a broken page/link."""
    starts = [base] if isinstance(base, str) else list(base)
    queue, seen, pages = list(starts), set(starts), {}
    prefixes = tuple(starts) + tuple(scope)  # scope: route families with no index page of their own
    bad_pages: list[tuple[str, int]] = []
    not_checked: list[str] = []
    link_status: dict[str, int] = {}
    linked_from: dict[str, str] = {}
    truncated = False
    while queue:
        if len(pages) >= max_pages:
            truncated = True
            break
        url = queue.pop(0)
        status, html = get(url)
        pages[url] = html
        if status == NOT_CHECKED:
            not_checked.append(url)
            continue
        if status != 200:
            bad_pages.append((url, status))
            continue
        for href in parse(html).hrefs:
            u = normalise(href, url)
            if not u or not is_internal(u):
                continue
            if in_scope(u, prefixes):
                if u not in seen:
                    seen.add(u)
                    queue.append(u)
            else:
                linked_from.setdefault(u, url)
        time.sleep(delay)
    for u, src in list(linked_from.items())[:max_links]:
        if u in link_status:
            continue
        link_status[u], _ = get(u)
        time.sleep(delay)
    if len(linked_from) > max_links:
        truncated = True
    not_checked += [u for u, s in link_status.items() if s == NOT_CHECKED]
    bad_links = [(u, s, linked_from[u]) for u, s in link_status.items()
                 if (s >= 400 or s == 0) and not cloudflare_challenge(u, s)]
    bad_links += [(u, s, starts[0]) for u, s in bad_pages]
    return pages, bad_pages, bad_links, truncated, not_checked


def cloudflare_challenge(url: str, status: int) -> bool:
    """/jobs on asktherecruiter.com answers a visitor-check page (HTTP 403) to any client that is
    not a verified bot. Dk ruled on 24 Dec 2026 that this stays on permanently, so a 403 there is
    the rule working, not a broken link. Only that one path and only a 403: a 404 or 500 on /jobs
    is still broken, and the Cloudflare rule is never the thing to change."""
    p = urllib.parse.urlsplit(url)
    return (status == 403 and p.netloc == "asktherecruiter.com"
            and (p.path == "/jobs" or p.path.startswith("/jobs/")))


# ---- Crawl in parts ---------------------------------------------------------
# One run cannot read every page inside its caps (the ALT sitemaps hold ~14,000
# URLs), so "every page returns 200" stayed UNKNOWN forever. The sitemap list is
# split by a stable hash into N parts; each part reads only its own URLs (a CI
# matrix job per part), and `merge_parts` joins the part files. The merged
# claim covers the sitemap list only when EVERY part reported and EVERY listed
# URL was really read: a missing part or a read refused by the hourly cap stays
# UNKNOWN, never a pass.
import hashlib


def fetch_xml(url: str, timeout: int = 30) -> tuple[int, str]:
    """GET a sitemap: `fetch` keeps only HTML bodies, and sitemaps are served as XML."""
    for attempt in range(3):
        status, body = _fetch_once(url, timeout, body_types=("xml", "text", "html"))
        if status == 200 or status == NOT_CHECKED or (0 < status < 500 and status != 429):
            return status, body
        time.sleep(3 * (attempt + 1))
    return status, body


def _has_root(body: str, *roots: str) -> bool:
    """True when the body really is a sitemap document (an XML root element we
    expect), not a 200 challenge or maintenance page that merely has a body."""
    head = re.sub(r"<\?xml[^>]*\?>|<!--.*?-->", "", body or "", flags=re.S).lstrip()
    return any(re.match(rf"<(?:[A-Za-z0-9_]+:)?{r}[\s>]", head) for r in roots)


def sitemap_urls(index_url: str, get=fetch_xml, pattern: str = r"sitemap") -> tuple[list[str], list[str]]:
    """(urls, failed): every page URL in the sitemaps an index lists (index of
    sitemaps, or a plain urlset), sorted and deduplicated, and the sitemap
    URLs that could not be read. A failure is never a smaller inventory: the
    caller must treat any failed sitemap as UNKNOWN coverage."""
    status, body = get(index_url)
    if status != 200 or not _has_root(body, "sitemapindex", "urlset"):
        return [], [index_url]
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body)
    urls: set[str] = set()
    failed: list[str] = []
    for loc in locs:
        if loc.endswith(".xml") and re.search(pattern, loc):
            st, sub = get(loc)
            if st == 200 and _has_root(sub, "urlset", "sitemapindex"):
                urls.update(u for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sub) if not u.endswith(".xml"))
            else:
                failed.append(loc)
        elif not loc.endswith(".xml"):
            urls.add(loc)
    return sorted(urls), failed


def part_of(url: str, parts: int) -> int:
    return int(hashlib.sha1(url.encode("utf-8")).hexdigest(), 16) % parts


def manifest_digest(urls: list[str], parts: int) -> str:
    """Identity of one page inventory: the sorted URLs and the part count. Two
    inventories of equal size but different members never share a digest."""
    h = hashlib.sha256(f"{parts}\n".encode("utf-8"))
    for u in sorted(set(urls)):
        h.update(u.encode("utf-8") + b"\n")
    return h.hexdigest()


def build_manifest(urls: list[str], parts: int) -> dict:
    urls = sorted(set(urls))
    return {"urls": urls, "parts": parts, "digest": manifest_digest(urls, parts)}


def load_manifest(path: str) -> dict:
    """The one immutable inventory every part and the merge work from. Raises
    ValueError when it is missing, unreadable or does not match its own digest."""
    try:
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        urls, parts, digest = m["urls"], int(m["parts"]), m["digest"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError(f"manifest unreadable: {type(e).__name__}") from e
    if not urls or parts < 1 or manifest_digest(urls, parts) != digest:
        raise ValueError("manifest digest does not match its URL list")
    return {"urls": sorted(set(urls)), "parts": parts, "digest": digest}


def read_part(urls: list[str], index: int, parts: int, delay: float, get=fetch, max_links: int = 200,
              discovery_failed: list | None = None, digest: str | None = None) -> dict:
    """Read this part's URLs: status of each page, and the internal links on
    them that are not sitemap pages (checked here, capped; the cap is reported)."""
    mine = [u for u in urls if part_of(u, parts) == index]
    listed = set(urls)
    statuses: dict[str, int] = {}
    linked_from: dict[str, str] = {}
    for u in mine:
        status, html = get(u)
        statuses[u] = status
        if status == 200:
            for href in parse(html).hrefs:
                v = normalise(href, u)
                if v and is_internal(v) and v not in listed and not SKIP_PATH.search(urllib.parse.urlsplit(v).path):
                    linked_from.setdefault(v, u)
        time.sleep(delay)
    link_status: dict[str, int] = {}
    for v, src in list(linked_from.items())[:max_links]:
        link_status[v], _ = get(v)
        time.sleep(delay)
    return {"index": index, "parts": parts, "digest": digest, "listed_total": len(urls), "assigned": len(mine),
            "statuses": statuses, "link_status": link_status,
            "links_unchecked": max(0, len(linked_from) - max_links),
            "discovery_failed": list(discovery_failed or []),
            "linked_from": {v: linked_from[v] for v in link_status}}


def merge_parts(part_files: list[dict], manifest: dict | None = None) -> dict:
    """Join part results into the crawl fields `verdict` reads. Coverage is
    claimed only when all parts are present and every assigned URL was read.
    With a manifest, a part counts only if it was read from that exact
    inventory (same digest) and holds exactly the URLs assigned to it; any other
    part is `invalid_parts` and the claim stays UNKNOWN. No re-discovery here."""
    invalid_parts: list[int] = []
    if manifest is not None:
        good = []
        for p in part_files:
            expected = {u for u in manifest["urls"] if part_of(u, manifest["parts"]) == p.get("index")}
            if (p.get("digest") == manifest["digest"] and p.get("parts") == manifest["parts"]
                    and set(p.get("statuses", {})) == expected):
                good.append(p)
            else:
                invalid_parts.append(p.get("index", -1))
        part_files = good
    if not part_files:
        return {"bad_pages": [], "bad_links": [], "not_checked": [], "pages_read": 0,
                "pages_listed": len(manifest["urls"]) if manifest else 0,
                "missing_parts": ["all"], "invalid_parts": sorted(invalid_parts), "links_unchecked": 0,
                "complete": False}
    parts = manifest["parts"] if manifest else max((p["parts"] for p in part_files), default=0)
    present = sorted({p["index"] for p in part_files})
    missing_parts = [i for i in range(parts) if i not in present]
    statuses: dict[str, int] = {}
    link_status: dict[str, int] = {}
    linked_from: dict[str, str] = {}
    unchecked_links = 0
    for p in part_files:
        statuses.update(p["statuses"])
        link_status.update(p["link_status"])
        linked_from.update(p["linked_from"])
        unchecked_links += p.get("links_unchecked", 0)
    not_checked = sorted(u for u, st in statuses.items() if st == NOT_CHECKED)
    not_checked += sorted(u for u, st in link_status.items() if st == NOT_CHECKED)
    bad_pages = sorted((u, st) for u, st in statuses.items()
                       if st != NOT_CHECKED and st != 200 and not cloudflare_challenge(u, st))
    bad_links = [(u, st, linked_from[u]) for u, st in sorted(link_status.items())
                 if st != NOT_CHECKED and (st >= 400 or st == 0) and not cloudflare_challenge(u, st)]
    listed = len(manifest["urls"]) if manifest else max((p["listed_total"] for p in part_files), default=0)
    discovery_failed = sorted({u for p in part_files for u in p.get("discovery_failed", [])})
    # Complete only when every listed page was REALLY read: a refused read is in
    # `statuses` but is not a read.
    really_read = sum(1 for st in statuses.values() if st != NOT_CHECKED)
    complete = (not missing_parts and not invalid_parts and not discovery_failed and listed > 0
                and len(statuses) == listed and really_read == listed)
    return {"discovery_failed": discovery_failed, "bad_pages": bad_pages, "bad_links": bad_links, "not_checked": not_checked,
            "pages_read": sum(1 for st in statuses.values() if st != NOT_CHECKED),
            "pages_listed": listed, "missing_parts": missing_parts,
            "invalid_parts": sorted(invalid_parts), "links_unchecked": unchecked_links, "complete": complete}


def browser_checks(urls: list[str], settle: float = 2.0):
    """(cta_missing[(url, width)], unsourced{url: [text]}, numbers_total). Raises CDPUnavailable."""
    import cdp  # same directory; stdlib-only CDP client
    cta_missing: list[tuple[str, int]] = []
    unsourced: dict[str, list[str]] = {}
    total = 0
    with cdp.Browser(width=DESKTOP, height=900) as b:
        for url in urls:
            for width in (DESKTOP, PHONE):
                b.resize(width, 900 if width == DESKTOP else 844)
                b.navigate(url, settle=settle)
                if not b.eval_js(CTA_JS):
                    cta_missing.append((url, width))
                if width == DESKTOP:
                    res = json.loads(b.eval_js(numbers_js()) or "{}")
                    total += res.get("total", 0)
                    if res.get("unsourced"):
                        unsourced[url] = res["unsourced"]
    return cta_missing, unsourced, total


def verdict(r: dict) -> list[str]:
    """Reasons for FAIL; empty list = PASS."""
    why = []
    if r["bad_pages"]:
        why.append(f"{len(r['bad_pages'])} public page(s) not 200")
    if r["bad_links"]:
        why.append(f"{len(r['bad_links'])} broken internal link(s)")
    if r.get("not_checked"):
        why.append(f"{len(r['not_checked'])} page/link(s) not checked: hourly blog-read cap (UNKNOWN, so not a pass)")
    if r.get("browser_pages", 0) < r.get("pages_ok", 0):
        why.append(f"citation and CTA checks covered {r['browser_pages']} of {r['pages_ok']} pages "
                   "(UNKNOWN for the rest, so not a pass)")
    if r.get("merged"):
        m = r["merged"]
        if m["missing_parts"]:
            why.append(f"parts {m['missing_parts']} did not report (UNKNOWN, so not a pass)")
        if m.get("invalid_parts"):
            why.append(f"parts {m['invalid_parts']} were not read from the shared page list (digest or page set differs; UNKNOWN)")
        if m.get("manifest_error"):
            why.append(f"the shared page list is unusable: {m['manifest_error']} (UNKNOWN)")
        if m.get("discovery_failed"):
            why.append(f"{len(m['discovery_failed'])} sitemap(s) could not be read, so the page list is incomplete (UNKNOWN)")
        if not m["complete"]:
            why.append(f"{m['pages_read']} of {m['pages_listed']} listed pages were read (UNKNOWN for the rest, so not a pass)")
        if m["links_unchecked"]:
            why.append(f"{m['links_unchecked']} link(s) outside the sitemap not checked (per-part cap)")
    elif r["truncated"]:
        why.append(f"not every page checked (cap {r['max_pages']} pages / {r['max_links']} links reached)")
    if r.get("browser_error"):
        why.append(f"browser checks could not run: {r['browser_error']}")
    else:
        n = sum(len(v) for v in r["unsourced"].values())
        if n:
            why.append(f"{n} number(s) shown without a source link on {len(r['unsourced'])} page(s)")
        if r["cta_missing"]:
            why.append(f"UTM sign-up CTA not visible on {len(r['cta_missing'])} page/width pair(s)")
    if r["data_date"] is None:
        why.append("no data date from the freshness endpoint (UNKNOWN)")
    elif r["data_age_days"] > FRESH_DAYS:
        why.append(f"data last refreshed {r['data_date']} ({r['data_age_days']} days ago, limit {FRESH_DAYS})")
    return why


def markdown(r: dict) -> str:
    status = "PASS" if not r["reasons"] else "FAIL"
    lines = [f"## Finish line: Trackers 100% ({r['name']}): **{status}**", "",
             f"Checked {r['checked_at']} | {r['pages_checked']} pages crawled, "
             f"{r['browser_pages']} rendered at {PHONE}px and {DESKTOP}px, {r['numbers_total']} numbers looked at.", ""]
    rows = [("Every public page returns 200", not r["bad_pages"] and not r["truncated"]),
            ("No broken internal links", not r["bad_links"]),
            ("Every number has a source link", not r.get("browser_error") and not r["unsourced"]),
            ("UTM sign-up CTA at phone and desktop", not r.get("browser_error") and not r["cta_missing"]),
            (f"Data refreshed within {FRESH_DAYS} days", r["data_date"] is not None and r["data_age_days"] <= FRESH_DAYS)]
    lines += ["| Check | Result |", "|---|---|"] + [f"| {n} | {'PASS' if ok else 'FAIL'} |" for n, ok in rows]
    if r["reasons"]:
        lines += ["", "**Why it failed**", ""] + [f"- {w}" for w in r["reasons"]]
    for title, items in (("Pages not 200", [f"{u} ({s})" for u, s in r["bad_pages"]]),
                         ("Broken internal links", [f"{u} ({s}) on {src}" for u, s, src in r["bad_links"]]),
                         ("Not checked (hourly blog-read cap)", list(r.get("not_checked", []))),
                         ("CTA missing", [f"{u} at {w}px" for u, w in r["cta_missing"]]),
                         ("Numbers without a source link", [f"{u}: \"{t}\"" for u, ts in r["unsourced"].items() for t in ts[:3]])):
        if items:
            lines += ["", f"<details><summary>{title} ({len(items)})</summary>", ""] + [f"- {i}" for i in items[:40]] + ["", "</details>"]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--base", required=True, help="tracker home URL, with trailing slash")
    ap.add_argument("--also", action="append", default=[],
                    help="another route family to crawl as part of this tracker (repeatable)")
    ap.add_argument("--scope", action="append", default=[],
                    help="route family crawled when linked but with no index page to start from (repeatable)")
    ap.add_argument("--fresh-url", required=True, help="JSON endpoint that says when the data last changed")
    ap.add_argument("--fresh-key", required=True, help="key holding the data date, e.g. last_updated")
    ap.add_argument("--max-pages", type=int, default=1500)
    ap.add_argument("--max-links", type=int, default=800)
    ap.add_argument("--browser-pages", type=int, default=400,
                    help="pages rendered in Chrome (hubs first); fewer than all pages is reported UNKNOWN, never PASS")
    ap.add_argument("--delay", type=float, default=0.25)
    ap.add_argument("--json")
    ap.add_argument("--summary")
    ap.add_argument("--sitemap-index", help="sitemap index URL: read the sitemap list in parts (with --part or --parts-dir)")
    ap.add_argument("--sitemap-pattern", default=r"sitemap", help="regex a child sitemap URL must match")
    ap.add_argument("--discover", help="write the one immutable page list (URLs + digest) to this file and stop; needs --sitemap-index and --parts")
    ap.add_argument("--parts", type=int, help="part count recorded in the page list (with --discover)")
    ap.add_argument("--manifest", help="page list file written by --discover: --part and --parts-dir read exactly this list, never re-discover")
    ap.add_argument("--part", help="I/N: read only part I (0-based) of N of the sitemap list and write --json, nothing else")
    ap.add_argument("--parts-dir", help="directory of part JSON files to merge instead of crawling in this run")
    a = ap.parse_args(argv)
    today = dt.datetime.now(dt.timezone.utc).date()
    if a.discover:
        found, failed = sitemap_urls(a.sitemap_index, pattern=a.sitemap_pattern)
        if not found or failed:
            print(f"sitemap discovery incomplete ({len(failed)} failed, {len(found)} found): UNKNOWN", file=sys.stderr)
            return 2
        man = build_manifest(found + [a.base] + a.also, a.parts or 1)
        with open(a.discover, "w", encoding="utf-8") as f:
            json.dump(man, f)
        print(f"page list: {len(man['urls'])} URLs, {man['parts']} parts, digest {man['digest'][:12]}")
        return 0
    if a.part:
        i, n = (int(x) for x in a.part.split("/"))
        try:
            man = load_manifest(a.manifest)
        except (ValueError, TypeError) as e:
            print(f"page list unusable: {e}: UNKNOWN", file=sys.stderr)
            return 2
        if n != man["parts"]:
            print("part count differs from the page list: UNKNOWN", file=sys.stderr)
            return 2
        res = read_part(man["urls"], i, n, a.delay, digest=man["digest"])
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(res, f)
        print(f"part {i}/{n}: {res['assigned']} of {res['listed_total']} pages read")
        return 0
    merged = None
    if a.parts_dir:
        import glob
        files = []
        for f in sorted(glob.glob(a.parts_dir + "/*.json")):
            try:
                files.append(json.load(open(f, encoding="utf-8")))
            except (OSError, ValueError):
                files.append({"index": -1})
        try:
            man = load_manifest(a.manifest)
            merged = merge_parts(files, man)
            listed = man["urls"]
        except (ValueError, TypeError) as e:
            merged = merge_parts([])
            merged["manifest_error"] = str(e)[:120]
            listed = sorted({a.base, *a.also})
        pages = {u: "" for u in listed}
        bad_pages, bad_links, not_checked = merged["bad_pages"], merged["bad_links"], merged["not_checked"]
        truncated = not merged["complete"]
    else:
        pages, bad_pages, bad_links, truncated, not_checked = crawl([a.base] + a.also, a.max_pages, a.max_links, a.delay, scope=a.scope)
    d = data_date(fetch_json(a.fresh_url), a.fresh_key, today)
    # Hubs (short paths) first, then a spread of the long tail (company/place pages).
    skip = dict(bad_pages).keys() | set(not_checked)
    ok_pages = sorted((u for u in pages if u not in skip), key=lambda u: (u.count("/"), u))
    sample = ok_pages[: a.browser_pages]
    r = {"name": a.name, "base": a.base, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
         "pages_checked": len(pages), "bad_pages": bad_pages, "bad_links": bad_links, "truncated": truncated,
         "not_checked": not_checked, "max_pages": a.max_pages, "max_links": a.max_links,
         "data_date": d.isoformat() if d else None, "data_age_days": (today - d).days if d else None,
         "cta_missing": [], "unsourced": {}, "numbers_total": 0, "browser_pages": len(sample),
         "pages_ok": len(ok_pages)}
    if merged:
        r["merged"] = {k: merged[k] for k in ("pages_read", "pages_listed", "missing_parts", "invalid_parts", "links_unchecked", "complete", "discovery_failed", "manifest_error") if k in merged}
    try:
        r["cta_missing"], r["unsourced"], r["numbers_total"] = browser_checks(sample)
    except Exception as e:  # noqa: BLE001 - CDPUnavailable or a crashed Chrome: UNKNOWN, reported
        r["browser_error"] = f"{type(e).__name__}: {e}"[:200]
    r["reasons"] = verdict(r)
    r["status"] = "PASS" if not r["reasons"] else "FAIL"
    md = markdown(r)
    print(md)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(r, f, indent=2)
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as f:
            f.write(md)
    return 0 if r["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
