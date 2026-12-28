#!/usr/bin/env python3
"""Read-only: list a company's WARN notices that may already sit inside a news or filing total.

WARN rows are exempt from fuzzy dedup on purpose, so a total announced in the
news (Spirit "4,000 in Florida, records show") and the state notices behind it
both count. A reviewer proves a pair and declares it (apply_correction superset);
this script only FINDS candidates, never edits, holds or removes a row.

    python3 railway/warn_total_pairs.py [--year 2026] [--min-total 500]

A candidate: a non-WARN row of at least --min-total jobs, not announced-tier, and
WARN rows of the same company (first word of the name) that are each no larger than
the total and either carry a notice date within 14 days of the announcement or
take effect from 15 days before to 120 days after it. Candidates are an upper
bound for review (a big employer files unrelated notices), never a verdict.
"""
import argparse
import collections
import datetime as dt
import json
import re

API = "https://asktherecruiter.com/blog/wp-json/layoffs/v1/query"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
_DROP = {"inc", "llc", "corp", "corporation", "co", "company", "ltd", "plc", "the", "group",
         "holdings", "usa", "us", "of"}
NOTICE_WINDOW_DAYS = 14
EFFECTIVE_BEFORE_DAYS = 15
EFFECTIVE_AFTER_DAYS = 120


def company_word(name):
    text = re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\(.*?\)", "", str(name or "").lower()))
    words = [w for w in text.split() if w not in _DROP]
    return words[0] if words else ""


def _day(value):
    try:
        return dt.date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def find_pairs(rows, min_total=500, year=None):
    """Return candidate pairs, largest possible overlap first.

    `year` keeps only totals dated in that year; the WARN rows may come from the
    wider window around it, so a notice filed in December and effective in January
    still matches a December total."""
    warn = collections.defaultdict(list)
    totals = []
    for row in rows:
        if row.get("announced"):
            continue
        if row.get("source_type") == "warn":
            warn[company_word(row.get("company_name"))].append(row)
        elif int(row.get("job_count") or 0) >= min_total:
            if year is None or str(row.get("layoff_date") or "")[:4] == str(year):
                totals.append(row)
    pairs = []
    for total in totals:
        effective, announced = _day(total.get("layoff_date")), _day(total.get("announcement_date"))
        anchor = announced or effective
        if not anchor or not effective:
            continue
        near = []
        for w in warn.get(company_word(total.get("company_name")), []):
            if int(w.get("job_count") or 0) > int(total["job_count"]):
                continue
            notice, takes_effect = _day(w.get("announcement_date")), _day(w.get("layoff_date"))
            by_notice = notice and abs((notice - anchor).days) <= NOTICE_WINDOW_DAYS
            by_effect = takes_effect and (-EFFECTIVE_BEFORE_DAYS <= (takes_effect - min(effective, anchor)).days
                                          <= EFFECTIVE_AFTER_DAYS)
            if by_notice or by_effect:
                near.append(w)
        warn_jobs = sum(int(w["job_count"]) for w in near)
        if near and warn_jobs >= 0.1 * int(total["job_count"]):
            pairs.append({"total_id": total["id"], "company": total.get("company_name"),
                          "total_jobs": int(total["job_count"]), "warn_ids": sorted(w["id"] for w in near),
                          "warn_jobs": warn_jobs, "max_overlap": min(warn_jobs, int(total["job_count"]))})
    return sorted(pairs, key=lambda p: -p["max_overlap"])


def fetch_window(start, end, per_page=100):
    """Read rows through the shared blog read budget, never a direct GET."""
    import requests
    import blog_read_cache as blog_reads
    rows, page = [], 1
    while True:
        resp = blog_reads.get(API, params={"from": start, "to": end, "per_page": per_page, "page": page},
                              headers={"User-Agent": UA}, timeout=60, getter=requests.get)
        resp.raise_for_status()
        batch = resp.json().get("data") or []
        if not batch:
            return rows
        rows += batch
        page += 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--year", type=int, default=dt.date.today().year)
    ap.add_argument("--min-total", type=int, default=500)
    args = ap.parse_args()
    # WARN notices can take effect up to 120 days away from a total, so read the year
    # plus that margin on both sides, and judge only totals dated in the year.
    start = dt.date(args.year, 1, 1) - dt.timedelta(days=EFFECTIVE_BEFORE_DAYS + NOTICE_WINDOW_DAYS)
    end = dt.date(args.year, 12, 31) + dt.timedelta(days=EFFECTIVE_AFTER_DAYS)
    pairs = find_pairs(fetch_window(start.isoformat(), end.isoformat()), args.min_total, args.year)
    print(f"{len(pairs)} candidate pairs, upper bound {sum(p['max_overlap'] for p in pairs):,} jobs "
          f"(for review, not a finding)")
    for p in pairs:
        print(f"  total {p['total_id']} {p['company']} {p['total_jobs']:,} jobs <- "
              f"{len(p['warn_ids'])} WARN rows {p['warn_jobs']:,} jobs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
