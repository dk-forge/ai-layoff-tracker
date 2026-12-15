#!/usr/bin/env python3
"""Read-only sweep of stored rows for furlough, idling and hiring-freeze counts (todo#3941).

The data-integrity invariant only reads the 200 largest rows of 90 days. This pages
through the public /query API (GET, browser UA, no keys, no writes), largest first,
and lists every row whose own evidence excerpt reads as idling for its stored count
(railway/idle_guard.py). It proposes nothing and corrects nothing: each candidate is
verified against its source, then fixed through correction_specs.
https on asktherecruiter.com only.
"""
import json
import os
import sys
import urllib.parse

import requests

import blog_read_cache as reads
from idle_guard import idle_rows

BASE = (os.environ.get('WP_SITE_URL') or 'https://asktherecruiter.com/blog').rstrip('/') + '/wp-json/layoffs/v1'
if not BASE.startswith('https://asktherecruiter.com/'):
    sys.exit('refusing %r' % BASE)
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}
FROM = os.environ.get('SWEEP_FROM', '2025-01-01')
TO = os.environ.get('SWEEP_TO', '2026-12-31')
PER_PAGE = 200
MAX_PAGES = int(os.environ.get('SWEEP_PAGES', '60'))


def fetch_page(page):
    params = {'from': FROM, 'to': TO, 'sort': 'job_count', 'dir': 'desc',
              'per_page': PER_PAGE, 'page': page, 'exclude_supersets': 1}
    url = BASE + '/query?' + urllib.parse.urlencode(params)
    r = reads.get(url, getter=requests.get, headers=UA, timeout=60)
    r.raise_for_status()
    return json.loads(r.text) or {}


def sweep(fetch=fetch_page, max_pages=MAX_PAGES):
    """Return (rows_read, total, candidates). Stops at the last page."""
    read, total, found = 0, None, []
    for page in range(1, max_pages + 1):
        payload = fetch(page)
        data = payload.get('data')
        if not isinstance(data, list) or not data:
            break
        total = payload.get('total', total)
        read += len(data)
        found.extend(idle_rows(data))
        if len(data) < PER_PAGE:
            break
    return read, total, found


def main():
    try:
        read, total, found = sweep()
    except Exception as exc:
        print('UNKNOWN: could not read /query (%s: %s)' % (type(exc).__name__, exc))
        return 3
    if not read:
        print('UNKNOWN: /query returned no rows; this sweep did not run')
        return 3
    print('SWEEP read %s of %s rows, %s to %s, largest first' % (read, total, FROM, TO))
    for r in found:
        print('CANDIDATE id=%s %s jobs=%s date=%s src=%s' % (
            r.get('id'), str(r.get('company_name'))[:40], r.get('job_count'),
            r.get('layoff_date'), r.get('source_url')))
        print('    excerpt: %s' % ' '.join(str(r.get('excerpt') or '').split())[:300])
    print('RESULT %s candidate(s) of %s rows read' % (len(found), read))
    return 0


if __name__ == '__main__':
    sys.exit(main())
