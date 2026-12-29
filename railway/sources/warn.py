"""
Pulls US state WARN Act notices (legally-required mass-layoff filings) via the
open-source `warn-scraper` package from Big Local News, and maps them to the
tracker's schema.

WARN notices are authoritative government filings: company, employee count,
effective date, and location are all stated on the form. They never mention AI
(they're standardized legal forms), so these entries are posted directly without
the LLM extractor, with ai_explicit=False and a dedicated 'warn' source tier.
"""
import csv
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

GUARDED_STATES = frozenset({"GA", "AZ"})
GUARDED_ACCESS_EXIT = 2
#: Arizona rate-limits a daily scraper (HTTP 429 every run 2026-12-24 to 28),
#: so it is read once a week. WARN_WEEKLY_ALWAYS=1 forces it, for a manual run.
WEEKLY_STATES = frozenset({"AZ"})


def weekly_states_skipped_today():
    """States this run deliberately does not scrape, so monitoring does not
    judge them as failed scrapes."""
    return frozenset() if _weekly_state_due() else WEEKLY_STATES


def _weekly_state_due():
    import datetime
    return (os.environ.get("WARN_WEEKLY_ALWAYS") == "1"
            or datetime.datetime.now(datetime.timezone.utc).weekday() == 0)

# Official WARN program page per state — the fallback link when a notice has
# no per-row detail URL of its own.
STATE_WARN_URL = {
    "AK": "https://jobs.alaska.gov/RR/WARN_notices.htm",
    "AL": "https://workforce.alabama.gov/warn-list/",
    "AZ": "https://www.azjobconnection.gov/search/warn_lookups",
    "CA": "https://edd.ca.gov/siteassets/files/jobs_and_training/warn/warn_report1.xlsx",
    "CO": "https://cdle.colorado.gov/employers/layoff-separations/layoff-warn-list",
    "CT": "https://portal.ct.gov/dol/knowledge-base/articles/employment-and-training/rapid-response/warn",
    "DC": "https://does.dc.gov/page/industry-closings-and-layoffs-warn-notifications",
    "DE": "https://joblink.delaware.gov/search/warn_lookups",
    # FloridaCommerce moved the WARN page 2026-07 (old REACT path now 404s)
    "FL": "https://reactwarn.floridajobs.org/WarnList/Records?year=2026",
    "GA": "https://www.tcsg.edu/warn-public-view/",
    "HI": "https://labor.hawaii.gov/wdc/real-time-warn-updates/",
    "IA": "https://workforce.iowa.gov/worker-adjustment-and-retraining-notification-act",
    "ID": "https://www.labor.idaho.gov/businesss/layoff-assistance/",
    "IL": "https://dceo.illinois.gov/workforcedevelopment/warn.html",
    "IN": "https://www.in.gov/dwd/warn-notices/",
    "KS": "https://www.kansasworks.com/search/warn_lookups",
    "KY": "https://kcc.ky.gov/employer/Pages/Business-Downsizing-Assistance---WARN.aspx",
    "LA": "https://www.laworks.net/Downloads/Downloads_WFD.asp",
    "MA": "https://www.mass.gov/info-details/worker-adjustment-and-retraining-notification-act-warn-layoff-and-closure-updates",
    "MD": "https://www.dllr.state.md.us/employment/warn.shtml",
    "ME": "https://joblink.maine.gov/search/warn_lookups",
    "MI": "https://www.michigan.gov/leo/bureaus-agencies/wd/data-public-notices/warn-notices",
    "MO": "https://jobs.mo.gov/warn",
    "MS": "https://mdes.ms.gov/information-center/warn-information/",
    "MT": "https://wsd.dli.mt.gov/wioa/related-links/warn-notice-page",
    "NE": "https://dol.nebraska.gov/ReemploymentServices/LayoffServices/LayoffsAndDownsizingWARN",
    "MN": "https://mn.gov/deed/programs-services/dislocated-worker/employers/warn/",
    # The bare /data-tools-reports/ landing page resolved but is not the WARN
    # list; readers following the row's 'State WARN list' link landed on a
    # generic index. This is the page fetch_nc actually scrapes (_NC_WARN_BASE).
    "NC": "https://www.commerce.nc.gov/data-tools-reports/labor-market-data-tools/workforce-warn-reports",
    "ND": "https://www.jobsnd.com/",
    "NV": "https://detr.nv.gov/Page/WARN",
    "NJ": "https://www.nj.gov/labor/employer-services/warn/",
    # dws.state.nm.us stopped resolving (NM moved to dws.nm.gov); verified 2026-10-13.
    "NM": "https://www.dws.nm.gov/Rapid-Response",
    "NY": "https://dol.ny.gov/warn-dashboard",
    # JFS retired the /job-services-and-unemployment/... tree; that path is a
    # hard 404 (verified 2026-08-13), so every OH row without a per-notice
    # detail URL was publishing a dead 'State WARN list' citation. The scrapers
    # already moved (warn_custom._OH_WARN_BASE) — this copy had not.
    "OH": "https://jfs.ohio.gov/job-workforce-services/job-programs-and-services/submit-a-warn-notice/current-public-notices-of-layoffs-and-closures",
    "OK": "https://www.employoklahoma.gov/Participants/s/warnnotices",
    "OR": "https://ccwd.hecc.oregon.gov/Layoff/WARN",
    "PA": "https://www.pa.gov/agencies/dli/programs-services/workforce-development-home/warn-requirements/warn-notices",
    "RI": "https://dlt.ri.gov/employers/worker-adjustment-and-retraining-notification-warn",
    "SC": "https://scworks.org/employer/employer-programs/risk-closing/layoff-notification-reports",
    "SD": "https://dlr.sd.gov/workforce_services/businesses/warn_notices.aspx",
    "TN": "https://www.tn.gov/workforce/general-resources/major-publications0/major-publications-redirect/reports.html",
    "TX": "https://www.twc.texas.gov/data-reports/warn-notice",
    "UT": "https://jobs.utah.gov/employer/business/warnnotices.html",
    "VA": "https://www.virginiaworks.gov/warn-notices",
    "VT": "https://www.vermontjoblink.com/search/warn_lookups",
    "WA": "https://esd.wa.gov/employer-requirements/layoffs-and-employee-notifications/worker-adjustment-and-retraining-notification-warn-layoff-and-closure-database",
    "WI": "https://dwd.wisconsin.gov/dislocatedworker/warn/",
    "WV": "https://workforcewv.org/job-seeker/layoffs-downsizing/warn-listing/",
}


def _row_lower(row):
    """{lowercased/trimmed header: trimmed value}, dropping the None key csv adds
    for trailing commas."""
    out = {}
    for k, v in row.items():
        if k is None:
            continue
        out[k.lower().strip()] = (v or "").strip()
    return out


def _match(rl, *groups):
    """Return the first non-empty value whose header contains one of the keywords,
    trying each keyword group in priority order (so 'effective date' beats
    'notice date', etc.)."""
    for keywords in groups:
        for k, v in rl.items():
            if v and any(kw in k for kw in keywords):
                return v
    return ""


def _date_from(rl, *groups):
    """Like _match, but only accepts values that PARSE as dates — Illinois has
    a boolean 'WARN Notice' column whose 'True' would otherwise win the
    'notice' tier and block the real date columns behind it."""
    for keywords in groups:
        for k, v in rl.items():
            if not v or not any(kw in k for kw in keywords):
                continue
            iso = _to_iso_date(v)
            if iso:
                return iso
    return ""


# Count column detection in priority tiers: layoff-specific columns first
# (IL publishes BOTH "Approximate Total # of Full-Time Employees" — site
# headcount — and "Expected Layoff"; the latter is the real number), generic
# jobs/workers second, bare "employee" columns last. Never an address/site/
# reason/id column (those hold digits that look like counts).
_COUNT_TIERS = [
    ["affected", "laid off", "expected layoff", "revised layoff", "total_layoff", "layoff_number", "workforce"],
    ["worker", "headcount", "jobs", "job ", "emp #"],
    ["employee"],
]
# "company"/"employer" excluded: CT DOL publishes an "affected_company"
# column, which tier-1 "affected" matched — so counts were parsed out of the
# company NAME (names without digits -> 0 -> row dropped; CT collection was
# effectively dead, e.g. the 313-worker CVS/Aetna notice).
_COUNT_EXCL = ["address", "site", "county", "zip", "postal", "code", "reason", "index",
               "name", "date", "phone", "area", "region", "wda", "lwib", "url", "page",
               "company", "employer"]


def _count_col(rl):
    # Prefer a positive "Revised" figure first: Illinois keeps ONE cumulative
    # row per site event and revises it in place, so the original "Expected
    # Layoff" understates every later notification (Capital One/Discover
    # Riverwoods: expected 215 vs revised 2,027 across six notice dates).
    for k, v in rl.items():
        if not v or any(x in k for x in _COUNT_EXCL):
            continue
        if "revised" in k:
            digits = re.search(r"\d[\d,]*", str(v))
            if digits and int(digits.group(0).replace(",", "")) > 0:
                return v
    for tier in _COUNT_TIERS:
        for k, v in rl.items():
            if not v or any(x in k for x in _COUNT_EXCL):
                continue
            if any(kw in k for kw in tier) or k.strip() == "jobs":
                return v
    return ""


_MON3 = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def _calendar_date(year, month, day):
    # Invalid columns must fall through to the next date in _date_from.
    try:
        return date(int(year), int(month), int(day)).isoformat()
    except ValueError:
        return ""


def _to_iso_date(s):
    s = (s or "").strip()
    if not s:
        return ""
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)", s)  # 2026-09-04 [00:00:00]
    if m:
        return _calendar_date(*m.groups())
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?!\d)", s)  # 8/7/2026 (US M/D/Y)
    if m:
        y = m.group(3)
        if len(y) == 2:
            y = "20" + y
        return _calendar_date(y, m.group(1), m.group(2))
    # "Jan 22, 2026" — searched anywhere, not anchored, because states embed
    # dates in prose ("Beginning: January 23, 2023; Ending: March 24, 2023" —
    # the first date is the start, which matches our lower-bound convention).
    m = re.search(r"([A-Za-z]{3,})\.?\s+(\d{1,2}),?\s+(\d{4})(?!\d)", s)
    if m:
        mon = _MON3.get(m.group(1)[:3].lower())
        if mon:
            return _calendar_date(m.group(3), mon, m.group(2))
    return ""


def _count(s):
    """Parse the FIRST number in the field. Stripping all non-digits is wrong:
    RI publishes values like '9,891 Remote Workers (2 from RI)', which would
    concatenate into 98912. First-number also makes ranges ('50-100') resolve
    to the lower bound, matching the tracker's stated methodology.

    A date-shaped value means the column matcher grabbed the wrong field — a
    first-number parse of '2026-07-01' would fabricate a plausible-looking
    2,026-worker count, so reject those outright."""
    s = (s or "").strip()
    if re.match(r"^\d{4}-\d{1,2}-\d{1,2}", s) or re.match(r"^\d{1,2}/\d{1,2}/\d{2,4}", s):
        return 0
    # A leading list marker like "1) ", "2. " or "3: " is an enumerator, not a
    # count. Left in place, "1) 300 employees" parses to a bogus 1-worker
    # notice. Strip ONLY a 1-2 digit number followed by ) . or : and a space,
    # so real counts keep their first number: "45 Dallas / 60 Austin" (bare
    # space, untouched -> 45) and "9,891 Remote (2 from RI)" (comma, untouched
    # -> 9,891) are unaffected; ranges like "50-100" still resolve to 50.
    s = re.sub(r"^#?\d{1,2}[).:]\s+", "", s)
    m = re.search(r"\d{1,3}(?:,\d{3})+|\d+", s)
    return int(m.group(0).replace(",", "")) if m else 0


# States warn-scraper supports (used for the "all" sweep). Keep in sync with
# site-packages/warn/scrapers/ — an audit found HI, IL, PA missing from an
# earlier version of this list (IL and PA are top-5 layoff states!).
ALL_STATES = [
    # AL moved to warn_new_states.fetch_al (2026-08-02): the open scraper's AL
    # module still parses the retired madeinalabama.com HTML table, so it dies
    # on `table[0]` (IndexError) now that Alabama serves the list from
    # workforce.alabama.gov. check=False swallowed the traceback and Alabama
    # silently fell out of the sweep (851 -> 0). The state's CSV export is not
    # blocked; the custom fetcher reads that.
    # CA and MO removed 2026-12-29 (todo#4361): neither state lets our collector
    # read its list. California's edd.ca.gov answers 403 and robots.txt refuses
    # our agent; Missouri's jobs.mo.gov serves a script-only bot-wall page with no
    # table. Both are marked UNAVAILABLE (not collected) in source_state.json, and
    # we do not work around either block. Rows already stored stay.
    "AK", "AZ", "CO", "CT", "DC", "DE", "FL", "GA", "IA", "ID",
    "IL", "IN", "LA", "MD", "ME", "MI", "MT", "ND", "NE",
    # KS moved to warn_new_states.fetch_ks (2026-07-28): the open scraper walks
    # the ENTIRE kansasworks history and started timing out (420s, every run),
    # leaving Kansas dark since ~May. The bounded custom fetcher replaces it.
    # NM and HI removed 2026-10-13 (tests/test_dead_generic_states.py): the
    # released nm.py still targets the dead dws.state.nm.us domain (writes an
    # empty CSV) and hi.py crashes on Cloudflare email-protection links. NM is
    # served by warn_new_states.fetch_nm, HI by the hi_ocr job. MS is likewise
    # custom (fetch_ms) and deliberately NOT listed here.
    "NJ", "NY", "OH", "OK", "OR", "PA", "SC", "SD", "TN", "TX", "UT",
    "VA", "VT", "WI",
    # RI moved to warn_custom.fetch_ri (2026-11-13): warn-scraper's ri.py raised
    # UnboundLocalError on every run once the page lost its "WARN Report" link.
    # WA and KY moved to custom scrapers (warn_new_states.fetch_wa /
    # warn_custom.fetch_ky). Excluded here so they aren't double-run; the generic
    # tier only had KY's frozen historical CSV anyway.
]


def _probe_state_page(st):
    """One robots-checked GET of the state's page, so a crashed scraper names
    the HTTP status the site answered (CA and MO failed on `assert response.ok`
    with no status in the log). Never raises; the body is not read."""
    url = STATE_WARN_URL.get(st)
    if not url:
        return f"WARN {st} diagnostic: no page address on file"
    try:
        from sources.warn_access import WarnAccessError, WarnSession
        with WarnSession() as session:
            try:
                session.check_robots(url)
                reply = session.get(url, stream=True)
                reply.close()
                return (f"WARN {st} diagnostic: GET {url} answered HTTP {reply.status_code}; "
                        f"the page loads, so the scraper broke on its content")
            except WarnAccessError as exc:
                return f"WARN {st} diagnostic: GET {url} failed: {exc}"
    except Exception as exc:  # a diagnostic must never fail the sweep
        return f"WARN {st} diagnostic: could not probe ({type(exc).__name__})"


def _run_scraper(states, workdir):
    """Scrape each state as its own subprocess with a per-state timeout, so a
    single slow or broken state site can't kill the whole sweep."""
    for st in states:
        if st in WEEKLY_STATES and not _weekly_state_due():
            print(f"WARN {st} is checked once a week (Mondays, UTC); skipped today.")
            continue
        cmd = ["warn-scraper"]
        if st in GUARDED_STATES:
            guarded = Path(__file__).resolve().parents[1] / "warn_guarded_scraper.py"
            cmd = [sys.executable, str(guarded)]
        cmd += ["--data-dir", workdir, "--cache-dir", os.path.join(workdir, "cache"),
                "-l", "error", st]
        try:
            proc = subprocess.run(cmd, check=False, timeout=420)
            # check=False is deliberate — one dead state must not kill the sweep.
            # But saying NOTHING about a non-zero exit is how Alabama disappeared
            # on 2026-08-02: the module raised IndexError, wrote no al.csv, and
            # the state simply stopped appearing in the per-state counts with no
            # error anywhere in the log. The drift tripwire still caught it, but
            # only after a day, and the cause took a log dig to find. Name the
            # failure at the moment it happens.
            if st in GUARDED_STATES and proc.returncode == GUARDED_ACCESS_EXIT:
                print(f"::warning:: WARN {st} access failed; see the access reason above.")
            elif proc.returncode != 0:
                print(f"::warning:: warn-scraper {st} exited {proc.returncode} — "
                      f"no data for {st} this run (its module raised; the "
                      f"traceback is above). If this repeats, the state's site "
                      f"changed: fix or move {st} to a custom fetcher.")
                print(_probe_state_page(st))
        except Exception as e:
            print(f"warn-scraper {st} error/timeout: {e}")


def pull_warn(states, min_employees=0, start_date=""):
    """Return normalized WARN entries for the given state codes.

    states         list of 2-letter codes (e.g. ["CA", "NY"]), or ["all"] to
                   scrape every state warn-scraper supports
    min_employees  drop notices below this headcount (volume control)
    start_date     'YYYY-MM-DD'; drop notices with an earlier effective date
    """
    scrape_all = len(states) == 1 and states[0].lower() == "all"
    to_scrape = ALL_STATES if scrape_all else [s.upper() for s in states]
    workdir = tempfile.mkdtemp(prefix="warn_")
    _run_scraper(to_scrape, workdir)

    # Read whatever CSVs actually got written (one per state, code from filename).
    import glob
    files = sorted(glob.glob(os.path.join(workdir, "*.csv")))
    state_files = [(os.path.splitext(os.path.basename(f))[0].upper(), f) for f in files]

    # States whose CSVs ship with NO header row (Maryland writes data from
    # line 1); supply the column names so DictReader doesn't eat row 1.
    headerless = {
        "MD": ["notice_date", "naics", "company", "address", "county",
               "affected", "effective_date", "layoff_type"],
    }

    results = []
    for st, path in state_files:
        if not os.path.exists(path):
            print(f"WARN: no output file for {st}")
            continue

        kept = 0
        with open(path, newline="", encoding="utf-8", errors="replace") as fh:
            for row in csv.DictReader(fh, fieldnames=headerless.get(st)):
                rl = _row_lower(row)
                company = _match(rl, ["company", "employer", "business", "job_site",
                                      "job site", "organization", "establishment", "firm",
                                      "location name"],  # Illinois names it "Location Name"
                                 ["title"])  # Missouri's company column header is literally "Title"
                jobs = _count(_count_col(rl))
                date = _date_from(rl,
                    ["effective", "layoff start", "layoff_date", "layoff date",
                     "layoff begin", "closure start", "starts", "layoff/closure",
                     "impact date", "date_action", "date of action",
                     "action date"],                  # preferred: effective/impact
                                                      # ("action" cols are AL/MS effective dates)
                    ["notice"],                       # then notice date
                    ["received"],                     # then received date
                    ["date"])                         # any remaining date column
                # The FILING date (when the notice was filed/received), captured
                # SEPARATELY from the effective date instead of discarded. It
                # lets the tracker bucket by when a layoff was ANNOUNCED (the
                # date most WARN aggregators count) as well as by when it takes
                # EFFECT (our conservative default). Empty when the state
                # publishes only a single date column.
                notice_date = _date_from(rl, ["notice"], ["received"])
                city = _match(rl, ["city"], ["location"])
                kind = _match(rl, ["closure", "warn_type", "type of layoff", "layoff or closure"])
                # Some states publish a per-notice detail link (e.g. VT's
                # detail_page_url) — prefer it over the program landing page.
                detail = _match(rl, ["detail_page_url", "detail page", "notice_url", "url", "link"])
                if not detail.lower().startswith("http"):
                    detail = ""

                # jobs cap rejects parse errors (no real single WARN notice is
                # anywhere near 100K workers).
                if not company or jobs <= 0 or jobs > 100000 or not date:
                    continue
                # Guard against source data-entry typos (e.g. "3030-03-30").
                # WARN effective dates are at most ~a year out from filing.
                if date < "2002-01-01" or date > "2028-12-31":
                    continue
                if min_employees and jobs < min_employees:
                    continue
                if start_date and date < start_date:
                    continue

                # `city` sometimes already contains a state ("Minneapolis, MN"),
                # so never glue the filing state onto it.
                loc = f" in {city}" if city else ""
                excerpt = (f"{kind or 'Layoff'} at {company}{loc}. "
                           f"{jobs:,} employees affected, effective {date}. "
                           f"Filed under the {st} WARN Act.")
                # City is deliberately NOT in the dedup hash: collectors emit
                # inconsistent city text for the same notice (blank vs "Seattle
                # and Remote" vs a county), which spawned cross-collector orphan
                # duplicates. company+date+jobs+state identifies the notice; two
                # identical-count filings that differ only by city are far more
                # likely one notice double-scraped than two real coincident cuts.
                hash_input = f"warn{company.lower().strip()}{date}{jobs}{st}"

                results.append({
                    "source_type": "warn",
                    "source_name": f"{st} WARN notice",
                    "verification_level": "warn",
                    "company_name": company.strip(),
                    "ticker": None,
                    "job_count": jobs,
                    "layoff_date": date,
                    # Filing date, only when it's a distinct, earlier-or-equal
                    # date than the effective date (a notice is filed on/before
                    # the layoff takes effect); otherwise left blank so a
                    # mislabeled column can never post a bogus announcement date.
                    "announcement_date": (notice_date if notice_date and (not date or notice_date <= date) else None),
                    "industry": None,
                    "country": "United States",
                    "state": st,
                    "roles": None,
                    "excerpt": excerpt,
                    # Tag permanent shutdowns so "Closures only" is filterable
                    # (dedup_hash excludes reason_tags, so dedup is unaffected).
                    "reason_tags": (["closure"] if kind and "clos" in kind.lower() else []),
                    "ai_explicit": False,
                    "ai_language": None,
                    "source_url": detail or STATE_WARN_URL.get(st, ""),
                    "dedup_hash": hashlib.md5(hash_input.encode("utf-8")).hexdigest(),
                    "is_layoff_event": True,
                })
                kept += 1
        print(f"WARN {st}: {kept} notices kept")

    return results
