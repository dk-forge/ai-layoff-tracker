#!/usr/bin/env python3
"""Read-only audit of the 2026 headline numbers and the AI-attribution tiers (owner question, 12 Dec).

Asks the PUBLIC read API only (GET /aggregate and /query, browser UA, no keys, no writes)
and prints, per filter set: entries, jobs, jobs to date, the three AI tiers, the review
status split, the largest rows, rows at exactly 60,000, and how a list of widely reported
AI-linked layoffs is tagged. https on asktherecruiter.com only.
"""
import json
import os
import sys
import urllib.parse

import requests

import blog_read_cache as reads

BASE = (os.environ.get('WP_SITE_URL') or 'https://asktherecruiter.com/blog').rstrip('/') + '/wp-json/layoffs/v1'
if not BASE.startswith('https://asktherecruiter.com/'):
    sys.exit('refusing %r' % BASE)
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}
WIN = {'from': '2026-01-01', 'to': '2026-12-31'}


def _get(path, **params):
    url = BASE + path + '?' + urllib.parse.urlencode(params)
    r = reads.get(url, getter=requests.get, headers=UA, timeout=60)
    r.raise_for_status()
    return json.loads(r.text)


def get(path, **params):
    try:
        return _get(path, **params)
    except Exception as exc:
        print('CALL FAILED %s %s: %s' % (path, params, type(exc).__name__))
        return {}


def agg(label, **p):
    d = get('/aggregate', **{**WIN, **p})
    t = d.get('totals', {})
    ex = d.get('excluded', {})
    keys = ['entries', 'jobs', 'to_date_jobs', 'as_of', 'ai_entries', 'ai_jobs', 'ai_primary_entries',
            'ai_primary_jobs', 'ai_broad_entries', 'ai_broad_jobs', 'ai_verified_entries', 'ai_verified_jobs',
            'ai_announced_entries', 'ai_announced_jobs', 'announced_entries', 'announced_jobs',
            'to_date_ai_verified_jobs', 'to_date_announced_jobs', 'companies', 'countries']
    print('AGG %-34s %s | excluded=%s/%s' % (label, ' '.join('%s=%s' % (k, t.get(k)) for k in keys),
                                              ex.get('entries'), ex.get('jobs')))
    return d


def rows(label, n=10, broad_only=False, **p):
    d = get('/query', **{**WIN, 'per_page': 200 if broad_only else n, 'sort': 'job_count', 'dir': 'desc', **p})
    print('ROWS %s total=%s' % (label, d.get('total')))
    data = d.get('data', [])
    if broad_only:
        data = [r for r in data if not r.get('ai_explicit')]
    for r in data[:n]:
        print('  id=%s %-28s jobs=%s date=%s ctry=%s rs=%s ann=%s ai=%s cause=%s src=%s' % (
            r.get('id'), str(r.get('company_name'))[:28], r.get('job_count'), r.get('layoff_date'),
            r.get('country'), r.get('review_status'), r.get('announced'), r.get('ai_explicit'),
            r.get('ai_causation'), r.get('source_type')))
    return d


def breakdown(label, **p):
    """AI-tier jobs by industry, country and month, from every matching row (max 200 per page)."""
    data, page = [], 1
    while page <= 5:
        d = get('/query', **{**WIN, 'per_page': 200, 'page': page, **p})
        data += d.get('data', [])
        if len(data) >= int(d.get('total') or 0):
            break
        page += 1
    total = int(d.get('total') or 0) if data else 0
    print('BREAKDOWN %s rows=%d of total=%d jobs=%d announced_only_rows=%d announced_only_jobs=%d%s' % (
        label, len(data), total, sum(int(r.get('job_count') or 0) for r in data),
        sum(1 for r in data if r.get('announced')), sum(int(r.get('job_count') or 0) for r in data if r.get('announced')),
        ' TRUNCATED' if len(data) < total else ''))
    for field, key in (('industry', lambda r: r.get('industry') or '(none)'),
                       ('country', lambda r: r.get('country') or '(none)'),
                       ('month', lambda r: str(r.get('layoff_date') or '')[:7])):
        tot = {}
        for r in data:
            k = key(r)
            e, j, a = tot.get(k, (0, 0, 0))
            jobs = int(r.get('job_count') or 0)
            tot[k] = (e + 1, j + jobs, a + (jobs if r.get('announced') else 0))
        for k, (e, j, a) in sorted(tot.items(), key=lambda kv: (-kv[1][1] if field != 'month' else 0, kv[0])):
            print('  BY %-8s %-34s entries=%d jobs=%d of_which_announced_not_yet_in_effect=%d' % (field, k, e, j, a))


def mismatches():
    """ai_explicit=1 rows whose causation is not primary/contributing: they break the stated rule."""
    d = get('/query', **{**WIN, 'per_page': 200, 'ai': '1', 'sort': 'job_count', 'dir': 'desc'})
    if not d.get('data'):
        print('MISMATCH UNKNOWN: the call failed or returned no rows')
        return
    bad = [r for r in d.get('data', []) if r.get('ai_causation') not in ('primary_cause', 'contributing_cause')]
    seen, total = len(d.get('data', [])), int(d.get('total') or 0)
    print('MISMATCH ai_explicit=1 but causation not primary/contributing: rows=%d jobs=%d (of %d ai rows, read %d)%s' % (
        len(bad), sum(int(r.get('job_count') or 0) for r in bad), total, seen,
        ' TRUNCATED: a floor, not a count' if seen < total else ''))
    for r in bad:
        print('  id=%s %-28s jobs=%s date=%s cause=%s rs=%s url=%s' % (
            r.get('id'), str(r.get('company_name'))[:28], r.get('job_count'), r.get('layoff_date'),
            r.get('ai_causation'), r.get('review_status'), str(r.get('source_url'))[:90]))


def page_basis():
    """The numbers the tracker page itself draws: years=2026, filing date (date_basis=notice)."""
    for label, extra in (('PAGE notice basis, all stages', {}),
                         ('PAGE notice basis, stage=verified (in effect)', {'stage': 'verified'}),
                         ('PAGE effective-date basis, stage=verified', {'stage': 'verified', 'date_basis': 'layoff_date'})):
        p = {'years': '2026', 'date_basis': 'notice', **extra}
        d = get('/aggregate', **p)
        t = d.get('totals', {})
        print('PAGEAGG %-46s jobs=%s entries=%s ai_entries=%s ai_jobs=%s ai_primary_jobs=%s ai_broad_entries=%s ai_broad_jobs=%s ai_verified_entries=%s ai_verified_jobs=%s ai_announced_jobs=%s' % (
            label, t.get('jobs'), t.get('entries'), t.get('ai_entries'), t.get('ai_jobs'), t.get('ai_primary_jobs'),
            t.get('ai_broad_entries'), t.get('ai_broad_jobs'), t.get('ai_verified_entries'), t.get('ai_verified_jobs'), t.get('ai_announced_jobs')))


def main():
    page_basis()
    mismatches()
    breakdown('ai strict (ai=1)', ai='1')
    breakdown('ai strict AND verified', ai='1', review_status='verified')
    breakdown('ai broad (ai_broad=1)', ai_broad='1')
    agg('ALL 2026')
    agg('US (job location)', country='United States')
    agg('US (employer HQ)', country='United States', country_basis='employer')
    for rs in ('verified', 'provisional', 'legacy_unreviewed'):
        agg('review_status=' + rs, review_status=rs)
    agg('AI explicit only (ai=1)', ai='1')
    agg('AI broad (ai_broad=1)', ai_broad='1')
    agg('exclude supersets', exclude_supersets='1')
    rows('largest 2026 rows', 30)
    rows('rows with jobs >= 50000', 30, min_jobs=50000)
    rows('AI broad, not explicit: biggest', 25, broad_only=True, ai_broad='1')
    rows('AI explicit: biggest', 15, ai='1')
    print('COMPANY PROBE since 2025-01-01: a hand-picked list of 18 names, NOT a tagging rate')
    for name in ('Amazon', 'Salesforce', 'Klarna', 'IBM', 'Microsoft', 'Block', 'Workday', 'Accenture',
                 'UPS', 'Intel', 'Meta', 'Oracle', 'HP', 'Duolingo', 'Chegg', 'Paycom', 'Autodesk', 'Pinterest'):
        d = get('/query', **{'from': '2025-01-01', 'to': '2026-12-31', 'company': name, 'per_page': 4,
                             'sort': 'job_count', 'dir': 'desc'})
        for r in d.get('data', [])[:3]:
            print('  %-10s id=%s %-24s jobs=%s date=%s ai=%s cause=%s rs=%s' % (
                name, r.get('id'), str(r.get('company_name'))[:24], r.get('job_count'), r.get('layoff_date'),
                r.get('ai_explicit'), r.get('ai_causation'), r.get('review_status')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
