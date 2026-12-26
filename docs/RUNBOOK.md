# Runbook — operations & troubleshooting

## Deploy
Push to `main` → `.github/workflows/deploy-plugin.yml` FTPS-uploads
`wordpress-plugin/ai-layoff-tracker/` to the ChemiCloud install at `/blog`.
**Always bump `Version:` AND `ALT_VERSION`** in `ai-layoff-tracker.php` — that
cache-busts assets and fires `alt_flush_caches_on_deploy` (page-cache flush +
DB-table dbDelta) on the first PHP request. To trip it immediately:
```bash
curl -s "https://asktherecruiter.com/blog/?bump=$RANDOM" -o /dev/null
```
The deployment first PHP-lints every plugin file, then verifies a cache-busted
public tracker API response after FTPS completes. A failed live verification is
an actionable deployment alert; do not assume an FTP success alone means the
plugin loaded.
Rollback = `git revert` + push (there is no other rollback path; FTP is the only door).
A revert that retypes a version already published is caught by
`version-collision.yml`; give the rollback a NEW number instead.

**The bump is checked on the merge, not only on the PR.** Two branches writing
the same version string to the same line auto-merge cleanly, so nothing
conflicts and both PRs go green. `.github/workflows/version-collision.yml` runs
`railway/version_collision.py` on every push to main and fails the second
merge. Read "two merges claimed one plugin version" below before answering one.

## GitHub workflows (Actions tab)
| Workflow | Trigger | Purpose / inputs |
|---|---|---|
| deploy-plugin | push to main | FTPS deploy of the plugin |
| bls-import | weekly Wed 14:25 UTC + manual | BLS JOLTS + CPS reference data -> `/reference-ingest/bls_jolts_cps` (3 keyless API requests). Macro context only |
| reference-freshness | daily 10:43 UTC + manual | Red + one issue when a stored reference dataset (`/reference/<source>`) is past its release lag. See `railway/reference_freshness.py` SPECS |
| oecd-import | weekly Thu 14:35 UTC + manual | OECD monthly unemployment by sex/age -> `/reference-ingest/oecd_unemployment` (1 keyless SDMX request). Macro context only, CC BY 4.0 |
| oecd-archive | monthly 14th + manual | Full-history OECD unemployment CSV committed to `data/archive/oecd/` |
| fred-import | weekly Fri 14:45 UTC + manual | FRED labour series -> `/reference-ingest/fred_labour` (7 requests, `FRED_API_KEY`). Macro context only |
| fred-archive | monthly 15th + manual | Full-history FRED series CSV committed to `data/archive/fred/` |
| qwi-import | weekly Tue 14:55 UTC + manual | Census QWI hires/separations by state x sector/age/sex/education/race -> `/reference-ingest/census_qwi` (6 x 51 requests, `CENSUS_API_KEY`). Macro context only |
| qwi-archive | monthly 16th + manual | Each pulled QWI quarter as `data/archive/qwi/<YYYY-Qn>.csv` |
| ai-exposure-import | monthly 3rd 15:17 UTC + manual | AI exposure by occupation and metro -> `/reference-ingest/ai_exposure` (GPTs-are-GPTs scores, O*NET titles, BLS OEWS, BLS Employment Projections; keyless). Context only, shown by `[alt_ai_exposure]` on the Sources page |
| indeed-import | weekly Mon 15:23 UTC + manual | Indeed Hiring Lab job postings index, US by sector + national SA aggregate, weekly -> `/reference-ingest/indeed_postings` (2 public GitHub CSVs, keyless, CC BY 4.0). Context only |
| ces-import | weekly Fri 15:41 UTC + manual | BLS CES average weekly hours + hourly earnings, national by supersector, monthly -> `/reference-ingest/bls_ces_hours` (2 keyless BLS API v1 requests). Context only ("hours cut before headcount"). `python3 railway/ces_import.py --dry-run` fetches without posting |
| bfs-import | weekly Thu 15:41 UTC + manual | Census Business Formation Statistics, SA business applications (all + high-propensity), US + states, monthly -> `/reference-ingest/census_bfs` (1 public Census CSV, keyless, public domain; `python bfs_import.py --dry-run` diagnoses without writing). Context only |
| eurostat-import | weekly Wed 15:41 UTC + manual | Eurostat job vacancy rate (`jvs_q_nace2`) + LFS unemployment rate (`une_rt_m`) by EU/EFTA country -> `/reference-ingest/eurostat_labour` (2 JSON-stat requests, keyless, CC BY 4.0). Context only. `python3 railway/eurostat_import.py --dry-run` fetches and prints the diagnostic without posting |
| ai-exposure-archive | monthly 4th + manual | Joined exposure tables as CSVs per OEWS release in `data/archive/ai_exposure/` |
| bls-archive | monthly 12th + manual | Full-history BLS JOLTS + CPS flat files as a Release asset `bls-archive-YYYY-MM` |
| version-collision | push to main + every PR | Fails the SECOND merge that claims a plugin version. See "two merges claimed one plugin version" |
| warn-import | daily 15:00 UTC + manual | WARN sweep. Inputs: states (`all` or `CA,NY`), min_employees, start, limit, **purge** (needs states=all, refuses if scrape <5K) |
| gdelt-backfill | manual | Worldwide news for a date range (costs OpenRouter credits) |
| backfill | manual | EDGAR 8-K historical range |
| news-catchup / seed-ai | manual | Recent-news top-up / curated seed |
| dedupe | manual | Collapse cross-outlet duplicate clusters (WARN exempt) |
| cleanup | manual | Re-normalize country/industry + NULL implausible dates across table+posts |
| migrate | manual | Re-mirror all CPT posts into the fast table |
| trash-entries | manual | **Editorial removal** (post_ids/row_ids + required reason). Log it in TECHLOG + site corrections log |
| data-quality | Mondays 16:00 UTC + manual | Anomaly report: WARN notices ≥5K, same-company multi-state filings, weak links — READ THIS WEEKLY |
| survey-reconcile | monthly + manual | Compares the strict US AI-primary announcement metric against the latest official announcement-survey report; fails if variance exceeds 10% |
| reclassify-legacy-ai | daily + manual | Re-reads linked sources for a bounded batch of legacy AI flags; never deletes rows |
| reason-backfill | daily 04:40 UTC + manual | Tags untagged non-WARN rows from their STORED excerpt only (fixed vocabulary; ERM template rows map from Eurofound's recorded type, freeform rows via `extractor.CLASSIFY_MODEL`, default `google/gemini-2.5-flash-lite`, moved off DeepSeek 2026-09-03). Writes via /edit (pins rows). Inputs: model_batch, deterministic_cap, dry_run |
| enrich-roles | daily 04:23 UTC + manual | Bounded role-category extraction from already-stored row text (roles/excerpt/quotes, no external fetches); fills only blank role_categories, marks evidence-silent rows `unknown` so the queue drains |
| historical-news-sweep | daily + manual | Rotates through one 14-day global GDELT history window per day; dedup makes retries safe |
| announcement-lifecycle-review | daily + manual | Read-only summary of exact-count, source-supported announcement-to-later-record candidates; never auto-merges or changes sources |
| quarterly-report | 7th day after quarter close + manual | Stores an immutable, server-generated State of Layoffs snapshot; accepts only quarter id/status, never client totals or editorial claims |
| canonical-event-migrate | daily + manual | Resumable no-LLM conversion of legacy rows into canonical events with retained source reports |
| company-watchlist | daily + manual | Sweeps big employers with no current-year entry; targeted news search → extractor → poster. Auto-grows via `WATCHLIST_INDEX_URLS`. Inputs: dry_run |
| supplemental-news | daily 14:05 UTC + manual | NewsData.io + Marketaux + Finnhub (non-English/EU news). Dormant per key. Inputs: dry_run |
| distress-watchlist | weekly Tue + manual | CourtListener bankruptcy + Companies House insolvency → distressed names → watchlist news search. Dormant per key. Inputs: dry_run |
| foreign-filings | daily 13:30 UTC + manual | EDINET (JP) + OpenDART (KR) filing bodies → extractor (guards reject non-layoffs). Dormant per key. Low yield by design. Inputs: dry_run |
| recall-precision | weekly Mon 16:10 UTC + manual | **The only place the recall claim can FAIL.** Re-runs the frozen SEC Item 2.05 gold set (57 events) against live data, **commits** `railway/recall_measurement.json`, and exits 2 below `recall_goldset.MATCHED_FLOOR`; also measures count precision (exits 2 when the Wilson 95% lower bound drops under 80%) and AI-attribution precision. Every rate is printed **with its interval**. Needs `contents: write` for the commit. Inputs: RP_PRECISION_SAMPLE |
| rolling-recall | weekly Thu 16:20 UTC + manual | **The coverage figure that ages with the data, not with someone's memory.** Re-enumerates every 8-K carrying structured item 2.05 over a rolling 12 months (window ends 45 days back and advances monthly), scopes each filing deterministically into in-scope / out-of-scope / **undecidable**, matches against `/query`, and **commits** `railway/rolling_recall_measurement.json`. Reports a **band** (count-confirmed .. name+window proposed), never a point, because no editor is in the loop. No floor - `recall-precision` owns the tripwire on its frozen set; this one's denominator moves. $0.00/run, stdlib-only, keyless. Exits 3 (UNKNOWN, not a pass) when the enumeration, the scoping or the host lookups cannot be completed. Publishes to no reader-facing page, on purpose |
| data-integrity | daily 17:30 UTC + manual | **Is the published data CORRECT?** Runs `railway/data_integrity.py` — the live invariants (known duplicate events must count once) shared with `tests/test_dedup_live.py` — and writes the verdict to the health ledger as `data_integrity`. Scheduled 50 min AFTER reconcile-supersets so it sees that pass's result. Exit 2 = failing, exit 3 = could not verify (never a silent pass) |
| subscriber-watch | daily 23:40 UTC + manual | **Subscriber numbers + welcome-cap watch** (owner request 2026-09-27). Reads keyed `/subscriber-stats` (`WP_API_KEY`, VPS runner), summarises totals, net new confirmations + 7-day trend, lists, frequency, welcome sends vs `ALT_WELCOME_DAILY_CAP`, total Brevo sends vs 300; 60-day history in the Actions cache. WARN (email via `ops_notify`, not a red run) at welcome >= 75% of cap or any skipped, total >= 80% of 300, 0 new for 3 days after a non-zero week, or a day >= 3x the 7-day average; mails a recommended cap. Exit 3 = route unreadable. `railway/subscriber_watch.py` |
| health-digest | Mondays 12:00 UTC + manual | **Autonomy tripwire.** Reads source-health ledger; fails RED and **emails info@asktherecruiter.com** (via `/alert`) when a source goes STALE or degrades, **or when a live data-integrity check is failing** (subject leads "WRONG NUMBER LIVE"). Weekly is the backstop only — the fast paths are `ops_status.py` [3] and the daily data-integrity run. Email body carries a paste-ready Claude fix instruction. Inputs: dry_run |
| digest-send | 6:07 AM ET daily + 7:37 AM ET Mondays + 9:07 AM ET on the 1st (six cron lines, two per slot; the DST guard in `railway/digest_slot.py` makes the wrong-offset tick a free no-op that exits 0; **the minute is :07/:37 on purpose**, see the digest section) + manual | **The email digest's sending half.** Pulls the due recipients from the keyed `/digest-recipients`, relays through the transport chosen by `DIGEST_TRANSPORT`, records counts to `digest_mailer`, and a weekly pass additionally stamps `digest_weekly` (ceiling 9d = its 7-day cadence + 2 of slack) so a weekly slot that stops firing cannot hide behind the daily pass's row. `ops_status.py` [4c] reads it and raises an issue. **DORMANT: `dryrun` by default, so it prints the exact email and sends nothing, exit 0.** Arming it is three owner steps, see "The email digest: arming the sender". Inputs: dry_run, freq, limit |
| tracker-diff | dormant BY DESIGN (owner decision 2026-07-28) | Optional gap-chase against a private feed. Competitor tracking is handled by the LOCAL benchmark instead; this loop is not needed, exits green on schedule, and nobody should be asked to enable it |

The advisory classification spot-check inside `data-quality`
(`daily_classification_spotcheck.SPOTCHECK_MODEL`, default
`google/gemini-2.5-flash-lite` since 2026-09-03, was DeepSeek) retries
temporary network/model failures and writes an explicit warning to the Actions
summary
without failing the whole report. A failed attempted automatic correction still
fails loudly, because that is a data-changing operation.

Secrets (repo → Settings → Actions): `WP_API_KEY` (from wp-admin → Tools → AI Layoff
Tracker), `OPENROUTER_API_KEY`, `FTP_USER`/`FTP_PASSWORD`/`FTP_HOST`, `NEWSAPI_KEY`,
`GCP_BIGQUERY_CREDENTIALS_JSON`.
Railway env: `OPENROUTER_API_KEY`, `WP_API_KEY`, `WP_SITE_URL=https://asktherecruiter.com/blog`.
Optional Railway env: `PRESS_RELEASE_FEEDS` (JSON array of reviewed official company RSS/Atom feeds; see `.env.example`).

**Dormant-source keys** (each collector runs only when its key is present; add in
repo → Settings → Actions → Secrets, exact name):
| Secret | Activates | Status / notes |
|---|---|---|
| `NEWSDATA_API_KEY` | supplemental-news (NewsData.io) | Free tier caps `q` at 100 chars; endpoint is `/api/1/latest` |
| `MARKETAUX_API_KEY` | supplemental-news (Marketaux) | Search syntax uses `|` for OR, not the word "OR" |
| `FINNHUB_API_KEY` | supplemental-news (Finnhub) | Ticker-based; reuses `seed_data/earnings_tickers.csv` |
| `COURTLISTENER_API_KEY` | distress-watchlist (US bankruptcy) | Only "In re <Debtor>" petition captions kept |
| `COMPANIES_HOUSE_API_KEY_UK` | distress-watchlist (UK insolvency) | HTTP Basic (key as username) |
| `EDINET_API_KEY_JP` | foreign-filings (Japan) | Low yield; extractor guards protect quality |
| `OPENDART_API_KEY_KR` | foreign-filings (Korea) | Low yield; `list_disclosures` needs (start,end) dates |
| ~~`FMP_API_KEY`~~ | (dropped) | Transcripts are paid-only (HTTP 402, Ultimate tier) — earnings ingest removed. Re-checked 2026-08-29: still Ultimate at FMP, Premium at Finnhub, and no other key we hold serves transcripts. The stray `earnings_ingest` health-page label was deleted then (TECHLOG 2026-08-29); **do not re-declare it without a key that can actually reach transcripts.** |

Every dormant source ships DORMANT and exits clean when its key is absent, so
adding a key is the only step to activate it. First run each in `dry_run=1` and
read the diagnostics (they log the raw API status) before trusting live output.

## Which jobs run on the VPS and why (2026-09-13)

**Anything that reads or writes asktherecruiter.com runs on the Contabo VPS
(173.249.57.163), never on a GitHub-hosted runner.** ChemiCloud's Imunify360
bot protection challenges every datacenter address. From a GitHub-hosted
runner a live call gets HTTP 403, or an HTML "One moment, please" page on a
2xx, and a job that reads that as an answer exits green having done nothing:
`archive-backfill` on 2026-09-13 10:23 was "success" and re-checked zero rows.
The owner whitelisted ONE fixed address, that VPS, and registered it as a
self-hosted runner in both tracker repos (labels `self-hosted, Linux, X64,
contabo`; names `atr-runner-ai-layoff-tracker` and
`atr-runner-talent-intelligence-tracker`).

The rule, per workflow, in `.github/workflows/`:

- **Class (a), touches the host** (`WP_SITE_URL`, `host_call`,
  `endpoint_check`, `reader_freshness`, any curl to the site, the lftp deploy,
  `/add`, `/bulk`, `/query`, the REST API): `runs-on: [self-hosted, linux,
  contabo]`. 72 workflows here, including `deploy-plugin`,
  `live-surface-check`, every collector, every correction, `data-integrity`,
  `health-digest`, `subscriber-watch`, `digest-send`, `backup-export` and `contrast-audit`.
- **One workflow is both, in two jobs.** `warn-import` scrapes the US
  registers in a `scrape` job on `ubuntu-latest` and posts them from the VPS in
  `warn` (`railway/warn_relay.py`). The VPS is in Europe and about a third of
  the state sites refuse it: 18 states read zero from 2026-09-16 until the
  split. A collector that goes to zero the day its job moved runners has a
  network problem, not a parser problem; check the log for connect timeouts and
  403s before opening a scraper. The scrape job holds no secret.
  `archive-backfill` is the same shape for the same reason (web.archive.org
  throttles the VPS): plan on the VPS, `capture` hosted with no secret, `record`
  on the VPS (`railway/archive_relay.py`).
- **Class (b), never touches the host** (repo-only checks, DNS and IMAP mail
  checks, Resend mail, GitHub API only): stays on `ubuntu-latest`. That is
  `tests`, `card-contract`, `style-standard`, `version-collision`,
  `subscriber-backup-drill`, `ci-alert`, `ci-alert-selftest`, `alert-drain`,
  `ci-noise-report`, `self-heal`, `mail-auth-watch`, `dmarc-report-check`,
  `mailbox-janitor`, `opsmail-selftest`, `archive-sources` (Wayback only),
  `nc-warn-check`, `jobindsats-key-probe`,
  `official-connector-credential-smoke`, and the dry-run and A/B harnesses
  (`ab-ai-causation`, `ab-extraction-models`, `hi-warn-dryrun`,
  `warn-llm-probe`, `wv-warn-dryrun`), which carry `WP_API_KEY` but call no
  route.
- `ci-alert` and `alert-drain` stay on GitHub on purpose: they are the alarm,
  they deliver through Resend, and an alarm about the VPS runner must not
  queue behind the VPS runner. `self-heal` stays because it runs an
  autonomous agent with `gh` and a merge gate; the one whitelisted address
  should not also be the box that agent gets a shell on.
- The Railway cron (`railway/railway.toml`, `python cron.py`, 22:00 UTC) has a
  VPS twin since 2026-09-28: `ingest-cron-vps.yml`, class (a), same schedule
  string (run_slice and the public "next update" derive from railway.toml, so
  keep them identical). It is DORMANT: the schedule only fires when the repo
  variable `ALT_INGEST_ON_VPS` is `true`. **Owner steps to switch, in this
  order:** (1) dispatch `ingest-cron-vps.yml` once by hand and read the log for
  403s/timeouts on Google News, SEC EDGAR, GDELT and the EDINET/OpenDART/CVM
  probes (the WARN lesson: third parties may refuse the VPS); (2) copy every
  variable set on the Railway `layoff-cron` service that the workflow does not
  set (e.g. `ALT_GATE_MODE`, `GDELT_PREFER_BQ`, `GOOGLE_NEWS_MAX`) into the
  workflow or repo variables; (3) in Railway, clear the `layoff-cron` Cron
  Schedule (or delete the service); (4) set `ALT_INGEST_ON_VPS=true`. Never
  run both: the second run re-pays for every candidate the first did not post.
  Rollback: unset the variable, restore the Railway schedule.

**One runner serialises everything.** GitHub's scheduler already delays cron
jobs by hours and then fires them in a bunch, which is part of what overloads
the shared host, so the queue is a feature. `timeout-minutes` counts from job
START, not from queueing, so a long wait cannot expire a job. Every class (a)
workflow with a `concurrency:` block has `cancel-in-progress: false`; the
`cancel-in-progress: true` groups are all class (b) push/PR workflows.

**What the VPS has and lacks.** Ubuntu 24.04, system Python 3.12, Node 22,
git, jq, curl, lftp, php-cli. `actions/setup-python` works (it downloads into
the runner's tool cache on first use). Installs that a GitHub image gave for
free are now guarded with `command -v` so they run once per box:
`hi-warn-import` (tesseract), `ftp-target-probe`, `find-site-css` and the
deploy (lftp); `deploy-plugin` skips `setup-php` when
`runner.environment == 'self-hosted'`. Two jobs need something the VPS does
not ship: **`contrast-audit` needs a Chrome binary** (`CHROME_BIN` or
`google-chrome-stable` on PATH; its first step fails loudly until one is
installed) and **`backup-export` needs the `gh` CLI** for `gh release`.

**Proving a move.** A green run is not proof until the runner has taken one
scheduled job: `gh run list --workflow=<name> -L 1 --json runnerName` shows
`atr-runner-ai-layoff-tracker` when it did. Do not dispatch several by hand
at once; they will queue, and the host is what the queue protects.

## Runner minutes: caching, cancelling, and the arithmetic (the sandbox pattern)

**Both tracker repos are PUBLIC, so their Actions minutes are free and always
will be.** This section exists for `asktherecruiter-sandbox`, which is PRIVATE:
there every minute comes out of a 3,000/month allowance and bills at
$0.008/min past it. Copy the shape from here; the numbers below are measured on
this repo's runners, not estimated.

### How a minute is actually billed
GitHub bills **per job, rounded UP to the whole minute**, on the wall clock
between the job starting and finishing. Three consequences that decide almost
everything:
- A 12-second job costs **1 minute**. Making a fast job faster buys nothing.
- A 5-way matrix costs **5 jobs**, so it costs at least 5 minutes even if every
  shard is trivial. Sharding trades wall clock for minutes; that is a real
  trade, not a free win.
- A `skipped` job costs **0**. A `cancelled` job costs the minutes it already
  burned. **Prefer a condition that skips over a group that cancels.**

Scheduled cost is just multiplication. Runs per month, per cron:

| cron | runs/month | at 1 billed min | at 6 billed min |
|---|---|---|---|
| `*/15 * * * *` (every 15 min) | 2,880 | 2,880 min | 17,280 min |
| `0 */6 * * *` (every 6 h) | 120 | 120 min | 720 min |
| daily | 30 | 30 min | 180 min |
| weekly | 4.3 | 4 min | 26 min |

A quarter-hourly cron eats the whole private allowance on its own. Before
adding one, ask whether hourly answers the same question.

### What to cache, and how to key it
Cache the dependency install, keyed on **the lock file's own hash**:

```yaml
- uses: actions/setup-python@v6
  with:
    python-version: '3.12'
    cache: 'pip'
    cache-dependency-path: railway/requirements.lock
```

Rules:
- **Key on the lock, never on a floor file.** The key is the hash of the file
  you name, so a lock change invalidates the cache automatically and a cache
  entry can never outlive the lock that vouched for it.
- **`--require-hashes` stays.** Caching wheels the lock already vouches for is
  safe; a cache that lets pip resolve something the lock did not vouch for is
  not. The install line is unchanged by caching, and
  `railway/tests/test_dependency_pinning.py` fails if it ever is not.
- **Key on the exact lock the job installs, never a glob.** `tests.yml` named
  `requirements*.lock` until 2026-08-19, so a change to a lock it never
  installed churned its key.
- **You CANNOT separate a light install from a heavy one this way, and this is
  the trap.** `setup-python` computes its key as
  `setup-python-<os>-<arch>-python-<exact patch version>-pip-<hash>` and falls
  back on a **prefix restore-key**. So a job keyed on `requirements-min.lock`
  restores whatever cache exists under that prefix — including the 130 MB
  full-lock one — any time its exact key misses. And the exact key misses
  routinely, because the hosted image's Python patch version is IN the key:
  measured on 2026-08-19, two runs eleven minutes apart got 3.12.14 and 3.12.13
  and both fell through to a heavy cache. **The fix is not a better key. It is
  not caching the light job at all.**

**MEASURED 2026-08-19, and the numbers decided the design.**

| job | install | setup-python | post (save) | total dep overhead |
|---|---|---|---|---|
| full lock, uncached | 20-23s | 0-1s | 0s | **20-24s** |
| full lock, cached (exact hit) | 20-21s | 1s | 0s | **21-22s** |
| min lock, uncached | 4-6s | 0-1s | 0-1s | **4-7s** |
| min lock, cached | 4-5s | 4-6s | 2-3s | **10-14s** |

Caching the **full** lock is a wash — most of a pip install is unpacking
wheels, not fetching them, so a 130 MB cache restore buys back about what it
costs. Caching the **min** lock made it roughly **5 seconds slower**: a 4-second
install cannot repay a 130 MB transfer. So this repo caches the full lock only,
on 29 workflows, and the 22 health/min-lock workflows deliberately have no
cache at all. Do not "finish the job" by adding it back.

Node is the opposite story and worth caching without hesitation: `npm ci` runs
24-35s and `cache: 'npm'` keyed on `package-lock.json` genuinely pays.

**The conclusion to carry into the sandbox: dependency caching is not the
lever.** Against per-job minute rounding a 3-second saving is exactly zero
minutes. Job count and cron frequency are the lever.

### Where `cancel-in-progress` is safe, and where it is forbidden
It belongs **only** where a newer commit makes an older run pointless: test,
lint and build gates on `pull_request`. In this repo that is `tests.yml`,
`card-contract.yml` and `style-standard.yml` — three files, not a sweep.

Use this shape:

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.event_name == 'pull_request' && github.head_ref || github.run_id }}
  cancel-in-progress: true
```

The `github.run_id` fallback is the load-bearing half: for a push, a schedule
or a dispatch the group is unique to that one run, so nothing ever queues
behind anything and `cancel-in-progress` is structurally unreachable. Only PR
runs of the same head ref supersede each other.

**Never put it on:**
- **Anything that writes or posts rows.** A half-finished ingest cancelled
  mid-write is a corruption risk, and this repo's corrections need
  `/bulk-purge` + full re-import rather than a plain upsert.
- **Anything that sends** — `digest-send`, `alert-drain`, `ci-alert`. A muted
  alarm is worse than a slow one.
- **Deploys.** A cancelled FTPS upload is exactly the defect that left
  `ai-layoff-tracker.php` newer than `page-tracker.php` and served readers a
  mismatched build for 25 minutes. `deploy-plugin.yml` keeps
  `cancel-in-progress: false` deliberately.
- **Scheduled data jobs generally.** They do not have a "newer commit"; they
  have work to do.

**And be careful with the concurrency GROUP itself, not just the flag.** A
group shared across runs cancels runs that have not started a single job. On
2026-08-18 that made the self-healer blind: **57 of its last 100 runs concluded
`cancelled` with ZERO jobs**, including the one healable failure of that
evening. The fix was to key the group to the triggering run. `cancelled` is
also a conclusion this repo's alerter and healer then have to interpret, so
manufacturing one out of ordinary contention is noise on the exact channel that
reports real failures. Do not touch `self-heal.yml`'s concurrency.

### The cheapest thing you can do
Skip, do not cancel, and do not start. In order of what it saves:
1. **`paths:` filters on push/PR gates** — a docs-only commit should start no
   job at all.
2. **`if:` conditions that skip** — a skipped job bills nothing. The Self-heal
   workflow's 84 no-op runs in the sandbox last month cost **0 minutes**
   because they skip rather than start.
3. **Lower cron frequency** — see the table above.
4. **Fewer matrix legs** — each leg is a job, and each job rounds up.
5. **Dependency caching** — measured here as a wash on the heavy lock
   and a small LOSS on the light one. Do it for `npm ci`; do not assume it
   for pip.

### Monthly costs, and where each one is read (2026-09-22)

The full register lives in the sandbox's `docs/OPERATIONS-STATUS.md`
("Monthly costs and where each is read"); this is the short mirror so an ops
session here knows what a bill looks like before it looks wrong.

| Line | Where it is read | Shape |
|---|---|---|
| GitHub Actions | `gh api "orgs/dk-forge/settings/billing/usage?year=Y&month=M"`, `usageItems` summed per `repositoryName` | Both trackers are public: gross only, net $0. The sandbox is private: September 2026 read 4,829 hosted minutes, $10.00 net; the org budget is $15 with "Stop usage" on, and it tripped on 2026-09-22 and darkened every hosted watchdog there. |
| OpenRouter | openrouter.ai keys page, per-key monthly caps ($30 layoff, $30 talent, $100 sandbox); the blocker in practice is the prepaid credit balance at openrouter.ai/settings/credits, not a cap | ~$5/month per tracker by design (`railway/spend_jobs.json` is this repo's ledger, `ops_status [5]`); the sandbox meters per call into its `llm_invocations` table. |
| Claude routines | The owner's Claude plan: the hourly Cloud Checker and the two-hourly Sandbox Builder | No invoice line; a weekly limit silences both at once. |
| Contabo VPS | Fixed monthly, the one self-hosted runner for all three repos | Unchanged by anything in a repo. |
| Railway, Supabase | Their dashboards | Railway's `layoff-cron` can be retired once `ingest-cron-vps.yml` is switched on (steps under "Which jobs run on the VPS and why"). |

**Hosted minutes policy.** A GitHub-hosted runner is for the smoke detector
of the VPS and nothing else: a probe that must keep running when the VPS is
down. In this repo that is free; in the private sandbox every such job bills
a whole minute, so the sandbox's backend probe lost its hosted job on
2026-09-22 and `sandbox-uptime-check.yml` HERE is the hosted copy (it reads
the TLS certificates too). Everything else runs on the VPS. The sandbox's
train watchdog and main-green check could NOT move here yet:
`sandbox-token-probe.yml` measured `MERGE_TRAIN_TOKEN` and every Actions
door (runs, jobs, workflows, logs), check-runs and commit statuses answer
403; re-run that probe after the owner widens the token and move them only
when every line reads OK (TECHLOG 2026-09-22).

## "X is broken" playbooks

### The deploy is green and the site does not move

**Symptom.** The deploy workflow succeeds, the mirror logs `Transferring file`
for every file, and `/status` keeps reporting the previous version. Every check
in this repo stays green, because they all read their version FROM THE LIVE
SITE and the live site is internally coherent at the old build.

**First, tell the three cases apart. Do not guess between them.**

1. Read the deploy's step **"Verify the bytes we just wrote are the bytes we
   meant to write."** If it FAILS, the upload did not land: a permission, a
   path or a disk. If it PASSES while the origin still serves the old version,
   go to 2 -- the write landed somewhere.
2. Ask whether it landed on the machine that serves the site:

   ```bash
   gh workflow run ftp-target-probe.yml     # read-only, writes nothing
   ```

   It prints a verdict comparing `FTP_HOST`'s resolved address against the
   origin, lists the FTP home, and reports which candidate trees hold the
   plugin and at what version. It never prints a credential.
3. If `FTP_HOST` DOES point at the origin and the bytes are there, only then is
   it a cache: check `Last-Modified` on a static plugin asset, which bypasses
   both the page cache and opcache.

   ```bash
   curl -sI -A 'AiLayoffTracker/1.0 (+https://asktherecruiter.com)' \
     "https://asktherecruiter.com/blog/wp-content/plugins/ai-layoff-tracker/assets/health.js?cb=$RANDOM" \
     | grep -iE 'last-modified|cf-cache-status'
   ```

   A `Last-Modified` older than the deploy with `cf-cache-status: MISS` means
   the ORIGIN holds the old file, not an edge. That is not a cache problem.

**The one that has actually happened (2026-09-09).** `FTP_HOST` is a literal
address, and the hosting move repointed DNS without moving it, so four deploys
wrote a complete, correct plugin onto the old server. The fix is the owner's:
point `FTP_HOST` at **`blogorigin.asktherecruiter.com`**, which is DNS-only,
already resolves to the live host, and follows the origin if it moves again.
`FTP_USERNAME` / `FTP_PASSWORD` belong to the old account and may also need
rotating. A session must not guess or set credentials.

**Do not** answer this by widening the reader-wait window, by comparing the
live site to itself, or by trusting the mirror's transfer log. A transfer log
is the client's account of what it sent, not the server's account of what it
kept.


**A COLLECTOR RUN NEVER FINISHED** (`ops_status [2e]`)

`cron.py` posts a `running` note before each collector and an `ok`/`degraded`
note after it, so every attempt is a PAIR. `[2e]` reads the append-only
`/source-runs` telemetry and reports a `running` that nothing ever answered.

This is NOT the same finding as DARK or QUIET below. Those ask whether a source
is PUBLISHING; this asks whether the run got to the end at all. Nothing checked
it until 2026-08-20, and nothing could: the health ledger keeps only the LATEST
note per source, so the next day's run overwrites the orphan within a day, and
an orphaned `running` carries a FRESH `checked_at` - so a collector that died
mid-flight landed in section [2]'s "N source(s) OK" AND reset its own staleness
clock while doing it. Three gdelt runs (2026-07-22, 2026-08-02, 2026-08-19) and
the whole 2026-08-16 run had already been lost this way with every surface green.

1. **Decide which of the two shapes it is. They have different fixes.**
   - **First map the COLLECTOR to its JOB — `[2e]` and the spend ledger are
     keyed differently, and the step below is unusable until you do.** `[2e]`
     names a collector (`gdelt`, `local_news`, `role_enrichment`);
     `spend_jobs.json` is keyed by the JOB that ran it, and several collectors
     share one. Read it off the module that reports the id:

     | collector | module | job in `spend_jobs.json` |
     |---|---|---|
     | `gdelt`, `local_news`, `regional_feeds` | `railway/cron.py` | `railway-cron` |
     | `role_enrichment` | `railway/enrich_roles.py` | `enrich-roles` |
     | `gdelt_historical` | `railway/gdelt_backfill.py` | **none — see below** |

   - **The process died.** `railway/spend_jobs.json` holds an end-of-run record
     for every run of that JOB that reached the end. No record on that date
     means the process did not get there. Check the ledger's own commit date
     first (`git log -1 -- railway/spend_jobs.json`): a record missing because
     the harvest has not run since is lag, not a death.
   - **It cannot be decided at all, for some jobs.** `historical-news-sweep`
     and `gdelt-backfill` have NEVER written an end-of-run record, so an orphan
     from `gdelt_historical` is permanently **UNKNOWN** — not triaged, and not
     clean. Do not read the absence as a death; it is the absence of the
     instrument. (Found 2026-08-28 while triaging six orphans.)
   - **The terminal health POST was dropped.** `report_source_health` retries
     three times and then gives up silently, on purpose - a telemetry write must
     never fail a completed job. A record IN `spend_jobs.json` plus a missing
     terminal note means the run finished and only the note was lost. That is a
     host blip, not an ingest failure; note it and move on.

2. **If the process died, get Railway's own log.** It is the ONLY place the
   cause is recorded: Railway cannot be log-harvested from this repo, and
   `restartPolicyType = "NEVER"` means a killed run is not retried, so nothing
   here can see an OOM or a platform kill. Railway dashboard -> the
   layoff-cron service -> the deployment covering that timestamp.

3. **What the run cost you.** A death is not silent data loss of the whole day:
   collectors that finished before it posted their rows, and every rotation
   slice postpones rather than strands (pinned by
   `tests/test_rotation_covers_ring.py`). What IS lost is that run's window for
   the collectors after the death point, and GDELT's 36h window only overlaps
   one missed daily run, so two consecutive deaths are a real gap.

**The window is gathered per source, and that is load-bearing.** `/source-runs`
caps `per_page` at 200 with no pagination, while its `since` field still
advertises the whole requested window. One unfiltered 14-day fetch returns the
newest 200 rows and READS complete: on 2026-08-21 it reached back only to 08-17
and reported ONE orphan where there were six. `run_completion.collect()` uses
the unfiltered call only to DISCOVER which sources reported, then re-queries
each one, and names any source that still fills a page as UNCHECKED rather than
clean. Do not simplify it back to a single call.

**Do NOT** answer a repeat by widening `run_completion.GRACE`. The grace is
sized to avoid convicting a run that is still in flight (one hour, ~8x the
slowest single collector), not to wait out a collector that keeps dying.

**Since 2026-09-05 a run killed from the outside answers its own note.**
`source_health.py` posts `degraded` with detail `interrupted: SIGTERM before
the run finished (container replaced or job cancelled)` on SIGTERM/SIGINT, so
a kill no longer shows in `[2e]` at all; it shows on the Health page and in
`/source-runs` as that `degraded` row. When you see one: for `railway-cron`
collectors check `railway deployment list` for a deploy overlapping 22:00Z (a
container replaced mid-run); for `gdelt_historical` / `archive_backfill` look
for a `cancelled` GitHub run on that date (a `timeout-minutes` or concurrency
cancel). A `running` STILL orphaned after this date means the process died
harder than SIGTERM (OOM, SIGKILL with no grace) or the note itself was
refused; the run log's one `exiting anyway` line says which.

**A COLLECTOR WENT DARK** (`ops_status [2b]`, or an email whose subject is
`United States - <State> WARN`)

Dark means the collector still runs and still answers, and everything it
returns is old. This is NOT the same as a broken collector, and until
2026-08-19 nothing in this repo could tell them apart: every WARN tripwire was
a COUNT floor, so a collector re-reading a frozen archive returned its whole
history every run, cleared every floor, and reported healthy. Kansas looked
green for 110 days while publishing nothing.

0. **Check whether it is DARK or merely QUIET first.** They are different
   findings and only one of them is a defect. QUIET (`p` between 0.01 and 0.05
   against the source's own recent rate) means the register is publishing less
   than expected and there is no evidence the collector is at fault - Kansas
   read exactly like this at p=0.023, and an audit found we already held every
   notice in its window. A QUIET source is never emailed as a breakage and
   never recorded BROKEN. Do not go looking for a bug in it; note it and move
   on. Everything below is for a source the ledger calls BROKEN.
1. **Read the classification before touching anything.** It is in the email, in
   `ops_status [2b]`, and in `python3 railway/source_freshness.py --report`.
   * `drift` - it returns rows, none newer. The listing, the pagination or the
     date column it reads has moved. This is the common case and the one a
     session fixes quickly.
   * `format_change` - it answers, but fewer rows parse than its own floor.
     Compare the live markup against the parser's field mapping.
   * `hard_failure` - it errored or returned nothing. Check the portal still
     exists at the URL we cite before writing any parser code.
2. **Fix the collector. NEVER the judge.** The one repair that must never
   happen is widening `ALPHA`, `CADENCE_MARGIN` or `MIN_DARK_DAYS`, or writing
   `UNAVAILABLE` into `railway/source_state.json`, to make the alarm stop. That
   turns every real outage green. Both files are in `self_heal.py` FORBIDDEN
   and the guard job re-checks the branch's real diff.
3. **Prove the fix with rows, not with a green run.** A collector repaired into
   returning garbage is worse than one that is dark, because WARN rows go
   straight to `/bulk` and the public table. Run it against the real register
   and read what came back: employers non-empty, job counts parsed, dates in a
   sane range, and a row count plausible against that state's own historical
   rate rather than 10x or a tenth of it.
4. **It clears itself.** The next run whose frontier advances records HEALTHY
   and mails one RECOVERED notice. Nothing needs closing by hand.
5. **If it genuinely cannot be collected**, a HUMAN records that, with a reason
   and a date:
   `python3 railway/source_freshness.py --classify-unavailable warn:XX
   --reviewer "<name>" --reason "<why>"`. A machine may never do this. A
   BROKEN source stays BROKEN with its age climbing until it is fixed or
   classified; it never ages out and it never becomes UNAVAILABLE on its own.

**WHAT IS AND IS NOT AUTO-FIXABLE, HONESTLY.** The tracker is about 99%
automated and this does not move that number. These will always need a person:
a state with no public register at all (WY by statute; AR and NH by
records-request; PR, GU and VI publish no list), a policy refusal like
Oklahoma's headcount-free projection behind an undocumented internal API, a
portal that migrated to a new platform, and infrastructure flakiness such as a
register refusing requests from a runner. Detection covers all of them.
Repair does not, and claiming otherwise is how Kansas stayed green.

**A COLLECTOR HAS NEVER REPORTED AT ALL** (`ops_status [2c]`)

Worse than dark, because it does not render green - it does not render. The
inventory is built from what SHOULD exist (the 56 US jurisdictions, and the
`meta{}` registry in `assets/health.js` that the session ritual already
requires you to update) and diffed against the live health ledger. Anything
declared with no health row is `NEVER_REPORTED`. Either the collector does not
run, or it runs and never calls `report_source_health`. Find out which before
anything else; a source that was retired needs step 3 of the retirement
("stop every remaining path that posts health under that id"), and a source
that was never built needs its label removed from the health page until it is.


**TWO MERGES CLAIMED ONE PLUGIN VERSION** (`Plugin version collision` is red)

The failing run names the cause, the files and the number to use. Read it
first; everything below is the reasoning behind it.

1. **You are stale, not wrong.** Your branch was correct against the main it
   was written from, and another merge took the number while you were in
   checks. Rebase onto main, set BOTH `Version:` and `ALT_VERSION` in
   `ai-layoff-tracker.php` to the number the run prints, and push.
2. **Never answer it by reverting the other session's merge.** Both changes are
   wanted. Only the number is contested.
3. **Check what actually shipped before moving on.** One version with two
   builds is the state `reader_freshness.py` reads as a FAULT, and it is right
   to. Run `python3 railway/reader_freshness.py` and confirm one version
   answers with one build stamp.
4. **`LANDED_NOOP` means your merge shipped nothing.** Your branch changed
   plugin files, the merge changed none, so main already had those bytes from
   the session that beat you. Confirm the two edits really are identical
   before assuming yours is safely gone.
5. **`REUSED` means the number is spent.** A version string is published once.
   Caches and readers already hold an answer under it, so take a new one.
6. **Record the number in `docs/HANDOFF.md` as you take it.** Writing the claim
   down is necessary and is not sufficient, which is why the check exists, but
   it still stops the cheap half of the races.
7. **Do not silence the check by widening it.** A workflow-only or Python-only
   change touches no plugin file and is skipped already; if it fired, plugin
   bytes really did move.

**NO OPERATIONAL EMAIL IS ARRIVING** (no CI alert, no RECOVERED, no health digest)

Operational mail goes through Resend since 2026-08-19, not through the
WordPress host. The reader digest is a separate relay and a separate budget;
nothing here applies to it.

1. **Prove the relay, not the code.** Actions -> "Ops mail selftest" ->
   `Run workflow`. Leave `send` unchecked first: it lists the sending domains
   the Resend account has verified and sends nothing. Then run it again with
   `send` checked and read the inbox. The key is never printed by either run.
2. **`(none)` in the domain list, or `HTTP 403`/`422` on the send.** The From
   address is not on a domain this account has verified. That is the owner's
   job in the Resend dashboard, and it is DNS, not code. Until then set the
   `OPS_MAIL_FROM` repository variable to an address on a domain that IS
   verified. Do not "fix" it by pointing alerts back at the WordPress host.
3. **`HTTP 401`.** `RESEND_API_KEY` is wrong or revoked. Only the owner can
   rotate it. Never print it, never echo it, never paste it into a log.
4. **Alerts are HELD.** `python3 railway/ops_status.py` section `[4b]` lists
   them, and `alert-drain.yml` retries every 30 minutes. A held alert is a kept
   promise, not a failure, and the drain run stays GREEN while the relay is
   away. Do not restore an `exit 1` on a failed send: that is what let one
   outage manufacture red runs which manufacture alerts which also fail.

**A RED RUN PRODUCED NO EMAIL AND NOTHING IS HELD**

The cause is probably already open, which is the design working. Run
`python3 railway/alert_state.py` (or `ops_status.py [4b2]`) to see exactly what
is being suppressed and since when. An open alarm stays quiet until a green run
of the same scope clears it, with one `STILL FAILING` reminder at 14 days.

**Never clear it by hand-editing `railway/alert_state.json`.** Push a green run
of that workflow instead. Editing the ledger to force an email is how the
fourteen-day window and the RECOVERED-once guarantee get quietly broken, and
neither failure announces itself. If no green run of that scope can ever happen,
read the next playbook — there is a sanctioned command, and it is not an editor.

**AN OPEN ALARM CANNOT CLEAR ITSELF** (`ORPHANED` or `MERGED` in `[4b2]`)

`ops_status.py [4b2]` and `python3 railway/alert_state.py --check-branches` both
name these. They are open alarms that **no green run will ever clear**, because
the branch they are keyed to is finished.

A cause raised by `ci_alert` is scoped `<workflow>:<branch>:<fingerprint>` and
clears only when a green run of **that** scope posts its resolve.
`.github/workflows/tests.yml` fires on `pull_request` and on pushes to `main`.
So once a feature branch's PR lands, nothing will run under that scope again.
The entry sits open forever and earns one **false `STILL FAILING` email every 14
days** about work that shipped. Two spellings, proved differently:

| Status | What was proved | Can it come back? |
|---|---|---|
| `ORPHANED` | The branch is **gone from origin**. There is no ref left to push to. | No. Permanent. |
| `MERGED` | The branch is still on origin but is an **ancestor of main** — its PR landed and it is parked. | Only if someone pushes to it again, which is why it is a weaker word. |
| `branch?` | Origin was asked and did not answer. **UNKNOWN, not a pass** and not an accusation. | Re-run where `git ls-remote origin` works. |

This is not new behaviour. The endpoint-backed design had the identical gap and
`railway/alert_outbox.json` is full of `resolve:tests:<feature-branch>` entries
that had nothing to clear. What changed on 2026-08-19 is that the ledger is a
committed file, so the residue is finally **visible**.

**Close it the way an incident is closed, never with an editor.** Same rule as
`data_integrity --close-incident`: a human, a finding, and evidence.

```bash
python3 railway/alert_state.py --close <key> --reviewed-by <name> --reason "<40+ chars of what you actually found>" --fixed-in <commit|version|PR>
```

`--fixed-in` is the load-bearing argument and the one to resist skipping. **A
parked branch is evidence about a branch, not about a defect.** Go and confirm
the cause is gone from main before you close — for a test assertion, that means
running that test on main:

```bash
git log --oneline -S "<the guarded symbol>" origin/main -- <path>
```

If nobody can name where the cause was fixed, it may still be live, and closing
the alarm suppresses the **next genuine raise of it**. The command refuses a
missing reviewer, a one-word reason or a missing `--fixed-in`, and writes
nothing when it refuses.

Then **commit `railway/alert_state.json`**. The close removes the entry exactly
the way a `resolve` does, so nothing about dedup moves: if the cause ever
recurs it alarms again, once. What a close adds is an audit record —
`python3 railway/alert_state.py --closed` prints who decided, why, and where the
fix landed. `railway/tests/test_alert_state_close.py` holds all of it.

**A collector is RETURNING NOTHING** (digest subject `SOURCE RETURNING NOTHING`)
The digest exits 2 and the email leads with what the source is worth, plus the
candidate routes for it. That listing comes from `railway/source_value.py`,
which is the file to read first and the file to update when you learn something.

**Check DISCOVERY before the parser.** A collector returning 0 has usually lost
the step that FINDS its documents, not the step that reads them. On 2026-08-13
`warn_quebec` reported "parser returned 0, check PDF layout" for days while the
parser was perfect: it discovered its PDFs by scraping one HTML landing page,
and that page returned links to a laptop but not to a GitHub runner. The message
accused the only component that was working.

**Do this, in order.**
1. **Run the collector locally and read what it says**, e.g.
   `cd railway && python3 sources/quebec.py 4`. If it works locally but not in
   CI, the difference is the network path, not the code: a WAF, a bot wall or a
   geo-block on the runner's IP. Confirm from the workflow log
   (`gh run view <id> --log | grep -i <source>`) rather than guessing.
2. **Find a route that needs no HTML.** This is the durable fix and the one the
   owner asks for. In order of preference: a constructible URL pattern (Quebec's
   `CDN_TEMPLATE`), an open-data/CKAN endpoint, an RSS feed, a Wayback snapshot.
   Keep the original route too, since it is what catches a change to the naming
   pattern; make the two a UNION, not a fallback.
3. **Audit against the source's OWN declared totals** if it publishes any. The
   Quebec PDFs print `Total - Nombre d'avis`, so the collector can report "83 of
   the 84 this document declares" instead of a bare count. Every thin-parse
   defect found that day was invisible until that comparison existed.
4. **Record what you learned in `source_value.py`** — the worth line and the
   routes. The next breakage should arrive with candidates attached.

**A host that would not answer is NOT a source that broke** (added 2026-08-18).
Before you audit a parser, check whether the collector ever got to read
anything. Three separate degraded items on 2026-08-18 were one fact: an
upstream host refused the datacentre and the collector reported it as our
defect.
* `warn_custom_legacy` said `LA=33 (floor 324) - likely site drift`. Louisiana's
  parser returns 324 from a laptop; 33 is exactly the two years laworks.net
  still hosts live, because the other ten come from Wayback and Wayback was
  down. `fetch_la` now separates "no snapshot exists" (a real archive gap) from
  "the archive did not answer" (recorded in `warn_custom.SOURCE_UNREACHABLE`),
  and `warn_import.describe_state_drift` annotates the state instead of
  blaming it. **If a collapse message carries `[NOT site drift - ...]`, the
  scraper is fine and there is nothing here to fix.**
* `national_feeds` said `feed broke: economynext_lk: HTTP 202`. That feed
  serves valid RSS everywhere except the runner's address range.
  202/403/429/451/503 now classify as `unreachable` and read as "could not be
  READ from this network" on the health page; 404/410 and a 200 that is not RSS
  stay `broke`, because those are ours to fix. **Status stays `degraded` in
  both cases** - an unreadable source is never reported as working.
* **And a correct label is not a fixed source.** `economynext_lk` was dropped
  from `national_feeds` on 2026-08-18, because the measurement said the direct
  feed was a SECOND route to a publisher we already read: the live Sri Lanka
  market sweep returns economynext.com items under its own committed queries
  (4 of 241 across the en/si/ta editions), and the direct feed had stored zero
  rows in 14 days. The publisher is now catalogue status `researched`, watched
  through its market sweep, and no coverage was lost.
  **When a feed answers a wall, this is the order to work through:** (1) other
  paths on the same host - probe, do not assume, and note that a path probed
  from a laptop proves nothing about the runner's range; (2) **is the content
  already arriving through a path we run?** Check GDELT's domain list and the
  country's Google News edition; if it is, the honest fix is `researched` and
  the direct feed goes; (3) another publisher in the same country; (4) only
  then, moving the job to a different address range, and say plainly that that
  is address-shopping around a soft block. **Never spoof a user agent to get
  past an access control aimed at automated clients**, and always read
  robots.txt before the first content request on a new host.
* Every failing feed is now named. `last_error` used to be one slot, so three
  blocked feeds reported one, and you could not tell an instance from a class.

**`Archive WARN sources to Wayback` went red with "zero snapshots"**
Ask which kind of zero it was; the run now tells you. `HELD: ... the Internet
Archive is not answering this runner at all` is a third-party outage, exits 0,
and next week's sweep re-attempts every document (`/save/` is idempotent, so
nothing is lost). `ERROR: zero snapshots ... while the Internet Archive IS
answering` is a defect in `archive_sources.py` - check the URL list, the
`/save/` contract and the UA - and still exits 1. Do not answer a HELD by
re-running it in a loop; the bound that catches a long outage is
`data_integrity.archive_recheck_cadence`, not this job.

**Do NOT** answer a zero by lowering an expectation or by marking the source
soft-degraded. And do not add a source to `zero_is_outage` unless a zero is
genuinely impossible for it: a bankruptcy watchlist that found nothing this week
found nothing, and a false alarm costs more trust than a missed one costs data.

**A WARN state COLLAPSED against its own history**
The health page shows `warn_custom_legacy` degraded with
`Custom WARN state(s) collapsed vs their own history`, naming states as
`OH=61 (floor 787)`.

**What it means.** That state's scraper still answered — it just answered with
a fraction of the state. This is the failure a `== 0` tripwire cannot see, and
it is the common one: on 2026-08-13 Ohio's JFS pages became unreachable to the
scraper and `fetch_oh()` fell through to a single fallback CSV, returning 61 of
787 notices with every guard green.

**Do this, in order.**
1. **Open the state's page in a browser first.** A government site that 404s to
   an automated probe and 200s to a browser is a soft bot-block, not a dead
   page — Ohio does exactly this. `curl` and a hand-probe will lie to you.
   Compare with the scraper's own UA:
   ```bash
   python3 -c "import urllib.request as u;print(u.urlopen(u.Request('<URL>',headers={'User-Agent':'Mozilla/5.0'})).status)"
   ```
2. **Run the one scraper** and count what it returns:
   ```bash
   cd railway && python3 -c "from sources.warn_custom import fetch_oh; print(len(fetch_oh()))"
   ```
3. **Fix the scraper**, not the floor. If the agency moved its pages, repoint
   the module's `_XX_WARN_BASE`, and check whether
   `sources/warn.py::STATE_WARN_URL` needs the same move — that map is
   generated into the plugin's `warn-state-urls.php` and published as the
   "State WARN list" link beside every row, so a stale entry there is a **404
   shipped to readers**, not just an ingest problem. After editing it run
   `python generate_warn_urls.py` (a parity test enforces this).
4. **Only then consider the floor.** `railway/warn_state_baselines.json`
   ratchets UP only and never lowers itself, by design — a floor that relaxes
   toward a collapse is the self-widening clock that let the headline guards
   erase an open incident by waiting. If the state's archive genuinely shrank
   (the agency dropped old years), lower that state's number **in a reviewed
   commit that says why**. Never lower one to silence an alert you have not
   explained.

**A first run says the floors are UNKNOWN.** `no per-state floors yet — partial
collapse is UNDETECTABLE this run` means the ledger has not been seeded for
that tier. That is UNKNOWN, not a pass; the next full sweep seeds it.

**There are THREE tiers, and each has its own floors:** `generic` (the open
warn-scraper states), `legacy_custom` (`warn_custom.CUSTOM_STATES`) and
`new_custom` (`warn_new_states.NEW_CUSTOM_STATES` — MS/WV/NM/WA/KS/AL). The
third tier had no floors at all until 2026-08-13: its only tripwire was a hard
zero, so a state there could lose 90% of its archive and `warn_custom_states`
would still report ok. If you add a tier, give it floors in the same commit —
an unfloored tier is indistinguishable from a healthy one on the health page.

**The ratchet skips the drifted state, not the tier.** Do not "simplify" it back
to `if not drift: ratchet(...)`. That gate is why the ledger sat empty: one
permanently broken state (Idaho's landing page today) withheld the floor from
every healthy state in its tier, forever, and a tier with no floors detects
nothing but a hard zero. A collapsed state must teach nothing; its healthy
siblings must still record.

**Seeding by hand is allowed, and only in one direction.** A floor seeded LOW is
harmless — the ratchet raises it on the next healthy run. A floor seeded HIGH
cries wolf on every run until someone edits it. So seed from counts you actually
measured, never from an estimate, and never from a run you have not eyeballed.

**Rolling-window states are EXEMPT from the ratchet (AZ, DE, ME, VT).** Their
portals publish a rolling window, not an archive — AZ read 307, 299, 58, 76 on
four consecutive days (TECHLOG 2026-08-14) — so a high-water floor there is a
false alarm the mechanism manufactures itself. `ROLLING_WINDOW_STATES` in
`railway/warn_import.py` is never ratcheted AND is dropped on ledger load, so
do not hand-seed them into `warn_state_baselines.json`; the entry is dead on
read. They are watched by hard-zero detection behind the peer gate. If one
needs a partial-collapse floor, set it deliberately via `WARN_GENERIC_BASELINE`
— that path is honoured because it is a human judgment, not the ratchet. If a
state's portal changes publishing model (rolling ↔ archive), move it in or out
of `ROLLING_WINDOW_STATES` in a reviewed commit that cites measured counts.

**A job is DEFERRING (and what three in a row means)**
`ops_status.py` section `[4d]` listed a job as deferred, or a workflow run
printed `DEFERRED: <job> could not reach the host`.

> **FIRST: is the job called `test-job`, and did you read it off a run
> ANNOTATION rather than off `[4d]`?** Then nothing is deferring.
> `test-job` is the fixture name in `railway/tests/test_host_call_deferral.py`,
> and until 2026-08-14 those PASSING tests printed their subject's `::error::`
> lines, which GitHub turns into red annotations on the `Tests` run. A session
> spent a night hunting the three items the host had refused; the "three" was
> the fixture body `{"ok": false, "failed": 3}`. `[4d]` and
> `railway/deferral_ledger.json` are the only sources of truth for what is
> deferred. If an annotation like that appears again, the leak is the defect —
> see `railway/tests/test_no_annotation_leaks.py`.

**What it means.** The job never got an answer from the WordPress host — a
transport error, or a transient status (502/503/504 and friends) that survived
every in-run retry. Nothing was read and nothing was written. The run exits 0
because a host that never answered is not a job that failed: `/alert` is a route
on that same host, so a red run here fires an alerter that cannot deliver, which
is how one six-minute Bluehost window on 2026-07-31 manufactured red runs in the
sibling tracker and four failed alerts on top of them.

**It is not a pass either.** That is what section `[4d]` is for. The deferral is
counted in `railway/deferral_ledger.json` (committed, because state about the
host cannot live on the host), and the count is per job and consecutive.

| What you see | What to do |
|---|---|
| One job, `x1` | Nothing. Check `[1]` in the same run — if the live tracker was unreachable too, the host had a bad few minutes and the next scheduled run picks it up. |
| Several jobs, `x1`, same window | A host outage. The sibling repo's `host-watch.yml` opens one issue on a sustained one. Still nothing to do here. |
| One job, `x3` or more | **A human is needed.** The run went red on the third and mailed you. |

**Three in a row is not an outage.** These jobs run daily, so `x3` means the
host was reachable by every other job for three days and this one still never
got an answer. Look for a cause that is specific to this job, in this order:

1. **Is the route still there?** `curl -sS -o /dev/null -w '%{http_code}\n'` the
   URL in the workflow. A 404 would be a FAILURE, not a deferral, so a 404 in
   your hand means the URL never resolved at all in the run — check the host
   part of it, and whether egress from the runner is the actual problem.
2. **Is it a timeout rather than an outage?** A job whose response grew past
   `--timeout` (default 90s) defers forever while every other job is fine. Raise
   the timeout in the workflow, or bound the response (`per_page`, `detail=`).
3. **Is the host rate-limiting or ModSecurity-blocking this specific call?**
   Reproduce with the exact `User-Agent` (`AiLayoffTracker/1.0 (+…)`), which
   `host_call.py` always sends.

**Once fixed**, just let it run — the next successful call clears the streak and
commits the resolution. To clear it by hand:
`python3 railway/deferral_ledger.py record --job <job> --state success`.
`python3 railway/deferral_ledger.py status` prints the same thing `[4d]` does,
and exits 2 when something has hit three.

**What a deferral never covers.** A real answer from the host is still a red run
on the FIRST occurrence: a wrong key (401/403), a missing route (404), any
non-transient status, and a 2xx body that reports its own failed batch. None of
those gets better by waiting, and softening them was never the point.

**A job says JSONDecodeError from the host: it was challenged; whitelist the IP.**
A run died with `requests.exceptions.JSONDecodeError: Expecting value: line 1
column 1 (char 0)` from a `/wp-json/layoffs/v1/` route, or `[4d]` lists a job
as **CHALLENGED**, or a run printed `DEFERRED: <job> ... challenged:`.

**What it means.** The host is UP. The runner's request never reached WordPress:
ChemiCloud's Imunify360 bot protection answered in its place, in one of three
shapes. An HTML interstitial titled "One moment, please..." with a 5-second JS
reload, served with a 2xx (this is the one that used to reach `.json()` and
die saying "JSON"). A text/plain 403 reading "Access denied by Imunify360
bot-protection. IPs used for automation should be whitelisted". Or an edge page
whose whole body is `error code: 504`. Measured 2026-09-13 16:09 UTC from
`archive-backfill.yml` on a GitHub-hosted runner while this Mac got 200 JSON
from the same route in the same minute; a deploy's verification step had met
the 403 shape earlier that day.

**Since 2026-09-13** `http_retry.challenge_reason` detects all three by body
content (never by status alone, the interstitial is a 2xx) before any parse,
and `host_call` raises `HostChallenged`. It DEFERS (exit 0, counted in
`railway/deferral_ledger.json` with a reason starting `challenged:`) because
it is not an outage and not a defect in the job, and a red run every morning
from the same blocked IP is alarm fatigue. It is not an ordinary deferral
either: `[4d]` prints CHALLENGED and ops_status exits 2 on the FIRST one,
because waiting does not whitelist an IP. The third in a row still goes red
and mails, as for any deferral.

**What to do.** GitHub-hosted runners come from a large, rotating IP range, so
"whitelist the runner" is not one address:

1. Open a ChemiCloud ticket asking for the caller to be whitelisted in
   Imunify360 (they can whitelist by User-Agent `AiLayoffTracker/1.0` or by
   IP), or add the IP in cPanel > Imunify360 > Proactive Defense / Whitelist
   if that panel is exposed to the account.
2. Better: run the job from a FIXED IP and whitelist that one. The owner's
   VPS at `173.249.57.163` exists for this. Point the workflow at a
   self-hosted runner on it (`runs-on:` via the `CI_RUNNER` variable pattern)
   and whitelist that address once.
3. Do NOT answer this by widening `TRANSIENT`, by retrying harder, or by
   parsing the interstitial's cookie: a challenge that is passed by automation
   is a challenge the host will tighten, and this Mac's IP was blocked for
   hours in July for exactly that kind of walk.

**Once whitelisted**, let it run: the next successful call clears the streak.
A `JSONDecodeError` that survives whitelisting, with no challenge marker in the
body, is OUR bug (a route returning garbage) and is deliberately not caught by
this path.

**Converting another workflow to defer** is per job and is not automatic. The
bar is: re-running it tomorrow must be equivalent to running it today. The first
two cleared it for different reasons — `reconcile-supersets` is a clean-slate
recompute (resets every mark, then re-marks), and `announcement-lifecycle-review`
writes nothing at all. A job that appends, advances a cursor, or spends money on
work it would have to redo does NOT clear it, and should keep failing loudly.

**The Python workers (converted 2026-08-12).** Those two shell out to
`host_call.py` per call. The enrichment and backfill workers make many calls
interleaved with model work, so they use the SAME machinery as a library:
`host_call.get_json` / `post_json` raise `host_call.Deferred` when the host
never answered and raise loudly on a settled refusal, and `host_call.defer()` /
`clear()` do the identical ledger bookkeeping. Their workflows each end with the
`commit-deferral-ledger` step, and `railway/tests/test_job_deferrals.py` asserts
that pairing — a worker that records a deferral into a ledger nobody commits is
the silently green job this whole mechanism exists to prevent.

| Job | Defers when | Stays loud when |
|---|---|---|
| `enrich-roles`, `enrich-context`, `reclassify-legacy-ai` | any host call in the run never answered | anything else; the queue is server-side and nothing is marked until the closing POST |
| `claims-import` | `/claims-ingest` never answered | the endpoint refuses; FRED being empty is a separate, older fail-soft |
| `employer-domicile-backfill` | any call never answered | `/enrich-context` is a blank-fields-only idempotent fill, so a partial batch is not a state |
| `survey-reconcile` | any call never answered | each record is an upsert keyed by reference month |
| `archive-backfill`, `canonical-event-migrate` | the host never answered **before the first batch landed** | after that it is the existing batch cap by another name: stop, say so, resume next run |
| `reason-backfill` | page one of the SCAN never answered | once `/edit` has written a chunk the run did real work; the rest is reported as `unwritten` |
| `erm-import` | **no** `/bulk` batch reached the host at all | some batches landed and some did not — a partly applied bulk import is exactly what the fail-loud rule protects |

Three left deliberately alone: `source_health` and `historical_news_sweep` were
already tolerant (each had re-derived its OWN copy of the transient set; both
now import `http_retry.TRANSIENT`, and a test forbids a third copy), and a
telemetry write never decides a job's outcome, so health notes retry but never
defer. The one exception is a `running` note published as a PRECONDITION — that
used to hard-raise, which made the health ledger's own availability a
precondition for the job; `source_health.require_running_note` now defers when
the host never answered and still raises when it refused the write.
**The month's budget is spent - what happens now**
`ops_status.py [2a]` shows month-to-date at or past the stop line, or a job log
carries `::warning::spend: the $7.00 monthly cap is spent`.

**What stops.** Paid model calls, and only those. `spend.month_gate()` returns
blocked, `paid_reads_enabled()` returns False, and every paid call site in the
repo routes through it: `extractor.py`'s six paid functions, `_get_client()`
itself, and the five scripts that build their own OpenAI client
(`ai_evidence_sweep`, `process_tips`, `source_verification_audit`,
`daily_classification_spotcheck`, `dedupe_llm`).

**What keeps running.** Everything that does not call a model, which is most of
what this tracker collects: WARN scrapers, SEC/EDGAR structured fields, ERM, the
seen-URL pre-check, all server-side dedup, every WordPress surface. A deferred
candidate writes no row, so its URL never enters the record, so the next run
pulls it again. **This costs depth for the rest of the month, never coverage.**

**Nothing goes red.** A budget stop is a decision, not a failure. Jobs exit 0
and record a TRUNCATED ledger entry (`complete: false` plus the reason), so the
stop is visible in `railway/spend_jobs.json` rather than looking like a quiet
day.

| What you see | What it means | What to do |
|---|---|---|
| `the $7.00 monthly cap is spent: $6.xx used` | MEASURED month-to-date at the 90% stop line | Nothing is broken. Either wait for the 1st (the balance job takes the new month-start snapshot and paid reads resume by themselves), or take the owner the cut-list in `[2a]` and change `MONTHLY_ALLOWANCE_USD` - **a budget change is the owner's call, never a session's**. If the owner does raise it: the key carries a **$20 PROVIDER limit**, and the policy cap must stay strictly under it. At parity our graceful degrade never fires and the provider hard-stops a run mid-call instead. Raise the provider limit first, then this |
| `month-to-date for 2026-08 is UNKNOWN (no-baseline...)` | No committed month-start for this key here | UNKNOWN, not a pass, and not a fault. The per-run ceiling is what is enforcing. Check the daily `openrouter-balance-check` workflow is green - it is the one job that commits `railway/spend_month.json` |
| `this run is TRUNCATED, not complete` | The run stopped at its per-run ceiling or its deadline | Expected under throttle. What it did not reach is **deferred, not decided** - do not read its counts as a full pass over the queue |
| A job spent past its ceiling in `[2a]` | The brake leaked | This is a defect, not a budget question. **First check WHICH ceiling the line names**: since 2026-08-14 each ledger entry carries `ceiling_usd`, the ceiling that run actually ran under, so a dispatch with an authorised `ALT_RUN_CEILING_USD` override is judged against its own number. A line ending "(its named ceiling; that run recorded none)" is an entry written before that field existed - read the run's own log before treating it as overshoot. **If it is real**: every paid call must go through `spend.metered_call()`, which checks the brake immediately before the request and meters immediately after. A job that overshoots by more than ONE call's cost has a call site outside it, or a `make_call` that loops or retries internally - that puts several charges behind one gate read, which is the once-per-item defect wearing a different hat. `tests/test_spend_brake_granularity.py` holds both halves |
| `[2a]` prints a **"not judged"** block | The run recorded no ceiling and its job has no named one, so nothing could be compared | **UNKNOWN, not an overshoot and not a pass** — do not treat it either way. It is deliberately not an ACTION item. `railway-cron` is the only job that has ever appeared here: it is absent from `JOB_RUN_CEILINGS_USD` on purpose (it keeps the global `RUN_CEILING_USD`), and until 2026-08-15 the Railway road dropped the recorded ceiling at both ends. **The Railway ledger entry travels through THREE hand-written field lists** — `record_job_run()` builds it, `db.php`'s `add_spend_run` whitelist stores it, `spend.harvest_railway_runs()` reads it back — and a field missing from either of the last two is dropped with no error anywhere. `tests/test_spend_ceiling_is_recorded.py` fails if they disagree. If this block names a job whose entries are all recent, that test should already be red; if it names only old entries, they age out of the 14d window on their own |

**A BACKFILL IS SLOWED, NOT STOPPED — and that is a different message.**
Since 2026-08-13 every paid job is either COMMITTED (staying current: collect,
WARN, SEC, GDELT, news, health, integrity) or DISCRETIONARY (catching up: the
`backfill_*` family, the enrichment sweeps, `ab-extraction-models`), listed in
`spend.COMMITTED_JOBS` / `spend.DISCRETIONARY_JOBS`.

| What you see | What it means | What to do |
|---|---|---|
| `'edgar-history-sweep' is THROTTLED to $0.06 of its $0.150 named ceiling (41% of normal)` | The month is lean. The rationer shared what is left across the discretionary jobs | **Nothing.** The sweep still runs, sweeps less, and resumes where it stopped. Do NOT raise the ceiling to "unblock" it - the throttle is the budget working |
| `'edgar-history-sweep' is SKIPPED this run. NO HEADROOM...` | The committed path's projection has claimed the whole remaining allowance | **Nothing is broken and the job exits 0.** Catch-up work waits for the 1st. If it is skipping every day and coverage matters more than the ceiling, that is a **priced decision for the owner**, not a session's edit |
| `the $X override for 'job' is CLAMPED to $Y` | A `run_ceiling_usd` dispatch input asked for more than the month has left | Expected. The override still works up to the headroom. Six unclamped dispatches are what cost $0.884 in 26 hours on 2026-08-12/13 |

**Do not answer a throttle by reclassifying a backfill as COMMITTED.** That
moves it in front of the collectors, which is the exact failure this split
exists to prevent. The lever is `MONTHLY_ALLOWANCE_USD`, and it is the owner's.

**Do not "fix" a budget stop by making the coverage smaller.** Costs and
coverage are the same dial here. Slowing a QUEUE-DRAINING job (industry-backfill,
reason-backfill, enrich-roles, enrich-context, reclassify-legacy-ai) only drains
a backlog slower and cannot miss anything. Slowing a DISCOVERY job
(supplemental-news, company-watchlist, distress-watchlist, ai-evidence-sweep,
news-catchup) is a real chance of noticing an event later or not at all. That
second trade is the owner's to make - `earned_skip()` refuses to make it
automatically, and so should you.

**A deploy is not reaching readers**
`ops_status.py` section `[1b]` said `FAIL`, or the deploy workflow's "Verify the
deploy has reached READERS" step went red. The symptom is that the site is
correct to anyone who checks it and wrong to everyone who reads it.

First, understand why every other check will disagree with this one. A reader
requests the bare URL, `https://asktherecruiter.com/blog/ai-layoff-tracker/`,
with no query string. That is the only key a shared cache holds an entry for.
Every check that appends `?cb=`, `?deploy_check=` or anything else is asking for
a key nothing has cached, so the **origin** answers it, every time, correctly.
Those checks confirm the plugin is installed. They say nothing about what is
being served.

1. **Look at the reader's surface, on purpose.**
   ```bash
   python3 railway/reader_freshness.py
   curl -s -D- -o /tmp/p.html \
     -A 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36' \
     'https://asktherecruiter.com/blog/ai-layoff-tracker/' \
     | grep -iE 'x-cache-status|cf-cache-status|age|cache-control'
   grep -o 'ver=[0-9.]*' /tmp/p.html | head -1
   ```
   Compare that `ver=` against `/wp-json/layoffs/v1/status`, which is
   deliberately no-store and therefore the origin's own answer.

   **And read the build stamp, which is the half a version number cannot tell
   you.** The page carries `<!-- alt-build ver=X build=Y -->`, emitted by
   `alt_template()` from a hash of the plugin's own files at render time, and
   `/status` reports the same hash for the bytes on disk now:
   ```bash
   grep -o 'alt-build ver=[0-9.]* build=[0-9a-f]*' /tmp/p.html
   curl -s -A 'AiLayoffTracker/1.0 (+https://asktherecruiter.com)' \
     'https://asktherecruiter.com/blog/wp-json/layoffs/v1/status'
   ```
   Same version, different build, is the **2.20.21 shape**: a page rendered
   while FTPS was still uploading, so the file carrying `ALT_VERSION` had landed
   and a template had not, and the page cache stored the result. That page is
   at the ORIGIN (WP Super Cache), which is the one layer a deploy can purge:
   bump the version and let `alt_flush_caches_on_deploy()` fire. Confirm with
   the `--resolve` command in step 2 before assuming which layer holds it.

2. **Establish which layer is stale.** There are three, and they fail
   differently:

   | Layer | Header it sets | Can a deploy purge it? |
   |---|---|---|
   | Cloudflare | `cf-cache-status` | No. There is no Cloudflare API token in this repo's secrets, on purpose. |
   | Railway proxy (fronts `/blog`) | `x-cache-status` | No. Different app, not this repo. |
   | ChemiCloud + WP Super Cache | none of the above | Yes, `alt_flush_caches_on_deploy()` |

   To see the origin alone, bypass the two you cannot purge:
   ```bash
   curl -s -k --resolve 'asktherecruiter.com:443:50.87.170.37' \
     -A 'Mozilla/5.0 ...' 'https://asktherecruiter.com/blog/ai-layoff-tracker/' \
     | grep -o 'ver=[0-9.]*' | head -1
   ```
   If the origin is correct and the reader's view is not, the fault is above the
   origin and **no PHP cache flush will reach it**. That was the whole of the
   2026-08-05 incident.

3. **The lifetime is the only lever we hold.** Because neither shared cache can
   be purged from here, how long a reader can be behind is set entirely by the
   page's own `Cache-Control`, in two places that must agree:
   `alt_public_page_cache_headers()` in `includes/shortcodes.php` and the page
   `<If>` block in `includes/htaccess.php` (Apache's block runs last and wins,
   so if they disagree the PHP one is decorative). `railway/tests/
   test_deploy_reaches_readers.py` pins them together.

4. **Do not add `stale-while-revalidate` back to the page.** It is latency
   optimisation paid for in staleness we cannot purge, and the windows of the
   two chained caches **add** rather than overlap. `stale-if-error` gives the
   outage protection people actually want from it and only applies when the
   origin is failing.

5. **Do not answer this by disabling caching.** The API edge cache was measured
   working (same URL twice: MISS then HIT) and is a real speed win on a shared
   host that 504s under load. The page and the API are tuned separately for that
   reason.

**A data-integrity check is failing (START HERE — this outranks a broken source)**
`ops_status.py` section [3] said `FAILING`, or a red `Live data-integrity check`
run, or an email subject beginning "WRONG NUMBER LIVE". **Do this before any
source-staleness item.** A stale collector means data we have not gathered yet; a
failing integrity check means the live tracker, the press page and the public API
are serving a **wrong number to readers right now**.

The invariants live in `railway/data_integrity.py` (`INVARIANTS`) and are shared
verbatim with `railway/tests/test_dedup_live.py` — one definition, so the guard
and the dashboard can never disagree. Each says a known duplicate event must
count **once**.

1. **See it.** `python3 railway/data_integrity.py` — prints each check, the
   observed number, its bound and what a breach means. No keys, no deps.
2. **Do not "fix" the bound.** The bounds are tripwires set just above a value a
   specific double-counting bug produces. Raising one to whatever the site
   currently says silences the alarm and keeps the wrong number. If you believe a
   bound is genuinely wrong, that is a deliberate, documented change with the
   reasoning written into the `Invariant`.
3. **Find which dedup pass broke.** The `regression` string on the failing
   invariant names it: news-vs-news exact-count, news-vs-WARN superset, or
   within-WARN revision. All three live in `alt_reconcile_supersets()` in
   `wordpress-plugin/ai-layoff-tracker/includes/db.php`.
4. **Inspect what the reconciler sees.** Dispatch `reconcile-supersets.yml` with
   `dry_run` + `detail=1` (and `probe=<employer>` to dump the rows it loads for
   one company). Compare `jobs_before` / `jobs_excluded` / `jobs_after`; a
   non-zero `changes` on a quiet day is drift.
5. **Fix, deploy, re-verify live.** Bump `Version:` + `ALT_VERSION`, push, wait
   for the deploy run matching your SHA, then re-run step 1. Do not trust a green
   tick — the data can regress with no commit at all (that is how the 2026-07-30
   Spirit defect appeared: a running all-time WARN sum crossed a threshold).
6. **If it says UNKNOWN, not FAILING**, nothing was verified — that is not a
   pass. Re-run somewhere with network access to `asktherecruiter.com`.

**Closing a headline incident (the only way a movement FAIL ends)**

A FAILING `headline_movement` slice opens a sticky incident in
`railway/headline_incidents.json`, and from then on that slice reports FAIL
because the incident is open — not because today's arithmetic still says so.
That is deliberate. Every input the movement formula uses drifts in the
forgiving direction while an incident sits: `floor = move_floor * span` grows
with the elapsed span, `allowance = |Δentries| * base_mean * mean_factor` grows
with every later arrival however unrelated, and a baseline pinned past
`MAX_BASELINE_AGE_DAYS` used to age into a recordable UNKNOWN. Together those
gave the open US incident a scheduled self-erase on **2026-08-22** with no human
in the loop. Now: time does not close an incident, later rows do not close an
incident, a stale baseline does not close an incident, and neither does deleting
the ledger (an unreadable ledger is UNKNOWN-and-suppressed, never a pass).

See what is open: `python3 railway/data_integrity.py --incidents`.

Close it only once you can name the cause and the rows:

```bash
python3 railway/data_integrity.py --close-incident us_all_time --reviewed-by "<who>" --reason "<what you found, at least 40 characters of finding>" --rows "4411,4412" --replacement-jobs 6975000 --replacement-entries 43359
```

All five are required and the command writes nothing if any is missing. The row
IDs are the real bar: if you cannot name the rows the move was made of, the
cause has not been found and the incident is not resolved. The replacement
baseline is the figure **you assert is correct**, typed out — adopting whatever
the live API answers at closing time is the same laundering with a person
standing next to it. On success, commit BOTH `railway/headline_incidents.json`
and `railway/headline_baseline.json`; the guard is armed against your figure
from the next run.

**`headline_containment` says UNJUDGED — the pair is not one observation**

The detail reads "the two baselines come from DIFFERENT recorder runs" (or
"carries no recorder-run stamp"). That is UNKNOWN, not a pass and not a
breach: each baseline entry carries `recorded_in`, the recorder run that wrote
it, and the check subtracts two slices only when both stamps match. Anything
applied to the data between two runs — a signed-off correction is the measured
case — otherwise sits inside their difference and gets reported as a re-scoring
that never happened (2026-08-14: -53,476 jobs asserted every run while the US
slice had not moved a job).

**Do nothing.** It clears itself on the next `data-integrity.yml` run, which
records the whole containment group together under one stamp. If it does NOT
clear, something in the group is being held — read the recorder's notes
(`python3 railway/data_integrity.py --record-baseline` output, or the workflow log) for
`HELD WITH ITS PAIR`, find the member that cannot advance, and resolve that:
usually an open incident, closed the normal way above. Never hand-edit
`railway/headline_baseline.json`, and never re-add a skew tolerance — a window
cannot be sized for a human correction, which is the bound that failed.

**`recall_floor` is the one invariant that works the other way round.** Every
other check asks whether a published number is WRONG; this one asks whether a
number is MISSING, and it is the only one that reads a committed file rather
than the live API (re-measuring is ~60 requests, and ops_status is on the
critical path of every session's first command).

- **FAILING** means the tracker has LOST events an editor confirmed it held —
  the gold set is frozen, so this is never sampling noise. The detail names the
  events. Check the last `/bulk-purge`, the last `reconcile-supersets` run, and
  whether an employer was renamed (the match is a token-prefix on company name,
  so "Alector LLC" -> "Alector Inc" is fine but a rebrand is not). Fix the cause;
  do not lower `MATCHED_FLOOR`.
- **UNKNOWN** means the measurement is missing or older than 9 days, which means
  `recall-precision.yml` has stopped. Check that workflow before anything else,
  then `python3 railway/recall_goldset.py --write` and commit.
- **The 42% it reports is not a claim.** It is recall against ONE source family
  (US public companies filing 8-K Item 2.05 with an explicit count) over ONE
  twelve-month window at n=57, interval [30%, 55%]. Never quote it as "our
  recall", and never post it to `/benchmarks/recall` — that endpoint is reserved
  for a sample that has been through the three-reviewer chain in
  `docs/RECALL_BENCHMARK_PROTOCOL.md`, and this set has not.

**Which check failed, and what each one wants you to do**

The registry holds two kinds of check. The first four are **named-event
tripwires** (Coinbase, Spirit, Tyson, AT&T): steps 1-6 above are written for
those. The other three are **shape guards** — they know no event names and cover
the row that has not gone wrong yet. Their playbooks differ:

- **`headline_concentration` — one row is carrying a published number.**
  The detail names the row: share, job count, company and row id. Open that row
  and check it against its own source. Historically this shape has been a count
  misparse (RI 9,891 stored as 98,912), a state TEST notice (AT&T 78,788), or a
  projection filed as an event (Coal India 73,800 "by 2050"). If the row is
  WRONG: `apply-correction.yml` or `trash-rows.yml`, and disclose it in the
  corrections log. If the row is genuinely that big and genuinely correct, that
  is the one case for widening the bound — change `max_share` on that `Headline`
  with the reasoning in the code, and add the new live reading to
  `test_headline_guards.test_every_shipped_headline_has_headroom_over_its_live_reading`.
- **`headline_movement` — a published total moved and no row explains it.**
  The detail gives the before/after, the change in entry count, and what the
  rows that changed could have carried. Δentries near zero with jobs moving is
  the signal: something re-scored rows that were already published. Check, in
  this order, the last `reconcile-supersets` run (its `changes` count on a quiet
  day is drift), any `bulk-purge` / re-import, and `data-corrections`. The
  baseline is `railway/headline_baseline.json`; **do not hand-edit it to clear
  the alarm** — the recorder already refuses to advance a failing slice, because
  recording a bad number makes it tomorrow's normal.
  **If it reads "less than one ingest cycle", that is UNKNOWN, not a failure and
  not a pass.** The baseline is written once a day; a push-time run that lands
  part way through a cycle is comparing against a batch, not a day, and since
  2026-08-02 the check declines to render the plausibility verdict there (see
  `MIN_CYCLE_SPAN_DAYS`). The recorder refuses to advance over that reading too.
  Wait for the 17:30 UTC run, which spans a whole cycle and judges it in full.
  A headline of zero and a headline moving on Δentries == 0 still FAIL at any
  span, so the defect class this guard exists for is not affected.
- **`dedup_denominator_scoped` — the structural guard came off.**
  Offline and instant: it asserts that `alt_reconcile_supersets()` in db.php
  still cannot compute a sum of its own, that its denominator can only come from
  `alt_dedup_window()`, and that `alt_dedup_subset_verdict()` still throws when
  handed anything not window-scoped. A failure means someone reintroduced an
  inline share comparison or a local sum. That is the exact 2026-07-30 shape;
  restore the helpers rather than re-fixing the arithmetic.

**"Not watching yet" is not "fine".** If `ops_status` prints `NOT WATCHING YET`
or a check reads PENDING, the guard is armed in the code but has nothing to read:
either the deployed plugin predates the field (wait for a green Deploy run) or
the first baseline has not been written (`python3 railway/data_integrity.py
--record-baseline`, or wait for the 17:30 UTC job). Exit code 3, never 0.

**If a shape guard proves noisy in its first weeks:** raise its `move_floor` and
write down why, in the commit message and in TECHLOG. Do not delete the check and
do not fit the bound to whatever today's move happened to be. **And before you
touch a floor, check whether the noise is a bound problem at all**: the 2026-08-02
`headline_movement` noise was a TIMING problem (a push-time read taken inside a
five-hour backfill), and raising the floor would have bought quiet at every hour
of the day for a defect the floor was correctly sized to catch. `max_share` bounds
were measured against live readings; `move_floor` values were reasoned from the
failure modes, because until `headline_baseline.json` existed nothing had ever
recorded this site's day-over-day deltas.

**A data source broke — you got a "data source(s) need attention" email (START HERE)**
The weekly `health-digest` emails info@asktherecruiter.com when a collector goes
STALE (stopped reporting) or degraded (usually a scraper returning 0 because a
third-party site changed its layout). The email names the source and includes a
paste-ready instruction.

**First, rule out an environment egress block (30 seconds).** If you landed here
because `ops_status.py` said the live tracker / health endpoint is "UNREACHABLE",
check whether it printed `ENVIRONMENT BLOCK` / exited 3 — that means THIS cloud
environment's network policy denies `asktherecruiter.com` (a proxy 403/tunnel
CONNECT that never reaches the site). That is NOT a broken source and this
playbook does not apply; you can still deploy (see docs/CLOUD-SESSION.md). A real
source breakage is flagged as `STALE`/`DEGRADED` per-source (exit 2), or arrives
by the health-digest email. Only then continue below. To fix:
1. **Identify the collector.** Source id → file:
   - `warn_custom_states` / `warn_custom_legacy` → a state scraper in `railway/sources/warn_new_states.py` or `railway/sources/warn_custom.py` (the email/detail names the state code).
   - `warn_us` → `railway/sources/warn.py` (the open `warn-scraper` lib) + `railway/warn_import.py`.
   - `gdelt` → `railway/sources/gdelt.py`; `google_news` → `railway/sources/google_news.py`; `news_catchup` → `railway/news_catchup.py` (weekly; uses `sources/newsapi.py`, whose twice-daily `newsapi` collector identity is RETIRED); `edgar` → `railway/sources/edgar.py`; `eurofound_erm` → `railway/erm_import.py`.
   - `supplemental_news` → `railway/supplemental_news.py`; `company_watchlist` → `railway/company_watchlist.py`; distress/foreign → `railway/distress_watchlist.py` / `railway/foreign_filings_ingest.py`.
2. **Confirm the breakage.** Run that workflow with `dry_run=1` (Actions tab → the workflow → Run workflow) and read the log. A `0 notices`/`HTTP 4xx`/`::warning::` line confirms drift.
3. **Re-recon the site.** `curl` the state's official WARN URL (from the Sources page or `warn.py`/`warn_new_states.py`) and diff the HTML/PDF structure against what the parser expects (selectors, table columns, download links). State sites redesign a couple times a year — the fix is almost always updating the parse selectors or the fetch URL.
4. **Fix + verify.** Update the parser, `python3 -m py_compile` it, re-run `dry_run=1`, confirm sane company/count/date rows, then let the scheduled run post live. Dedup makes re-runs safe (WARN is hash-idempotent).
5. **If a state has genuinely gone dark** (site retired, data now confidential): move it to the gap-states list in `templates/page-sources.php` with an honest reason, and add its code to `_BENIGN_STATES` in `railway/health_digest.py` so it stops alerting.
Transient degradeds (`gdelt_historical` HTTP 429) self-retry and are excluded from the email (SOFT_DEGRADED) — no action needed.

**Page shows an old design / changes not visible**
1. It's almost always cache. Hard-refresh (Cmd+Shift+R). 2. Confirm what the server
sends: `curl -s "https://asktherecruiter.com/blog/ai-layoff-tracker/?cb=$RANDOM" | grep -o 'ver=[0-9.]*' | head`.
3. If server is stale, trip the flush URL above (works only if the version was bumped).
4. Autoptimize is NOT flushed on deploy (by design since v2.7.3 — content-hashed
filenames self-invalidate). If an AO asset looks stale, the version bump alone fixes it.

**Company directory page is missing or should not be indexed**
1. Unknown, pending or ambiguous `/company-layoffs/{slug}/` paths must return 404; do not add a freeform alias to make one resolve.
2. Confirm the reviewed registry row has the intended stable slug, canonical company key, display name and review status. A raw dedup key alone is not an identity decision.
3. Confirm every displayed canonical event retains at least one valid source URL. Approved records need two or more such events to index; otherwise use the reviewed `noindex` status.
4. A versioned deployment rebuilds the directory rewrite rule once after its template is present. Verify a known reviewed slug, an unknown slug (404), and the resulting robots directive after deploy.

**White screen / HTTP 500 anywhere**
A PHP fatal from the latest deploy. `git revert` the last plugin commit, push, trip flush.
Balance-check PHP before deploying (see CLAUDE.md); there is no staging environment.
If EVERY URL 500s (not just plugin pages), also suspect `/blog/.htaccess`: remove the
`# BEGIN AI Layoff Tracker` block over FTP (the plugin's writer canary-probes and
rolls back on its own, but a half-written file from an unrelated crash cannot).

**API returns stale numbers**
Micro-cache holds 5 min. Any write bumps `alt_data_ver`; manual bump: run the `cleanup`
workflow. Browser-side: check the Cloudflare cache rule's Browser TTL (must be
"Respect origin" — origin sends `max-age=300` on the API since the `.htaccess`
override; browsers may serve up to 5-min-old numbers by design).

**Duplicate Cache-Control returns (API/page sends `public, max-age=…` AND `no-cache, no-store…`)**
The former Bluehost Apache stack injected the no-store trio after PHP's headers on every PHP response;
the plugin overrides it with a marked block in the WP root `.htaccess` (managed by
`includes/htaccess.php`, self-healing on init, canary-probed, auto-rolls-back on 5xx).
1. Check state: option `alt_htaccess_state` (`status: verified|failed`, `reason: write|probe`).
2. Check the file: the `# BEGIN AI Layoff Tracker` block must exist in `/blog/.htaccess`
   (view over FTP). If the host or another plugin rewrote the file, the init hook
   restores the block within 12h; to force it now, delete transient `alt_htaccess_ok`
   and option `alt_htaccess_state`, then hit any page.
3. If `status: failed` with `reason: probe`, a write made the site 5xx and was rolled
   back — the block only re-attempts on the next `ALT_VERSION` bump. Investigate before
   bumping (Apache error log via cPanel).
4. Verify with GET, not HEAD: `curl -sS -D - -o /dev/null -A 'AiLayoffTracker/1.0 (+https://asktherecruiter.com)' ".../aggregate?cb=$RANDOM" | grep -i cache-control`
   must show exactly ONE header. `cf-cache-status` on HEAD always reads DYNAMIC
   (Cloudflare serves cached GETs only) — that alone is not a failure signal.
5. If the trio ever comes back at a layer `.htaccess` can't reach (front proxy),
   fallback: Cloudflare Response Header Transform Rule setting Cache-Control for
   `/blog/wp-json/layoffs/v1/*` (owner action, document in TECHLOG infra section).

**Charts empty / filters dead in the browser**
Check the three endpoints directly (`/facets`, `/aggregate`, `/query?per_page=1` with
`?cb=$RANDOM`). If they're fine it's front-end: browser console; JS is
`assets/layoffs.js` (single file, no build step). DataTables/Chart.js load from cdnjs —
a CDN block kills the table (status message says so).

**Table says "No layoffs match" but the API returns rows** (the v2.7.1 crash class)
A render-callback exception is swallowed by the ajax `.catch` and shown as a data
problem. Capture the real stack in the console before touching anything:
```js
var dt = jQuery('#alt-table').DataTable().settings()[0];
var orig = dt.ajax; dt.ajax = function(d, cb, s) {
  return orig(d, function(json){ try { cb(json); } catch(e) { console.error('RENDER CRASH', e); } }, s);
};
jQuery('#alt-table').DataTable().ajax.reload();
```

**Page loads but nothing boots — 0 API requests, table stuck "Loading…"**
The aggregated JS itself is dead. Find the `autoptimize_single_*.js` URL in the page
source and curl it: a 410/404 with `cf-cache-status: HIT` means Cloudflare cached a
missing-file response (24h `max-age`). Origin is usually fine (verify with an extra
`&cfbust=$RANDOM` param, which changes the CF cache key). **Recovery: bump ALT_VERSION
and deploy** — the new `?ver=` is a new CF cache key; never wait out the TTL. Root cause
was deleting AO caches on deploy — removed in v2.7.3, do not reintroduce.

**Import workflow red**
Read the run log. `batch N FAILED: 500` = transient host error → re-run without purge
(idempotent upsert fills gaps). `purge refused` = scrape came back too small — the guard
protecting the table; investigate the states, don't override. Repeated 401 = WP_API_KEY
rotated (wp-admin Tools page ↔ GitHub secret must match).

**A state stopped importing / "no output file for XX"**
Two collector families: `warn-scraper` states (upstream lib — check
https://github.com/biglocalnews/warn-scraper/issues , bump the pin in
`railway/requirements.txt`) and OUR custom collectors in
`railway/sources/warn_custom.py` for TX/FL/GA/OH/MI/CO/ID/LA (state sites change;
fix the collector — each has its endpoint documented inline; GA needs a fresh nonce
per run, CO discovers per-year Google Sheets, ID/LA parse text PDFs).
No-data states (2026-07, not bugs): HI + OK publish no usable counts; MO/NM publish
nothing; MA/MN/NC/NV need custom scrapers nobody has written yet.

**A published number is wrong**
1. Verify against the primary source link. 2. Fix the CAUSE first (parser/normalizer —
else the next import re-creates it). 3. Remove/correct data: single entries →
`trash-entries` workflow; systematic WARN issue → fix parser, then `warn-import` with
`states=all, purge=true`; normalization issue → `cleanup`. 4. **Disclose**: dated entry
in the site's corrections log (templates/page-tracker.php) + TECHLOG. Counts are part of
the dedup hash — corrected counts need the purge path, plain re-import duplicates.

**A model-confirmed merge was false (the row itself was deleted)**

Do not use ordinary `add`: `/merge-events` suppresses the removed row's exact
hash, and structured ERM/federal rows use source-specific hashes that the news
formula cannot reproduce.

1. Prove the events are distinct from primary evidence. For ERM, different
   Eurofound factsheet ids are different event identities. For `federal_rif`,
   each agency-effective-month is a separate observation.
2. Recover the exact removed row from the privacy-scanned backup or reconstruct
   it through its production importer. Preserve the original/source-specific
   `dedup_hash`, count, date, country, source URL, excerpt, editor pin and role
   state. Commit the evidence-only JSON under `railway/correction_specs/` so the
   correction can be reproduced without an Actions log.
3. Fix the candidate-generation cause and add the live pair as a red-first
   regression before restoring data.
4. Dispatch `Apply a signed-off correction` with `action=restore-merged`,
   `ids=0`, `fields=<the JSON array>`, and `apply=false`. The dry run must name
   every old id/hash and reconcile the worker total. Then rerun with
   `apply=true`. The endpoint refuses any hash not currently suppressed by a
   merge, inserts while suppression stays armed, then unsuppresses only after a
   successful read-back.
5. Record the returned new ids. Move any wrongly retained report URLs from the
   old keeper events to those restored ids with `action=move-sources`; never
   move a keeper's own primary citation.
6. Re-read every restored row and both events' `/sources`, run
   `data_integrity.py`, and reconcile the exact headline movement. A disclosed
   correction is evidence to investigate, not permission to advance a failing
   baseline.

**A row holds another event's source links (its facts are right, its evidence is wrong)**

The shape: `/query` shows a row whose `additional_sources` describe a different
event (a different count, usually much larger) than the row itself. Until
2.20.161 the same-company fuzzy merge attached any report within 30 days
whatever its count, so "Uber, 500, Chile" held thirteen reports of Uber's
global 3,300 (TECHLOG 2026-09-03). The row is correct; do not trash or edit it.

1. **Read the stored excerpts, not the domains.** `curl -s
   "$API/event/<row id>/sources?cb=$RANDOM"` returns every retained report
   with its excerpt. Classify each URL by what its excerpt says. A URL you
   cannot place stays where it is.
2. **Make sure the row the links belong to exists.** If the event was never
   stored (every one of its URLs is already a retained report, so the seen-URL
   pre-check will skip them forever), create it through the same dispatch with
   `action=add` and `fields=<entry JSON>`: it goes through `/add` and every
   guard on it, and the dry run prints the row and the headline before/after.
3. **Move the links, dry run first.** `Apply a signed-off correction` with
   `action=move-sources`, `ids=<the row the links leave>`,
   `fields={"to_id": <row they belong to>, "urls": [...]}`, `apply=false`.
   The dry run prints every report on both rows as MOVE or stay with its
   excerpt and refuses if a URL is not held. Then `apply=true`. The reason is
   appended verbatim to the public corrections log as
   `corrected (sources reattributed: N report link(s) moved from row A to row B)`.
4. **Re-read both rows** with a cache buster and check `data_integrity.py`:
   a new row moves the worldwide headline by its count, and `headline_movement`
   judges that on its own arithmetic. If it FAILS, that is the guard working:
   close the incident with `--close-incident` naming both row ids, never by
   editing a JSON.

**A label relabel was HELD (you got "N label relabel(s) HELD for review, not applied")**

The daily classification spot-check (`railway/daily_classification_spotcheck.py`,
run by `data-quality.yml` at 15:00 UTC) proposed a country or industry relabel,
its second pass agreed, and it **refused to apply it** because the row is at or
above `AUTO_APPLY_MAX_JOBS` (5,000) or because it moves a row off a guarded
country label like `Multiple countries`. **Nothing was written.** The same mail
lists the row id, the old and new label, the job count and the model's reason,
and the run summary in Actions says the same.

**Doing nothing is a legitimate outcome and is usually the right one.** This
mail exists because on 2026-08-08 that exact suggestion, applied unattended, put
92,000 jobs into the published US headline for four days (TECHLOG 2026-08-12;
`docs/US_HEADLINE_MOVEMENT_FORENSICS_2026_08.md` section 8). A model asked
whether "Citigroup" belongs under "Multiple countries" answers from the
company's nationality, not from where the jobs were cut.

To act on one:

1. **Read the row's own source**, not the model's reason. The mail names the
   company; `curl -s "$API/query?company=<name>&per_page=50"` gives the excerpt
   and `source_url` for it (`/query` filters by company, not by id). For an ERM row the
   excerpt states the country it was **imported** with, which is the fact that
   settles it (`railway/erm_provenance_check.py` reads exactly that).
2. **Only if the source disagrees with the stored label**, dispatch `Apply a
   signed-off correction` (`apply-correction.yml`) with `apply=false`, read the
   dry run, then `apply=true`. That dispatch **is** the human sign-off, and the
   reason you type is appended verbatim to the public corrections log, so write
   it as public copy.
3. **If you decide the stored label is right**, do nothing. `/alert` dedupes by
   the exact set of held ids, so you get one mail per distinct backlog and a
   `STILL FAILING` reminder once a fortnight, never one a day. It clears itself
   the first day the model stops proposing it.

The backlog is **recomputed from live rows every run**, not stored, so there is
no queue to drain and nothing is lost if a mail fails to send. That also means
an unread hold cannot rot into a stale to-do: if it stops being proposed, it
stops being raised.

**What a suggestion must be before it can be held at all** (since 2026-09-02,
`filter_flags()`; each gate's drops are counted and named in the run summary
under "Discarded N ... flag(s)"):

1. **In the vocabulary.** An industry suggestion must name one of the labels
   in `alt_industry_vocabulary()` (mirrored as `extractor.INDUSTRY_VOCABULARY`);
   a country suggestion must be a real country or "Multiple countries". The
   classifier never mints a label: "Banking", "Airline", "Public
   Administration" are discarded, not folded, because a synonym for the label
   a row already carries is not a mismatch. If the mail names a label you
   cannot find in the tracker's filter dropdown, that is this gate failing;
   do not add the label.
2. **Not a repeat.** The same (row, field, value) is listed once however many
   times the model returned it. On 2026-09-02 one row was mailed four times.
3. **Not a no-op.** The value the row already carries is not a change.
4. **A reason with something in it.** The stated reason must contain a word
   that is not the company's name (or its initials), not the current or
   proposed label (or a reader alias such as "USA" or "Swiss"), and not the
   ERM importer's own excerpt template. "The excerpt mentions 'Ministerul
   Administratiei si Internelor (Romania)', suggesting multiple countries" is
   discarded: it restates the row. This is a gate on the REASON, not a
   judgement on the row; a real mismatch with a lazy reason is re-proposed
   tomorrow, usually with a better one.

The confirmation pass is keyed by (row, field), so agreeing with a row's
country flag no longer confirms its industry flag as well.

**Do not answer a quiet spot-check by loosening any of these.** A run that
discards everything and holds nothing is a run that found nothing worth a
person's time, which is the common case. The 5,000-job bound and the guarded
worldwide labels are untouched by all four gates.

**An announced plan may have later executed / been filed**
1. Inspect the public `/announcement-lifecycle-candidates` queue. It is only a narrow, read-only lead: exact company/count/country plus a source-evidenced announcement date and a later record within 365 days.
2. Compare every retained source report for both events; confirm the scope, geography and timeline describe the same underlying cut.
3. Only then use the keyed `/merge-events` route with an editorial reason. Never merge from company name or an LLM suggestion alone. The merge keeps every source report.

**Announcement-survey reconciliation fails**
1. Do not change the tracker total to match the benchmark. The comparison is only valid for US-based employers,
   announced cuts, AI-primary cause and canonical events.
2. Open the uploaded `survey-reconciliation` artifact. Record the announcement-survey report URL, tracker query and
   variance in the monthly reconciliation log.
3. Re-run recent GDELT/news/IR overlapping windows, then classification/dedup audits. Missing, duplicate,
   date/count and definition differences must remain separately identifiable.
4. If the official announcement-survey site changes its markup, update `railway/survey_reconcile.py` with a regression
   fixture; do not replace it with a guessed hard-coded total.

**Quarterly report needs correction or rerun**
1. Do not overwrite a published report. Quarterly report ids are immutable so that journalists can reproduce what was published.
2. Check the public report JSON, its `dataset_revision`, source-health snapshot and the current `/quality-status` revision.
3. The report page automatically says when live data have changed since its snapshot. Correct underlying event data through the normal source-preserving correction path; do not alter historical report facts.
4. If a materially corrected replacement is necessary, create an explicitly versioned follow-up report and document its relationship to the original. Do not silently reuse the same quarter id.
5. The report JSON/CSV appendix is derived only from the stored immutable snapshot. If it differs from the page, treat that as a release defect; never regenerate an old appendix from the current live aggregate.

**Contact form not delivering**
Mails go via `wp_mail()` to info@asktherecruiter.com — confirm the mailbox exists in
the host. Form errors surface as `?alt_error=` codes (spam|rate|fields|mail|expired).
Spam getting through → tighten in `includes/contact.php` or add Cloudflare Turnstile
(needs owner-registered keys). Accepted risk (audit #2): math captcha & fill-time check
deter only dumb bots; the honeypot does the real work; rate limit is per-IP 3/hour.

**Site slow / traffic spike**
Per-request floor is ~1.2s WP bootstrap on shared hosting; origin ceiling ≈8 req/s.
Mitigations, in order: (1) Cloudflare cache rule serving the API from edge (check
`cf-cache-status: HIT` on `/aggregate`); (2) page HTML is already super-cached (~0.4s);
(3) if sustained, upgrade hosting — the plugin itself scales (indexed table, micro-cache).

**The coverage comparison is stale**
`ops_status.py` section `[6]` printed `STALE`, or `python3
railway/benchmark_freshness.py` exited 2.

**What it means.** The coverage figure against the independent national survey
is the number a journalist tests first, and it is the one figure in this system
whose other half cannot be automated: that half is competitor data and may not
enter the repo, a secret, a workflow log or any public page. So the comparison
is refreshed by hand in the local-only `scratchpad/bm-live.html`, and the only
thing a machine can watch is **how old it is**. A date is not a figure and names
nobody. That is the whole of what `[6]` checks, and it is deliberately a smaller
claim than "the coverage number is monitored".

Two things can put it in `STALE`:
- **The oldest comparator-side input is 15+ days old** (two missed Mondays of
  the local weekly claim check — one missed Monday only shows `DUE`). The
  *oldest* input governs, not the freshest: a weekly check that confirms one
  cell while a hand-maintained one sits untouched for a month has not refreshed
  the ratio, it has refreshed part of it.
- **A hand-written ratio claim predates the last denominator re-check.** This is
  the one that matters and it is why the section exists. On 2026-08-12 the
  weekly check had moved the denominator on 2026-08-10 while the paragraph
  carrying the headline percentage was still the one typed on 2026-07-27. The
  percentage was correct when written, was never recomputed, and was quoted for
  sixteen days. Nothing in the system could see it.

**Do this.**
1. Run `python3 railway/benchmark_freshness.py`. It prints the dates: which
   inputs are old, and which quoted claims stand on a superseded figure.
2. Open `scratchpad/bm-live.html` **locally**. Re-verify the flagged
   comparator-side inputs by hand against their own published sources.
3. **Recompute every percentage the check flagged, and restamp it with today's
   date.** A claim keeps its old stamp until someone recomputes it — do not
   restamp without recomputing, which converts a stale number into a stale
   number that looks fresh.
4. Re-run the check. Cells with no machine-readable claim page stay
   hand-maintained by design; they simply have to be re-entered on the cadence.

**Never** fix this by widening `COMPARATOR_STALE_DAYS`, and never move the
figures into the repo, a secret, or an Actions log to make them checkable. The
constraint is the owner's standing decision, reconfirmed 2026-08-12, and the
staleness signal is what was built *because of* it, not in spite of it.

## Something that is not a country is in the country column

**The symptom**: a country list (the digest's "Where the jobs were", the
tracker's country dropdown, `/facets`, a `/country-layoffs/` page) shows a
value that is not a country. Found 2026-08-18 with "North Carolina 1 job"
printed in the delivered digest, and again the same day as "Kentucky".

**First: is it the ROW or the render?** It is almost always the row. The
digest, the dropdown and the facet pages all read `top_countries` from
`/aggregate`, which is a plain `GROUP BY country`. Check:

```bash
UA="AiLayoffTracker/1.0 (+https://asktherecruiter.com)"
curl -s "https://asktherecruiter.com/blog/wp-json/layoffs/v1/facets?cb=$RANDOM" -A "$UA" \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['countries'])"
curl -s -G "https://asktherecruiter.com/blog/wp-json/layoffs/v1/query" \
  --data-urlencode "country=THE VALUE" --data-urlencode "cb=$RANDOM" -A "$UA" \
  | python3 -m json.tool | head -40
```

If `/facets` lists it, the column holds it and **it is the row**. Do not filter
it out at render: the digest would look right while the dropdown, the exports,
the facet pages and the public API kept serving it.

**Second: which path wrote it?** Look at `edited` on the row.

- `edited: true` means it came through `/edit`, which is the human correction
  path (`.github/workflows/edit-entries.yml`, `railway/apply_correction.py`).
  db.php:4233 is the only line in the plugin that sets the flag.
- `edited: false` means a collector or an enricher. Every WARN collector
  hard-codes `country => "United States"` (`sources/warn.py`,
  `sources/warn_custom.py`), `erm_import.py` sets a real country, and
  `/enrich-context` writes only `employer_country`. So an unedited bad value
  means a collector regressed and that is the thing to fix.

**Third: correct the row at source.** `country` is not in any dedup hash, so a
plain edit is enough - no `/bulk-purge`, no re-import (that rule is for job
counts).

```bash
gh workflow run edit-entries.yml \
  -f edits='[{"id": 134152, "fields": {"country": "United States"}}]' \
  -f reason='why, in one sentence, for the public corrections trail'
```

Then re-check `/facets` with a cache buster.

**Fourth: close the class, not the instance.** Every write path AND the country
filter normalise through `alt_normalize_country()` in `includes/api.php`, so a
guard there closes it everywhere at once and in both directions. US state names
are already folded there (2026-08-18); a new class of bad value goes in the
same place, with a test in `railway/tests/test_country_is_not_a_state.py`,
which executes the real function rather than grepping for it.

**Do not "complete" the state list with Georgia.** It is a sovereign country as
well as a US state, and in a column whose job is to name countries the country
is the more likely meaning. Puerto Rico and Guam are out for a different
reason: they are routinely counted as separate jurisdictions, so folding one
would be a judgement rather than a normalisation.


## How to ADD a new source (the pattern every collector follows)
Never write to the DB directly. Every source produces "raw entries" and hands
them to the shared pipeline, so it inherits dedup + entity-alias + country/
industry normalization + verbatim-count guard + AI-attribution + quote gate for
free. Steps:
1. **Write a collector** in `railway/` (or `railway/sources/`). Fetch with a
   browser-ish `User-Agent` and a `timeout=`. For each candidate build a raw
   dict with AT MINIMUM `raw_text` (the extractor reads ONLY this and returns
   None if empty — the #1 bug that made a whole source silently post nothing),
   plus `source_type`, `source_name`, `verification_level`, `source_url`.
   Mirror `sources/newsapi.py`'s dict shape exactly.
2. **Route through the guards**: `from extractor import extract_layoff_data`
   then `from wp_poster import post_to_wordpress`. `ex = extract_layoff_data(raw)`;
   if `ex`, `post_to_wordpress(ex)`. That's it — never assemble a row yourself.
   (WARN-style structured feeds that already have company/count/date skip the LLM
   and bulk-upsert via `/bulk`; see `warn_import.py`.)
3. **Ship it DORMANT** if it needs a key: read `os.environ.get("YOUR_KEY")` and
   return early when absent. Add diagnostic logging of the raw API status so the
   first `dry_run=1` reveals shape/auth problems (see `supplemental_news.py`).
4. **Report health**: call `report_source_health(name, "ok"|"degraded", posted, detail)`
   so it appears in the ledger and the weekly digest. Add a matching label in
   `assets/health.js` `meta{}` and, if it's a real public source, a row on
   `templates/page-sources.php`.
5. **Add a workflow** in `.github/workflows/` (copy `supplemental-news.yml`):
   pass the key + `OPENROUTER_API_KEY` + `WP_API_KEY` + `WP_SITE_URL`, set
   `PYTHONUNBUFFERED: '1'`, a `timeout-minutes`, and a `dry_run` input. Add a
   wall-clock deadline in the script if it does per-item news searches (they can
   exceed the job timeout — see `distress_watchlist.py`).
6. Document it: add a row to the workflow table + dormant-key table above, and a
   TECHLOG entry.

**Before proposing a publisher that a market sweep already covers, measure the
marginal value. This has been measured once and the answer was zero.**

`railway/data/source_catalogue.json` holds 335 `researched` publishers across
the 25 `local_news` markets, and "can we wire them?" is a reasonable-sounding
question that costs money and buys nothing. Measured first-hand on 2026-08-17
(full working in TECHLOG, same date):

- The 335 carry **no feed URL and no domain** — they are outlet name tokens.
  Connecting them starts with per-publisher discovery, 335 times.
- Only 130 of the 335 could be resolved to a real domain at all (from the
  sweep's own `<source url>`), and of the 128 unique hosts those resolve to,
  **47% exposed a usable feed**; 5% refused us on robots.txt, and the rest
  served HTML at the feed path, 403'd or 404'd.
- Across **2,586 items from 57 of those publishers' own feeds in 20 countries**,
  the number of layoff-relevant stories the country's own sweep had missed was
  **zero**. Ten items passed the free gate and all ten were false positives.
- The ledger already said the same: in one run the 25 market sweeps stored 14
  rows and the 15 wired direct national feeds stored 0 — and those 15 exist only
  for countries where the sweep does NOT work.

So a direct feed is worth building when a market sweep for that country
**does not work or does not exist** (that is what `national_feeds` and
`regional_feeds` are for), and is worth nothing when one already runs. The rule
those two modules already state — **one publisher per country, no aggregators**
— is not a stylistic preference; five of the catalogue's existing refusals are
working feeds declined under it. If you want to revisit this, re-run the
measurement rather than the argument.

## How to FINE-TUNE (env knobs, no code change)
- **Extraction quality**: the AI rubric + guards live in `railway/extractor.py`
  (`_count_in_text` verbatim guard, the timeline/subset prompt). AI precision is
  measured weekly by `recall-precision` (AI-attribution quote-rate); `reclassify-
  legacy-ai` (bump `batch`) downgrades vague legacy AI tags.
- **Coverage breadth**: GDELT segment rotation is `SEGMENT_TERMS` in
  `sources/gdelt.py` (`GDELT_SEGMENT_QUERIES` per run); European sweep toggles
  with `GDELT_EURO_SWEEP`. Watchlist size/window: `WATCHLIST_BATCH`,
  `WATCHLIST_DAYS_BACK`; auto-grow with `WATCHLIST_INDEX_URLS`.
- **Dormant-source limits**: `DISTRESS_MAX`/`DISTRESS_DEADLINE_SECONDS`,
  `FOREIGN_MAX`, `RECLASSIFY_BATCH`, `RP_PRECISION_SAMPLE`.
- **Alert sensitivity**: `railway/health_digest.py` — `MAX_AGE_DAYS` (per-source
  staleness window), `SOFT_DEGRADED` (transient sources that don't email),
  `_BENIGN_STATES` (no-register states that shouldn't alert).
- **Country filter meaning**: `country_basis=any` (table/exports, employer-HQ
  inclusive) vs strict job-location (headline stats). Set in `assets/layoffs.js`.

## US federal RIFs: what the number means, and why it is small

`federal_rif` publishes exactly one thing: separations OPM has coded
`separation_category_code == 'SH'`, **REDUCTION IN FORCE (RIF)** — the executed
statutory procedure. It is a documented floor, not an estimate of federal job
loss, and it will always look small next to a survey-based tracker's federal
figure. That is a definition difference, not a coverage gap. Measured from the
2026-06 OPM file set, effective-year 2025:

| OPM category | 2025 separations | in `federal_rif`? |
|---|---:|---|
| `SH` REDUCTION IN FORCE (RIF) | **10,739** | **yes** |
| `drp_indicator = 'Y'` Deferred Resignation Program | 138,074 | no |
| `SE` RETIREMENT - EARLY OUT (VERA/VSIP) | 27,638 | no |
| `SJ` TERMINATION (expired appt/other, incl. probationary) | 37,970 | no |

Effective-year 2026 (Jan–Jun, all OPM has published as of the 2026-06 file):
**164** RIF separations, of which 125 sit in agency-months at or above the
`FEDERAL_RIF_MIN` floor of 5.

**Do not widen this to close a gap.** Deferred resignations are voluntary
separation agreements, early-outs are incentivised retirements, and most
expired-appointment terminations are ordinary term endings. Folding any of them
in moves the headline by two orders of magnitude on a definition change alone.
Announced-but-not-executed federal cuts and the deferred-resignation waves reach
the tracker through the **news** pipeline, where each carries a named report.
To see the size of that decision without making it:
`python sources/federal_layoffs.py --drp-dryrun` (prints only, posts nothing).
Arming DRP is an owner decision and needs its OWN `source_type`, never this one.

**How the OPM files work** (this was wrong in the code until 2026-08-16): each
file is the batch of personnel actions *reported* in that month — its own month's
bulk plus a long tail of late-reported earlier months. Files are INCREMENTAL, so
an effective month's true total is the SUM of its slices across every reporting
file. The collector previously read only the newest file, saw the trickles and
never the bulk, and published effective-year 2025 as 47 separations.

Consequences that constrain any future change:
- The run must read the **whole window** (`FEDERAL_RIF_SINCE`, default `2024-01`)
  and recompute every agency-month. `/bulk` field-updates on hash match, so a
  partial sum would **overwrite a correct larger count with a short one**. A file
  it cannot read raises `FederalRifIncomplete` and the run posts nothing.
- Effective months **before** the window start are only partially covered by the
  files inside it, so they are dropped rather than published short.
- Backfill by dispatching the workflow with `since = 2005-01` (all 258 files,
  ~200MB, free). The collector's own date guard drops anything before 2015.

**Knobs:** `FEDERAL_RIF_MIN` (default 5, drops trivial agency-months),
`FEDERAL_RIF_SINCE` (default 2024-01). Staleness ceiling is 35 days in both
`ops_status.py` and `health_digest.py`, matching the 6th-of-the-month cadence.
No paid model call happens anywhere in this path; the only cost is bandwidth.

## How to ENHANCE (bigger moves + their honest ceilings)
- **US WARN**: 48 states + DC already scraped; AR/NH/WY have no public register.
  This lever is maxed.
- **Europe**: per-company data is Eurofound ERM (running) + multilingual news;
  NL/FR/DE publish NO public per-company register (confidential) — not buildable.
- **Benchmark refresh** (survey baselines in the private `gen.py`/`bm-live.html`):
  MUST stay local — competitor names/numbers may never enter the public repo or
  GitHub logs (standalone-brand rule; competitor URLs go in `BENCHMARK_FEED_URLS`
  secret only). A cloud cron would leak them.
- **New-source discovery**: event-gap discovery is automatable (`tracker-diff`,
  needs `BENCHMARK_FEED_URLS`); discovering brand-new source *types* is a human
  judgment call, not a cron.
- **Autonomy ceiling**: ~99%. The irreducible human sliver = repairing a scraper
  when a third-party site redesigns (now auto-detected + emailed), refreshing the
  private benchmark, and novel-source judgment. Do not claim "100% automated".

## Declare a programme total (reviewer-declared superset membership)

**When.** Several rows are all real and all correctly sourced, and they are ONE
programme announced in stages or restated upward (1,800, then 5,800, then
9,000). Trashing the earlier rows would be a different public record. The
ruling is "members": count the programme once at its latest announced size and
keep every announcement as its own row with its own receipt. Two independent
reviewers first; only a disagreement goes to the owner.

**How.** `apply-correction.yml`, the same dry-run-then-apply door as every
other correction:

| input | value |
|---|---|
| `action` | `superset` |
| `ids` | the MEMBER row ids, comma-separated |
| `fields` | `{"primary": <row id of the programme total>, "reviewer": "..."}` |
| `verify_company` | REQUIRED. A `q=` filter under which every id, members and primary, must be visible. It is the guard against a mistyped id. |
| `reason` | the ruling, in plain words. Recorded in the store and the public corrections log. |
| `apply` | leave false, read the log, then run again with true |

1. Dry run. The tool asks the server with `apply=0`; the server judges. Read
   `declared`, `rejected` and `jobs_moved`. One rejected member refuses the
   whole call, because half a ruling is a state nobody ruled on.
2. **`company keys differ`** means member and primary do not share an
   `alt_company_key()`. Check it is not a typo. If the rows really are one
   employer spelled two ways, add `"allow_key_mismatch": true` to `fields` for
   THOSE members only; the override is recorded on the declaration.
3. Apply. The members are marked at once; dispatch `reconcile-supersets.yml`
   with `apply=1`, `detail=1` and read its `declared` block: `applied` must list
   every member and `released` must be empty.
4. Verify: `/aggregate` worldwide drops by exactly the members' job sum, and
   `totals.entries` by the number of members (members leave `totals` and enter
   `excluded`; the rows still list and still render). `python3
   railway/data_integrity.py` must show `declared_supersets_reflected` PASS.
5. A headline that moves opens a `headline_movement` incident. Record the
   arithmetic and the row ids in TECHLOG and close it with `--close-incident`.

**Withdraw:** the same call with `"remove": true` in `fields`.

**`declared_supersets_reflected` is FAILING.** A stored declaration is not on
the live rows. `GET /declared-supersets` names it. A missing primary (someone
trashed the programme row) RELEASES its members, so they count again:
re-declare them against the surviving total or withdraw them. A present
primary with an unmarked member means the reconciler did not re-apply: check
that `includes/declared-supersets.php` landed on the host (a half-uploaded
deploy reconciles the old way, by design) and re-run the reconcile. Never set
`superset_of` by hand; the next clean slate erases it.

## Quarterly source-verification audit (the accuracy claim)

What it produces: the number we publish in the FAQ ("How do you check your own
accuracy?"). Run it fresh every quarter, never reuse a seed.

1. Pull the pool from the public `/query` API and draw a **stratified random**
   sample (30 rows/year x warn/news/erm/8K; oversample 8-K, there are few).
   Record the seed. A fresh-model auditor is worth it: it has no memory of why
   a row was built the way it was, which is the whole point.
2. The auditor OPENS every row's `source_url` and grades company + count + date
   against what the page actually says. Verdicts: PASS, WRONG-NUMBER,
   WRONG-DATE, WRONG-COMPANY, DEAD-LINK, REGISTER-LEVEL (the register rolled
   over and no longer exposes the row - an access limitation, NOT a data
   error, report it separately), UNVERIFIABLE.
3. **Re-verify every proposed numeric change YOURSELF before applying it.**
   This is not ceremony. In audit #1 the auditor graded Dow 3,700 as WRONG
   because the cited article headlines 4,500; the row was right (3,700 is the
   net-new portion, the other 800 is a separate retained row, and Eurofound
   records the event as "3,700 - 4,500"). Applying that "fix" would have
   double-counted 800 jobs. **A deliberately reconciled net-new row always
   looks wrong to an auditor reading only the headline figure** - so read the
   row's excerpt for a reconciliation note, and check whether the difference is
   already retained as its own row, before you believe the finding.
4. Apply what survives via the dispatch-only corrections path (dry run first):

```bash
gh workflow run apply-correction.yml -f ids=70289 -f action=trash -f reason="audit #N: <why>" -f verify_company=Starbucks -f apply=false
```

   `trash` when the source supports no count at all; `edit` when a field is
   wrong. Both suppress the original hash so the nightly re-scrape cannot
   resurrect the row, and both append to the PUBLIC corrections log
   automatically. Re-run with `apply=true` once the dry run shows the right row.
5. **Also run `python3 railway/erm_provenance_check.py`** (read-only, keyless).
   It reads the country each ERM row was IMPORTED with back out of its own
   excerpt and reports every row that no longer agrees, which is how three
   already-published Eurofound rows were caught silently re-scored to "United
   States" on 2026-08-11 (docs/US_HEADLINE_MOVEMENT_FORENSICS_2026_08.md
   section 8). A sample audit cannot find this class; it is 3 rows in 19,494.
   Unreadable excerpts are reported as UNCHECKED, never as clean.
6. Update the published accuracy figure in the FAQ and log the audit in
   TECHLOG under "## Audits". Report register-level rows separately from real
   errors, and say what you could NOT verify.

## A published row looks wrong: two-model adjudication

The owner's standing rule (2026-09-11): a correction that would once have
waited for his sign-off is put to two independent AI referees through the
tracker's own machinery, applied only when both agree, and he hears about it
only when they disagree. Never edit live data by hand and never wait on him.

```bash
cd railway
ALT_RUN_CEILING_USD=0.05 railway run -- ../.venv/bin/python adjudicate_row.py \
    --id 179276 --company Amazon            # dry run: both verdicts, nothing written
ALT_RUN_CEILING_USD=0.05 railway run -- ../.venv/bin/python adjudicate_row.py \
    --id 179276 --company Amazon --apply    # applies ONLY on agreement
```

What it does: reads the row from the public `/query`, reads the cited page
(the archived copy first), asks `anthropic/claude-sonnet-4.5` and
`openai/gpt-4o` the same question under the published rules (date basis,
employer attribution, count supported by the source, re-report is not a new
event), through `spend.metered_call` with a $0.05 ceiling. Same
`recommended_action` from both (and identical `edit_fields` for an edit) is
agreement; the write then goes through `apply_correction.py`, so the dedup
hash is suppressed and the public corrections log gets its line. Every run
writes `railway/correction_specs/<date>-adjudication-<id>.json` with both
verdicts, the cost and the outcome.

Exit 3 is UNKNOWN and applies nothing: the referees disagreed, one of them
answered without JSON, or the cited page could not be read (absence of
evidence is not evidence). Those are the only cases to bring to the owner.
First case: row 179276, Amazon, 30,000 jobs dated 2026-09-10 from a
retrospective explainer; both referees said trash; applied 2026-09-11.

## Monthly coverage audit (the gap-closing loop)

The daily pipeline collects; this loop finds what the pipeline is BLIND to. Run
it monthly. It is the only reliable way to discover a structural blind spot,
because a blind spot by definition does not show up in our own data.

**Step 1 - research the thin sectors.** Dispatch one agent per weak sector (use
the private benchmark to pick them). Brief each with these NON-NEGOTIABLE rules,
which exist because looser ones produce unusable rows:
- an EXACT headcount (reject ranges, "hundreds", percentage-only)
- a date inside the target window
- a NAMED source: major outlet, official company release, or an SEC filing
- NO layoff aggregators as sources (some of their figures are provably fabricated)
- the agent must OPEN the article to confirm number + date. Search snippets
  routinely misdate 2025 events into 2026.

**Step 2 - DEDUPE BEFORE YOU SEED. This is the step that matters.** In the
2026-07 run, 36 of 69 researched events were ALREADY in the tracker (58% of
auto/food, 79% of tech). Seeding blind would have double-counted every one.
Query `/query?company=<name>` per candidate and compare. Two traps:
- **Window too narrow.** A +/-75 day window marked Oracle 21,000 as NEW; we held
  it 77 days away at a different date basis. ALWAYS re-check any big candidate
  against EVERY row for that company in the year, not just a date window.
- **Announced vs executed.** If we already hold a company's WARN execution
  slices (Meta 2,212 + 1,395 + ...), seeding the company-wide announcement
  (Meta 8,000) counts the same people twice. Skip it, or use the announced tier
  deliberately - never mix them.

**Step 3 - seed the survivors** via `seed_data/<name>.json` +
`backfill-seed.yml` (dry_run=1 first). It is idempotent and dedup-guarded
server-side, which caught one more duplicate the client check missed.

**Step 4 - THE PART PEOPLE SKIP: diff the SOURCES, not just the events.**
Tabulate the `source_name` of everything you had to seed. In 2026-07 that single
table was the most valuable output of the whole audit: we already held every
national-wire story, and every event we MISSED ran only in a state business
journal or a vertical trade publication (NJBIZ alone carried 4 of 29). Seven of
those ten outlets were not in the allowlist at all. The events were a symptom;
the allowlist was the disease. Add the missing outlets to `TRUSTED_DOMAINS` so
next month the pipeline catches them automatically - that converts a manual
backfill into a permanent capability.

**Step 5 - re-measure and record.** Before/after by month and by sector, into
TECHLOG. If a sector barely moves, ask whether the data is present but
UNLABELLED before going to find more of it: in 2026-07, 96% of US rows carried
no industry (72% of job volume), so the by-industry view under-reported reality
far more than collection did.

**What this loop can NEVER close (stop trying):**
- Receiptless categories (buyouts, contract loss, bankruptcy, federal/DOGE) -
  the announcement survey gets these by ASKING employers; we require a document.
- Announcement-vs-effective date basis - a definitional difference, not a gap.
- Employers who withhold headcounts. In H1 2026 media, only one US event had a
  public number; the rest deliberately withheld. That cell cannot go green.

## The GDELT run log says a publisher REFUSED us (robots gate)

Since 2.20.160 every GDELT article body is read only after the host's
robots.txt has been consulted under our own identifying agent
(`robots_gate.PUBLISHER_UA`, `AiLayoffTracker/1.0 (+https://asktherecruiter.com)`).
The gdelt health `detail` carries `robots_disallowed=N` (the file said no, or
the server refused the file itself to our agent) and `robots_unknown=M` (the
file could not be read; not permission, so not fetched). The run log names
the hosts:

```
GDELT robots: 412 host(s) consulted, 412 robots.txt request(s), 31 refused, 9 unreadable
GDELT robots REFUSED example.com: robots.txt disallows the whole host for AiLayoffTracker (candidate for country_coverage.REFUSAL_LEDGER; owner decides)
GDELT robots UNKNOWN other.example: robots.txt unreachable (ConnectTimeout); treated as not allowed
```

**What to do with a REFUSED host.** Nothing automatic; the answer is no and it
is already being honoured. The row still exists from GDELT's metadata (title,
outlet, date) and goes through the same extraction as before, with less text.
If the host is a real loss, the owner may record it in
`country_coverage.REFUSAL_LEDGER` with the nature and an `alternative`, and
`tests/test_reviewed_outlets.py` will then refuse the allowlist entry, which is
the correct order: the ledger is the record, the allowlist follows it. **Never**
answer a refusal by changing the agent string, adding a browser header, or
routing through a proxy or archive to read the same body. A 403 on the robots
file itself is a refusal too, by the ledger's own doctrine.

**What to do with an UNKNOWN host.** Usually nothing: a timeout is that day's
weather and the next run asks again (the cache is per process). A host that is
UNKNOWN for a week is either down for good or refusing our egress at the
network layer; read its robots.txt by hand from a browser and decide. Do not
change `_NO_FILE_STATUSES` or `_REFUSED_STATUSES` to make an UNKNOWN read as
ALLOW; absence of a signal is not a pass anywhere in this repo.

**The cost is bounded.** One robots request per host per run, however many
articles; a refusing host is asked once and then never in that run. If the
`robots.txt request(s)` figure ever exceeds `host(s) consulted`, the cache is
broken and `tests/test_robots_gate.py` should already be red.

## A tracker learning email arrived (rules to apply)

`tracker_diff.py --learn` runs daily inside `tracker-diff.yml` and is the
AUTOMATED, CONTINUOUS version of step 4 of the monthly audit above: diff the
SOURCES, not the events. It reads the GDELT layoff corpus BEFORE our own
trusted-domain gate — coverage our net could see and does not read — matches
each headline that states a headcount against our own rows, and turns what is
left into rules.

**It costs nothing.** One keyless GDELT query, bounded to two attempts, plus one
read per candidate of our own `/query`. No model is called on any path. Do not
add one: a measurement that spends money is a measurement that gets switched off
in a lean month, and the whole value of this loop is that it never has to argue
for its budget.

**The email is a POST-MORTEM, not a score.** For each item we do not hold it
answers two questions: how it reached the public record (which outlet, which
language, which country) and **which of our tiers should have caught it**. Only
the second is ever written down here. The cause histogram is committed; the item
that taught it stays in the inbox.

| cause | what it means | what closes it |
|---|---|---|
| `not_wired` | a real newsroom carried it and our allowlist does not admit it | **the highest-value finding** — wire the publisher |
| `vocabulary_gap` | the wording was invisible to the terms we search | add the term |
| `language_edition` | it reached the record in another language | add a native term |
| `country_edition` | filed from a country with no market entry | decide whether there is a register there |
| `unreachable` | paywalled or behind a bot wall | **a CLOSED finding.** Record it and stop. Never bypass |
| `unclassified` | trusted outlet, covered country and language, wording we search — and we still missed it | usually a defect on our side; investigate |

`unreachable` is never assigned by the machine and never should be: the loop
fetches no page, so it cannot see a paywall, and looking is the one thing it
must not do. The owner closes those from the email.

**What to do with each rule kind:**

| rule | what it means | the change |
|---|---|---|
| `VOCABULARY` | the same phrasing appeared twice or more around a headcount, and no term in `discovery_terms()` matches it | add the wording to `source_registry.GLOBAL_TERMS` (or a market's `terms`) |
| `OUTLET` | a domain carried 2+ layoff stories we do not hold, and it is not in the allowlist | review it and, if it is an editorial newsroom, add it to `sources/gdelt.py` `TRUSTED_DOMAINS` |
| `COUNTRY EDITION` | 3+ unmatched stories filed from a country | check `source_registry.MARKETS` — is there a register there, or only news? |
| `LANGUAGE` | 3+ unmatched non-English stories | add a native term to `sources/gdelt.py` `NATIVE_TERMS` |

**Two rules about the outlets in that email, and neither is negotiable.** They
are DISCOVERY signals. Never store an aggregator or another layoff tracker as a
source — some of their figures are provably fabricated, and a discovery pointer
is not evidence. And never put any name from that email into the repo, a commit
message or a test fixture: paste the email into a session, make the change, and
let the name stay in the inbox it arrived in.

**The number to watch is independent recall**, printed in the Actions log and
committed to `railway/tracker_learning_state.json`: of the announcements the run
could judge, the share our own pipeline already held, unaided. Adopting the
rules is what should make it climb.

**It is recorded as a BAND and quoting the point instead is a mistake.** One run
judges a handful of announcements, so the Wilson interval is wide on purpose.
Read the trend, never a single run. And read the SCOPE that is stored beside it:
this is measured against the public news record for our anchor vocabulary. It is
NOT a ratio against anybody else's tracker. Never compare it with one whose
scope differs (US-only, tech-only, or a legal-filing floor we already exceed),
and never sum figures across trackers measuring different universes.

**A comparator listing feeds source discovery ONLY, never a gold set.** The gold
sets are adjudicated separately and conflating the two corrupts the one
measurement we trust.

**If a run says UNKNOWN**, GDELT throttled the query (its public endpoint is
shared and does this routinely; it also refuses an over-long query with an HTTP
200 and a plain-text body, which is why `learn_query` is capped in characters -
do not raise that cap). Nothing is broken, nothing was judged, no rule
was inferred and no cadence was earned; the point is committed as `unknown` so
the gap is visible rather than absent. Repeated UNKNOWNs for a week are worth a
look; one is not.

**If the loop goes quiet**, it steps down to Mondays after three consecutive
runs that produced no rule, and steps straight back up on the first rule. That
is the loop saying it has taught what this method can teach, which is a result,
not a fault. Do not answer it by lowering `RULE_FLOOR` — the floors are what
stop one-off headlines becoming forty unactionable "rules" a day.

**The hand-pasted path, for items no machine may fetch.** At least one
comparator disallows AI agents by name in its robots.txt. That is a refusal to
record, not an obstacle to route around: we do not crawl it. Where a listing
cannot be fetched, the owner pastes the items into a LOCAL, gitignored file and
runs the same post-mortem over them:

```bash
# one item per line: `Company | 500 | 2026-08-01`, or a plain headline
TRACKER_LEARN_LOCAL=scratchpad/misses.txt WP_SITE_URL=https://asktherecruiter.com/blog \
  WP_API_KEY=... python3 railway/tracker_diff.py --learn
```

For each item we do not hold it queries the free news feed for the ORIGINATING
outlet — that is legitimate discovery and is the whole point — and classifies
the cause the same way. **A local run commits nothing**: it is a different
scope from the scheduled trend and must never be spliced into it, and the item
list is the owner's and stays on his machine.

**The other half of `tracker_diff` (the chase) stays dormant** and needs no
attention: it wants a reference company list that only ever arrived in a secret
the owner decided against on 2026-07-28. Do not ask for those secrets.

## You have items from a curated digest (the curated recall probe)

The owner pastes items from a curated industry roundup and asks whether we hold
them. That is a RECALL PROBE and a DISCOVERY WORKLIST, and it is never a source.
`railway/curated_probe.py` is the automated half of it: the ten seconds of
pasting stays manual, and everything after those ten seconds does not.

**It is deliberately the same machine as the learning loop above, fed a
different reference universe.** `--learn` reads GDELT, which is broad but can
only ever surface outlets GDELT already indexes. A domain expert's roundup is a
different distribution — trade press, regional editions, native-language
outlets, newsletters — which is exactly why the outlet class of miss shows up
there. The judgement functions are IMPORTED from `tracker_diff`, not copied, so
"did we hold this?" has one definition.

**How to feed it (ten seconds):**

```bash
$EDITOR scratchpad/recall-worklist.txt     # gitignored, local only
python3 railway/curated_probe.py
```

One item per line, any order. A URL anywhere on the line is the origin, the rest
is the headline. Mark anything you could not read as `[paywall]`, `[botwall]` or
`[captcha]`. A `#` line is a comment — and a `# from:` line naming the digest
SUPPRESSES that domain from every outlet suggestion, so writing down where the
list came from is the same keystroke as guaranteeing it can never be proposed as
a source.

**It costs nothing.** Reads of our own `/query` (one per distinct employer,
memoised) plus, for inaccessible items only, one Google News RSS query each.
No model is called on any path and none may be added.

**Where the output goes, and this is the whole privacy design.** stdout and the
committed trend (`railway/curated_probe_state.json`) carry counts, ages and
frozen label words — `assert_nameless` is an allowlist, so they cannot SPELL a
name. Every name goes to `scratchpad/recall-lessons.md` (gitignored) and, if
keys are present, the owner's inbox. Unlike the learning loop, the named half
never touches stdout: this runs on a laptop where the terminal gets pasted into
chat windows and PRs. **There is no workflow for it and there must not be** — a
runner that can read the worklist IS the leak, and a test pins that.

**"Paywalled" is not "unreachable", and the difference is the point.**

| tier | what it means | the change |
|---|---|---|
| `recoverable` | the source was inaccessible, but accessible press covered the same event from an outlet we do not read | review that ACCESSIBLE outlet for `TRUSTED_DOMAINS`. The valuable case, and the common one |
| `not_in_feed_set` | the originating outlet is accessible and unwired | review it for `TRUSTED_DOMAINS` |
| `vocabulary_gap` | we already read the outlets that carried it, so the miss is our query terms | add the wording to `source_registry.GLOBAL_TERMS` |
| `should_have_held` | wired outlet, wording we search — neither lesson applies | worth a look by hand; the loop cannot say why |
| `unreachable` | NO accessible outlet reported it at all | the only closed finding, and it is rare |
| `recovery_unknown` | the search could not be made | UNKNOWN, not a pass, and never "unreachable" |

We never bypass a paywall, a bot wall or a CAPTCHA, and the recovery step does
not: it reads the Google News RSS INDEX and takes the outlet's identity from the
index's own `<source>` element, so **no content request is made to any outlet**
and no robots.txt is engaged. The inaccessible outlet goes to
`scratchpad/recall-refusals.json` with its reason and is NEVER proposed as a
source, however the recovery turns out. Searching for a known event in the open
press is discovery; walking a comparator's list is reconstructing their database
— `RECOVER_MAX` bounds the first so it cannot become the second.

**Two numbers, and you need both.** `curated_recall_pct` is of the items we
could SCORE, the share we already held unaided — it should climb. `taught_pct`
is of the items we EXAMINED, the share that taught us something we did not
already know — it should FALL, and it is the honest measure of dependence on the
curated source. Recall alone cannot tell you that, because recall also rises
when the digest gets easier. "Already known" is remembered in
`scratchpad/recall-known.json` (local, because the subjects are names); only its
counts reach the repo.

**An outlet lesson asserts "we do not read this host", and that claim is
checked against every collector, not just the news one.** `TRUSTED_DOMAINS` is
the NEWS crawler's allowlist, so on the first live run five of five outlet
suggestions were state WARN portals and filing hosts we already ingest through
other collectors. The run is now two passes: it reads our own rows first, and
any host appearing as a `source_url` on a row we hold counts as already read,
along with the committed source catalogue's feed hosts. If you see a suggestion
for something we obviously already ingest, that widened set has a hole in it —
add the host's collector to it rather than ignoring the email, because an outlet
lesson that is wrong about the one thing it claims is how this channel gets
filtered.

**Do not "fix" a recall figure by widening the denominator.** The first version
scored 73.3% on a probe built entirely from rows we demonstrably hold, because
lines below the headcount floor were being counted as coverage misses. The
denominator admits only items with a parseable headcount and employer; the
lesson histogram is deliberately wider.

**Using it as a retrospective MONTH reference (first done 2026-09-16 for
August 2026 US announcements).** The same machine answers "did we miss the
announcements of a month that has ended", with three rules the first run
taught:

1. **Seal the reference before the first `/query` read.** Write the manifest
   (employer, count as stated, date announced, one source URL, employer-self
   flag) to `scratchpad/` first, dated, then build the worklist from it. Search
   results labelled with a month are padded with the previous month's late
   announcements and the next month's early ones; date every line from its own
   source and keep an "excluded, outside the window" list so nobody re-adds them.
2. **Read the machine figure as a floor and do the editor pass on every miss.**
   The token match is the first capitalised word against one headcount within
   2%, so a multi-site closure held as several state WARN rows, a company whose
   rows carry a two-word spelling, and a monthly tranche of a larger total all
   score as misses. Query `/query` by fuller name for each miss and record the
   same-event decision beside the machine one; report both numbers, and say
   which is which. Six of twelve machine misses were held on 2026-09-16.
3. **A vocabulary lesson from a hand-written line is an artefact. Do not adopt
   it.** The probe judges the line as if it were the outlet's headline, so when
   you wrote the line yourself, "no discovery term matches this wording" is a
   fact about your typing. Paste the outlet's own headline when a vocabulary
   lesson matters; otherwise adopt outlet lessons only. Outlet lessons stay
   valid because they are about the host, not the words.

The shape of miss it found is worth knowing before the next run: 8-K item 2.05
filings that state a percentage and no headcount are held by nothing, because
the SEC path has no number to store and the news path only sees the derived
figure if an outlet we read prints it. Count them in the reference as
"no stated headcount" (they enter the lesson histogram, never the recall
denominator) and list them separately in the report.

## Re-run the US WARN reference set (either wave)

Two frozen sets over the same twelve months, 2025-07-01 to 2026-06-30, counted
on the published notice date. Wave 1 is **CA/TX/FL/TN and is adjudicated**
(99 of 100 editor-confirmed by the owner, 2026-08-14). Wave 2 is
**IL/OH/PA and is NOT** - its editor-confirmed numerator is zero by
construction and it has a machine upper bound and a queue.

```bash
python3 railway/warn_reference_set.py --measure          # wave 1, frozen set vs live API
python3 railway/warn_reference_set_wave2.py --build      # wave 2, re-enumerate + redraw
python3 railway/warn_reference_set_wave2.py --measure
python3 railway/warn_reference_set_wave2.py --pack       # the per-row adjudication sheet
python3 railway/warn_miss_causes.py --classify           # a cause per unmatched event
python3 railway/warn_recall_pooled.py --render           # regenerate every published figure
```

**Do these three things in this order and do not skip the last one.** A
`--measure` that moves a number leaves the results document stale until
`--render` runs, and `railway/tests/test_warn_recall_pooled.py` will redden CI
saying exactly that. It is not a flaky test; it is the point.

**Never type a WARN recall figure into a document.** Everything in
`US-WARN-WAVE2-RESULTS-2026-09.md` between the `BEGIN DERIVED` / `END DERIVED`
markers is generated. Edit the measurement, not the markdown.

**The machine bound is not recall and must never be quoted as one.** Only an
editor may promote a candidate, through `railway/warn_adjudicate.py`, with a
reviewer name, a reason and the row id. Until that happens a wave's confirmed
figure is 0 of n, and that zero is an absence of review rather than an absence
of coverage - the derived block says so in words for exactly this reason.

**A frame that is short is a bug, not a smaller denominator.** All three wave-2
readers raise rather than return a partial frame: Illinois if the archive index
does not offer all twelve months, Ohio if a per-year CSV does not resolve, and
Pennsylvania if a month bucket holds notices its own CMS authored long before it
(the guard that caught a 36% figure which was really a mis-parented year -
TECHLOG 2026-09-16). **Do not answer any of the three by widening a tolerance.**

New York is deliberately not in either set. Its current WARN list is a Tableau
Public embed and its legacy database is frozen at 2025-04-01; the reason is in
`US-WARN-WAVE2-REFERENCE-SET-DEFINITION.md` §2 and the `vizql` route is not
called.

## "Would we find them if we searched every major city?" (the city recall sweep)

`railway/city_recall_sweep.py` is the THIRD recall probe and the same kind of
thing as the other two: a measurement, never a source. The learning loop reads
GDELT before our allowlist; the curated probe reads what the owner pastes; this
one reads the Google News RSS index for `layoffs "<city>"` across the 120
largest metropolitan areas, in each country's own edition and, where
`sources/native_layoff_terms` has a vocabulary for the language, in that
country's own words with the city in its own script.

**Why the city axis is worth its own probe.** It is the one query dimension
neither other universe ever varies, and it is the first one a reader varies.
GDELT surfaces what GDELT indexes and a curated digest surfaces what its editor
reads; a city name reaches the local business press directly.

```bash
WP_SITE_URL=https://asktherecruiter.com/blog python3 railway/city_recall_sweep.py
# our host unreachable? The coverage half does not need it:
python3 railway/city_recall_sweep.py --index-only
python3 railway/city_recall_sweep.py --limit 3        # smoke test
```

**It costs nothing and there is deliberately NO workflow.** One index read per
(city, language) at 5 s spacing, plus one read of our OWN `/query` per employer
token, memoised. No model on any path. No article page is ever fetched: outlet
identity comes from the index's own `<source>` element, so no publisher
robots.txt, paywall or bot wall is engaged. The named output is a file under
gitignored `scratchpad/`, and **a runner that could write that file is the
leak**. This is run by hand, like the private benchmark.

**Read the two halves separately, because they fail independently.**

| half | what it answers | what it needs |
|---|---|---|
| verdicts (`held` / `missed` / `unknown`) | do we already hold this event? | our own `/query` |
| net coverage (`outlet_unwired`, `vocab_unmatched`) | is this outlet in `TRUSTED_DOMAINS`, is this phrasing in `discovery_terms()`? | nothing but the index |

The second is a fact about OUR NET and is computed for every judged headline,
not only for the misses: "we do not read this host" stays true whether or not
we caught the event through some other outlet. That separation is why an
unreachable host does not cost you the sweep.

**Our own host refusing is UNKNOWN, and the run stops asking.** `HostBreaker`
trips after `CITY_SWEEP_HOST_FAIL_LIMIT` consecutive failed `/query` reads, the
run stops querying, `host_unreachable` is reported and every later verdict is
UNKNOWN. It exists because the first full run (2026-09-06) met a site-wide HTTP
409 bot challenge on `/blog` and would otherwise have walked 120 cities into it
and reported the silence as if it had looked. **A run with
`host_unreachable true` has no comparable recall figure** - triage the host
(`ops_status [1]`), then re-run. Do not answer it by raising the limit.

**What to do with the findings.** the same two documented paths as the
learning email, and nothing new:

| finding | the change |
|---|---|
| `outlet_unwired` repeats from one outlet in one country | review it; if it is an editorial newsroom, add it to `sources/gdelt.py` `TRUSTED_DOMAINS` |
| `vocab_unmatched` repeats on one phrasing | add the wording to `source_registry.GLOBAL_TERMS`, or the native phrase to `sources/native_layoff_terms.PHRASES_BY_LANG` |

**Never wire an aggregator or another layoff tracker**, however many times it
appears. And never put a name from the sweep into the repo, a commit, a PR or a
fixture: the named file stays in `scratchpad/`, exactly like the curated
probe's report.

**A word the sweep counts but does not judge: `native_parsed`.** Those verdicts
came through this module's own non-English headcount pattern rather than
`tracker_diff.headline_jobs`, which reads English nouns only. It is a weaker
read and it is counted separately so it can never be mistaken for the
English-grade number.

## The coverage figure is UNKNOWN (ops_status `[3c]`)

`[3c] MEASURED COVERAGE` prints a band per slice. If a slice says **UNKNOWN**,
coverage is UNVERIFIED — which is not a coverage regression and is also not a
pass. Read the slice's own detail line first; it names which of the four causes
it is.

| what the detail says | what happened | what to do |
|---|---|---|
| `the rolling-recall measurement is N days old` | `rolling-recall.yml` has stopped, or this checkout is behind main | `git pull`, then check the workflow: `gh run list --workflow="Rolling recall measurement" -L 5`. If it is red, the failing assertion is in the run log and `ci_alert.py` has already mailed it |
| `enumeration failed` | EDGAR full-text search was unreachable or a month exceeded `MAX_HITS_PER_MONTH` | Re-run. A **partial** enumeration shrinks the denominator and INFLATES recall, which is why it refuses to report rather than reporting less. Never "fix" this by letting it carry on with the months it got |
| `could not be scoped deterministically (N%, ceiling 40%)` | too much of the corpus landed in `undecidable` | Read `undecidable_filings` in the measurement. If EDGAR changed its document markup the section anchor may be failing — check `sec_205_deterministic_probe.item_205_section` against a couple of the named accessions. **Do not answer this by parsing the EX-99 exhibits** (see below) and do not raise the ceiling |
| `could not be looked up` | the WP host was unreachable for too much of the set | This is the 2026-07-31 rule working: a Bluehost 504 must not manufacture a recall regression. Re-run once the host is healthy; `ops_status [1]` says whether it is |

**Never hand-edit `railway/rolling_recall_measurement.json`.** It is a
measurement, not a setting. Re-run `python3 railway/rolling_recall.py --write`.

**Never raise `MAX_UNDECIDABLE_SHARE` or shorten `SETTLE_DAYS` to make the
figure look better.** The first widens what the parser is allowed to be confused
about; the second measures ingest latency and calls the result coverage.

**And never make this parse the exhibits.** Over EX-99.1 press-release bodies
the same parser read GitLab's "2021 Employee Stock Purchase Plan" as a headcount
of 2021 for a 350-person cut. The 59 filings whose count may be exhibit-only are
UNKNOWN and listed by name; that is the correct answer, not a gap to close.

Full definition, calibration and limits:
[docs/recall-reference-sets/ROLLING-SEC-205-DEFINITION.md](recall-reference-sets/ROLLING-SEC-205-DEFINITION.md).

### Before quoting the coverage number anywhere

1. It is a **band**, not a point, because no editor adjudicated these matches.
   Quote both ends or quote neither.
2. It is **not "the tracker's recall"**. The honest label names the corpus:
   *recall against enumerated SEC Item 2.05 filings with a stated headcount,
   [window], n=[denominator]*. It says nothing about private employers, non-US
   employers, WARN-only or news-only events.
3. The denominator is the **machine-decidable subset** (45 of 215 in the first
   window), which plausibly overstates recall over the full Item 2.05 corpus.
4. Re-run `python3 railway/rolling_recall.py --calibrate` if either matching
   rule has been touched since the figure was produced.

## Is there an independent WARN denominator yet?

`rolling_recall.assess_state_warn()` reports **NOT MEASURABLE** and that
assessment expires after `WARN_ASSESSMENT_MAX_AGE_DAYS` (183 days), at which
point the slice goes UNKNOWN and lands here. Seventeen states plus federal DOL
were checked on 2026-08-17; the reasoning is in the definition doc. To re-check:

- The question is narrow. We ingest every state's row listing, so a listing can
  never be the denominator. What qualifies is a state's **own published period
  total** — a notice count or affected-employee count — in a document
  **separate** from the rows, for a **closed** period, machine-retrievable.
- Check `robots.txt` first, every time. **Wisconsin publishes exactly the right
  figure and disallows AI agents**; it stays refused. Do not rename the agent to
  get round a block aimed at the agent — the same reading kept the FCA National
  Storage Mechanism out of the UK set.
- There is no national aggregate to find. US DOL keeps no WARN database and BLS
  Mass Layoff Statistics ended in 2013. Do not spend an afternoon rediscovering
  this.
- If a state qualifies, update `WARN_ASSESSED_AT` and build the slice; do not
  extend the expiry without re-checking, which is the whole point of the clock.

## Classify a country's disclosure regime (ops_status `[3d]`)

`railway/country_coverage.py` holds one entry per country the tracker has rows
for. `[3d]` goes **UNKNOWN** when a country appears in the corpus with no entry,
or when an entry has aged past `MAX_ASSESSMENT_AGE_DAYS` (183). Both are work
owed; neither is a coverage regression.

**The question is narrower than it looks.** It is *not* "can we find layoff data
for this country". It is: **does a public authority publish a periodic COUNT
derived from a statutory notification duty?** Three answers, and only the first
is a recall opportunity:

| class | what it means | what to do about it |
|---|---|---|
| `regime_with_aggregate` | a statute compels notification AND the authority publishes a count | a denominator exists. Read the caveat below before building anything on it |
| `regime_no_aggregate` | a statute compels notification, nothing countable is published | nothing to do. Sampling is possible in principle; say what it would cost, do not do it casually |
| `no_regime` | no statutory mass-dismissal disclosure duty exists at all | **this is a publishable finding, not a gap.** There is nothing to be complete against |
| `refused` | a denominator (or the ability to check for one) is behind an AI-agent block, paywall, bot wall or CAPTCHA | record it with its host and reason. **It stays refused** |
| `unassessed` | nobody has looked | the only one of the five that is our defect |

**Inside the EU/EEA, `no_regime` is not an available answer.** Directive
98/59/EC Art. 3(1) makes notification unconditional in every member state, so the
regime question is settled before it is asked and the only live question is
whether the receiving authority publishes anything. Do not spend an afternoon
rediscovering this. Do note the three holes the Directive itself creates:
Art. 1(1)(a) gives states a **choice of two thresholds** (so counts are not
comparable between neighbours and must never be summed into a European figure),
Art. 1(2) **excludes public-sector, fixed-term and seagoing workers** outright,
and Art. 5 lets a state set a lower floor.

### The caveat that matters most before quoting anything from a country entry

**A national notification total is NOT a recall denominator.** Item 2.05
enumerates identifiable EVENTS, each of which we either hold or do not. A labour
ministry publishes a periodic count of affected workers with no identities
attached. Dividing our stored jobs by that figure yields **share of the official
total**, and it is not recall, for two reasons that do not go away with better
collection:

- the official total includes every notified 30-person cut at an employer no
  outlet will ever name. A news-and-filings tracker cannot hold those and is not
  trying to, so a low share is the **expected and correct** result, not a gap.
- the periods do not line up. A notification is dated when filed; our rows carry
  an announcement date and an effective date that can be a year apart, and
  `country_basis=any` unions job location with employer HQ for the table while
  headline stats stay strict job-location.

So label it `share of the official total`, never `recall`, and **never print it
beside the Item 2.05 band** — `rolling_recall` already refuses to ship a sampled
number next to an exact one and this is that refusal in a different unit.

### The OTHER question, and it is the more valuable one

"Does a countable total exist" makes coverage **measurable**. "Does a public
register exist that **names the employer**" makes layoffs **findable**, which is
what the tracker is for. They are different questions and the register keeps
them apart: `PER_EMPLOYER_REGISTERS` in `railway/country_coverage.py`, printed
by `ops_status [3d]` every session.

As of 2026-08-19 the answer is **four jurisdictions on earth**: US states,
Quebec, Poland's Mazowieckie voivodeship, and the **Illes Balears** (found and
verified by download on 2026-08-19 — `EMPRESA` + `NIF` + date + headcount, of
which only the 359 `EXTINCIÓ` rows are dismissals and the named rows stop at
2022). Every one except the US is sub-national, and the US is itself fifty
separate registers.

So when you record a `no_regime` or a "nobody names employers" for a country
that **devolves labour administration**, a national answer is not an answer:

- **sample the sub-national level first.** Switzerland notifies 26 *cantonal*
  offices, Spain 17 autonomous communities, Canada 13 provinces, Poland 16
  voivodeships, Japan 47 prefectural bureaus, India and Pakistan the states and
  provinces. Mazovia was found because somebody checked all 16 Polish offices
  and exactly one named employers; Balears the same way among 17.
- **record which units you actually checked, by name.** `PER_EMPLOYER_SWEPT`
  holds them. "We checked Switzerland" is not a claim anybody can audit; "14
  named cantons, and Ticino disallows ClaudeBot so it is UNKNOWN" is.
- **a masked column is a near-miss, not an absence.** Euskadi publishes exactly
  the right rows, current, with the company CIF redacted; Podlaskie the same.
  Those are decisions somebody made and could unmake — worth recording, and
  worth asking about, in a way that "nothing published" never is.
- **narrative naming is not a register.** Belgium and Czechia name the firms
  that drew press attention. A coverage figure built on that measures press
  attention.

### To classify or re-check a country

1. **Find the statute first, not the data.** Name the instrument, the article,
   the authority that receives the notification, and the threshold that triggers
   it. An entry without those cannot be argued with, and an unfalsifiable entry
   is worse than a blank because it stops anybody looking again.
2. **Check `robots.txt` before fetching anything**, every time. A host that
   disallows ClaudeBot / GPTBot / CCBot / Google-Extended, or serves a bot wall
   or CAPTCHA, is `refused` — record `refusal_host` and `refusal_reason` and
   move on. **Do not rename the agent to get round a block aimed at the agent.**
   This has already cost real denominators: Wisconsin's annual WARN total,
   France's DARES PSE series, and the Philippine Statistics Authority's Job
   Displacement Monitoring System, which is the best-shaped regime found
   anywhere and unreachable. Naming the loss is the deliverable.
3. **Reject near-misses explicitly.** Short-time work is not dismissal
   (Germany's Kurzarbeit, Italy's CIG/CIGS, Spain's ERTE and Mecanismo RED);
   total separations are not collective dismissals (Brazil's CAGED); benefit
   claims are not notifications. Spain's monthly file is usable *because* it
   splits `despido colectivo` from the ERTE series in the same workbook.
4. **Add the entry to `REGISTER` in `railway/country_coverage.py`** with today's
   date, and re-run `python3 railway/country_coverage.py --write`. Never
   hand-edit `country_coverage_measurement.json`; it is a measurement, not a
   setting.
5. **`unassessed` is not `no_regime`.** They look identical on any dashboard
   that only counts what it found, and they are opposite states — one is
   somebody's outstanding work, the other is a fact about the world. The
   register keeps them apart on purpose and `judge()` reddens on the first.

Do **not** answer a stale entry by extending the expiry. The clock exists
because parliaments amend statutes and ministries start and stop publishing
series; a standing finding nobody revisits is a stale claim wearing a permanent
exemption, which is the defect `benchmark_freshness.py` exists to catch one
floor down.
## Coverage outside the US is UNKNOWN (ops_status `[3e]`)

`[3e] COVERAGE OUTSIDE THE US` prints one line per declared country, measured
against the collective-redundancy total published by the authority that receives
the notifications (`railway/national_denominators.py`). Three states, never two:
MEASURED with a band, NOT MEASURABLE with a dated reason, UNKNOWN.

An UNKNOWN there is UNVERIFIED, not a coverage regression and not a pass. The
slice's own detail line names which it is.

| what the detail says | what happened | what to do |
|---|---|---|
| `TLS chain verification failed from THIS environment` | the publisher serves a chain the local OpenSSL rejects (Taiwan's intermediate carries no Subject Key Identifier, fatal in OpenSSL 3.5+, fine in 3.0). It is an environment fact | Check the workflow run before calling it a breakage: `gh run list --workflow="National denominators measurement" -L 5`. **Never** clear it by passing an unverified SSL context |
| `served its 'Unavailable' placeholder` (`NiNotPublished`) | NISRA's redundancies page lists a month whose datavis report is not uploaded yet: datavis.nisra.gov.uk answers a missing page with HTTP 200 and a hosting placeholder, not a 404 | Nothing to fix. The report is discovered from NISRA's own list, never templated from today's month (2026-09-04), so this can only appear in the hours between NISRA listing a report and uploading it. The placeholder is never cached, so the next run reads the report. If it persists a week, open the `source_url` by hand |
| `could not read the denominator` | the ministry moved the file, renamed a column, or was down | Open the `source_url` in the measurement. Every collector resolves its filename through the publisher's own index rather than templating it, so a rename should be absorbed; a **column** rename is a real break and the parser refuses rather than guessing a position |
| `months with no usable total in the window` | a month in the 12-month window is suppressed (`[c]`) or missing | Nothing to fix by hand. A partial sum shrinks the denominator and INFLATES coverage, so it refuses. If the publisher has genuinely stopped populating a month, the series needs re-assessing, not patching |
| `the newest settled period ends N days ago` | the publisher has probably stopped | Confirm on their page, then either fix the collector or move the entry to `NOT_BUILDABLE` with a dated reason |
| `REFUSED the fetched dataset` | Taiwan's endpoint returned the **wage-arrears early-warning** series (dataset 27508) rather than the art. 4 notifications (27505) | Do not "fix" by converting the years. 27508 is a different statute and ~43x larger; a denominator of half a million would make our coverage a rounding error |
| `our own /aggregate could not be` | the WP host was unreachable | The 2026-07-31 rule: a Bluehost 504 must not manufacture a coverage regression. Re-run once `ops_status [1]` says the host is healthy |

**Never hand-edit `railway/national_denominators_measurement.json`.** Re-run
`python3 railway/national_denominators.py --write`.

### Before quoting any of these numbers

1. Each is a **band**. The low end filters on strict job location and misses
   every global cut that hit the country; the high end unions employer domicile
   and counts a global cut whole. Quote both ends or quote neither.
2. The honest sentence names the population: *of the N workers whose redundancy
   was notified to <authority> in <period>, we hold M*. It is **not** "we cover
   X% of layoffs in <country>" — everything under the notification threshold is
   invisible to the series and to any figure built on it.
3. The Wilson interval printed beside it bounds **sampling** only. The
   definitional mismatch between what the authority counts and what we store is
   much larger. Never quote it as the error bar on coverage.
4. **Never add two countries together.** `combine()` raises unless the unit and
   the period match, and it exists to be refused: Directive 98/59/EC lets each
   member state pick its own threshold, Sweden's floor is five workers and
   Croatia's twenty, and Taiwan counts plants rather than employers.

## Is a national denominator buildable yet? (the NOT_BUILDABLE list expires)

`national_denominators.NOT_BUILDABLE` holds countries that DO publish a total we
still cannot use, each with a reason and the date it was checked. After
`MAX_ASSESSMENT_AGE_DAYS` (183) the entry reports UNKNOWN and lands here. To
re-check:

- **Read `robots.txt` first, every time, before the first content request.** A
  refusal is recorded as a refusal and stays refused. A proof-of-work or CAPTCHA
  interstitial is not a robots directive and is equally not ours to solve — that
  is what keeps the Netherlands out.
- The bar is narrow, and two of the five current entries fail it on the same
  point: **a series we assemble ourselves is not an independent denominator.**
  Poland and Iceland publish a figure for the current period only and keep no
  archive, so any history would live in our file rather than the publisher's.
  Iceland has a second, fatal property: a month with no collective redundancies
  gets no post at all, so absence is not zero.
- Romania and Latvia are PDF-only. That is a lock question, not a parsing one —
  adding a PDF dependency to a hash-pinned lock for one country is not worth it,
  and the lock exists because twenty workflows once installed unverified
  packages next to two API keys. Revisit if two become buildable at once.
- If one qualifies, move it into `SERIES` with a collector, `unit`, `cadence`,
  `licence`, `robots` and `caveats`, and update `ASSESSED`. Do not extend the
  expiry without re-checking — the clock is the point.
- **A denominator with no matching numerator is NOT MEASURABLE, not a
  measurement.** Northern Ireland is the worked example: the series is real and
  read live every run, and our country vocabulary has no NI split, so the only
  numerator available covers the whole UK and the ratio came out at 177%.

## Adjudicating the SEC Item 2.05 gold set (the only way recall moves)

`recall_goldset.measure()` counts an event only where the manifest says
`matched`. When a collector fix makes the tracker acquire a row for a
not-matched gold event, the run reports it under
`candidates_needing_adjudication` and does NOT count it - "a machine must not
promote its own recall". The published figure moves when a person decides, and
this is how.

**1. Rebuild the evidence, do not trust the last build.**
```bash
python3 railway/recall_adjudication_pack.py --write
```
Read-only. Re-fetches every proposed row from the public `/query` and every
filing from SEC EDGAR, and writes
`docs/recall-reference-sets/sec-item-205-adjudication-queue.{json,md}`. Nothing
in it is copied from `match_notes` or `count_evidence`: the manifest is the
thing being audited, so its own strings are quoted for comparison and never
relied on.

**2. Read the sheet** (`...-adjudication-queue.md`). One block per pending
event: the filing's own sentence stating the count, our stored row, whether the
counts and the dates agree, and every flag worth a second look. It is ordered by
how much there is to CHECK, not by how likely an accept is - the first entries
are the ones where nothing disagrees, which makes them fast to verify and says
nothing about whether they are right. There is no recommended answer anywhere in
it, deliberately.

Two things the sheet will show you that are not errors:
- **A date that disagrees on one basis only.** `announcement_date` is the filing
  basis and `layoff_date` is the effective basis. An effective date months after
  the filing is normal (`Koppers`, `Molson Coors`, `Hormel` all sit on
  `2025-12-31`/`2026-12-31`) and is not a mismatch of fact.
- **A count that is the filing's OTHER number.** Goodyear's 8-K states 600 gross
  and 400 net in one sentence; we hold 400 and the gold set holds 600. The sheet
  quotes the sentence twice rather than picking.

**3. Record each decision.** One command per event, and it writes the manifest
and the ledger together:
```bash
python3 railway/recall_adjudicate.py --queue          # what is pending
python3 railway/recall_adjudicate.py --show <ref_id>  # one evidence block, raw
python3 railway/recall_adjudicate.py --accept <ref_id> \
    --reviewed-by 'Name' --reason 'what in the filing and the row decided it' \
    --event-ids 149909
python3 railway/recall_adjudicate.py --reject <ref_id> \
    --reviewed-by 'Name' --reason '...' --event-ids 149625
```
`--event-ids` takes every value until the next flag, so `--event-ids 149625
149911` records both. A blank reviewer or a blank reason is REFUSED with nothing
written. Re-running the same decision writes nothing and exits 0; a DIFFERENT
decision is refused until you revert.

**4. Changed your mind: revert, never re-edit.**
```bash
python3 railway/recall_adjudicate.py --revert <ref_id> \
    --reviewed-by 'Name' --reason 'why the first reading was wrong'
```
Restores the event byte for byte from the ledger's snapshot and appends the
reversal. It never deletes the decision it reverses; both readings stay on the
record.

**5. Commit the manifest AND `railway/recall_adjudications.json`**, then
re-measure:
```bash
python3 railway/recall_goldset.py --write
```
That is the run that moves the published figure, and only accepted events move
it.

**Never hand-edit `match_decision`.** `recall_adjudicate.py --verify` fails on
any `matched` event that carries neither an `adjudication` block nor membership
in the 24 an editor decided on 2026-08-01, and
`tests/test_recall_adjudication.py` runs it against the committed files - so a
hand-promoted event reddens CI instead of quietly raising the coverage claim.

**`MATCHED_FLOOR` is not touched by an adjudication.** It is the tripwire for
losing events we hold, and moving it in the same breath as raising the numerator
turns it into a rubber stamp. Raise it, if at all, in a separate change with the
reasoning in TECHLOG.

## Adjudicating the US WARN reference set

Same gate, same four properties, a different set. `warn_reference_set.measure()`
counts an event only where the manifest says `matched`, so the 99/100 and the
33/33 it reports are a MACHINE UPPER BOUND and must never be quoted as recall.
This is how a person turns some of it into a number.

**The mechanism is shared with the SEC set on purpose.** Both recorders are
`railway/adjudication_ledger.py` plus a profile; the first WARN recorder had its
own copy and got three of the four properties wrong (it appended a ledger entry
on every invocation, it had no `--revert`, and it had no `--verify`). Two
adjudication tools that drift apart is a worse outcome than one slightly awkward
one. Fix a property once, in the core, and both sets get it.

**1. Rebuild the evidence, do not trust the last build.**
```bash
python3 railway/warn_adjudication_pack.py --write
```
Read-only, no key, no model, ~500 public `/query` GETs. Writes
`docs/recall-reference-sets/us-warn-adjudication-queue.{json,md}`.

**2. Read the sheet.** For each event it puts the state's own notice and our row
side by side: employer, notice date, published effective date(s), affected
count, source document, our row id, our count, our date, our `source_type` and
the URL we cite. Then whether the counts match exactly and **by how much they
differ if not**, and which **date basis** the row agrees on.

Two things it shows that are NOT errors:
- **A row date months from the notice date.** WARN publishes a notice date and
  an effective date; we store the effective one in `layoff_date`. A gap between
  them is the other basis, not a mismatch, and the sheet names the basis rather
  than calling either wrong.
- **A stored employer name shorter than the published one.** Three of the four
  states glue the site address into the employer cell (`Spirit Airlines Miami
  International Airport located at 4200 NW 42nd Avenue MIAMI, FL, 33142`). We
  store `Spirit Airlines`. That is a naming artifact of the state's file.

**Every line of the sheet describes exactly ONE row, named by its id.** An event
with four candidates gets one index line for the row the rule proposes first,
carrying only that row's evidence, and the ids of the other three beside it
carrying none of theirs; each of those gets its own block below. That is the Dow
failure written as a layout rule - on 2026-08-12 a pooled line described a
co-proposed row and a correct row was rejected because of it.

**3. Record each decision.** Network-free, and it names ROW ids, not event ids:
```bash
python3 railway/warn_adjudicate.py --queue          # what is pending
python3 railway/warn_adjudicate.py --show <ref_id>  # one evidence block, raw
python3 railway/warn_adjudicate.py --accept <ref_id> \
    --reviewed-by 'Name' --reason 'what in the notice and the row decided it' \
    --row-ids 137699
python3 railway/warn_adjudicate.py --reject <ref_id> \
    --reviewed-by 'Name' --reason '...' --row-ids 137699
python3 railway/warn_adjudicate.py --revert <ref_id> \
    --reviewed-by 'Name' --reason 'why the first reading was wrong'
python3 railway/warn_adjudicate.py --verify
```
`--row-ids` takes every value until the next flag. A blank reviewer or reason is
REFUSED with nothing written. The same decision twice writes once. A DIFFERENT
decision is refused until you revert, and a revert restores the event byte for
byte including the `adjudicated_*` mirror fields.

**4. Commit the manifest AND `railway/warn_recall_adjudications.json`**, then
re-measure:
```bash
python3 railway/warn_reference_set.py --measure
```

**Never hand-edit `match_decision`.** `--verify` fails on any `matched` event
with no named decision behind it, across BOTH the sample and the 500-plus
census, and `tests/test_warn_adjudication.py` runs it against the committed
files.

**This set cannot move the SEC figure and must not be made able to.** Different
manifest, different ledger, different measurement file. One test drives a real
WARN decision and then asserts `recall_measurement.json`,
`recall_adjudications.json` and the SEC manifest are byte-identical afterwards;
another asserts no WARN module can even name them.

**The sample and the census are never pooled.** 100 systematic events and 33
large-cut census events are two figures. Deciding a census event moves the
census figure and nothing else.

## The email digest: arming the sender

The signup half has been live and complete for a while: double opt-in, token
confirm links, one-click unsubscribe, a 30-day retention purge and a keyed
counts-only `/subscriber-stats` route. What did not exist until 2.20.51 was
anything that reliably puts a digest on the wire. `wp_mail` on shared hosting
is the weakest link in a delivery chain, so the digest now goes out through a
real relay, driven by `digest-send.yml` -> `railway/digest_send.py`.

**It is DORMANT and cannot send.** With no transport secret the job resolves to
the dry-run transport, prints the exact messages it would have sent, and exits
0. That is a state, not a failure, and it must never be made a red run.

### The three things only the owner can do

Nothing sends until all three are done. Steps 1 and 2 are unavoidable with any
provider: SPF and DKIM are how deliverability works, and a From address on an
unverified domain lands in spam whoever relays it.

1. **Create the Resend account** at resend.com and add the sending domain
   `asktherecruiter.com`. **Decide open and click tracking deliberately**, and
   see "Open and click tracking" below: as of 2026-08-16 it is ON in Brevo by
   the owner's decision, and three strings in the product say so. Nothing in
   this repo can read that dashboard setting, so the copy is coupled to it by
   hand and has to be changed by hand.
2. **Add the DNS records at the registrar.** Resend shows the exact values:
   a DKIM `TXT` record on a `resend._domainkey` subdomain, an SPF `TXT` record
   on a `send` subdomain, and an MX record on that same subdomain for bounce
   feedback. Verification usually completes within an hour of propagation.
   Take care not to replace an existing SPF record on the root domain; the
   records Resend asks for sit on the `send` subdomain and do not collide.
3. **Add `RESEND_API_KEY` as a repository secret** (Settings, Secrets and
   variables, Actions), then change `DIGEST_TRANSPORT` in
   `.github/workflows/digest-send.yml` from `dryrun` to `resend`.

Then run the workflow by hand once with `dry_run: 1` and read the rendered
email, then once with `dry_run` blank and `limit: 1` before letting the
schedule take over.

### Open and click tracking

**State as of 2026-08-19: still ON in Brevo, and the owner has decided to turn
it off.** Brevo injects its open pixel and rewrites every link at the relay,
after `digest_send.py` has handed the message over. The product is prepared
for the change and the copy flips with one constant, but **the dashboard has
not moved yet, so the constants still say ON and the published copy is still
true.** See "The flip procedure" below; the order is dashboard first.

**Why it is going off.** Two reasons, and the second settles it. The legal
position moved in 2026: France's CNIL recommendation (adopted 2026-03-12,
published 2026-04-14, transition ended 2026-07-14) and Italy's Garante
provvedimento 284 (2026-04-17, compliance by late October 2026) both treat an
open pixel as consent-gated access to a reader's terminal equipment, following
EDPB Guidelines 2/2023, and the UK ICO's April 2026 guidance routes it the same
way. **Disclosure is not consent**, so the honest disclosure we shipped in
2.20.75 does not cure the exposure. And the metric was mostly fiction anyway:
Apple Mail Privacy Protection pre-fetches remote images on delivery, Apple is
roughly 62% of tracked opens, and over 65% of recorded opens are machine
generated. An open rate no longer measures reading.

CNIL exempts individual open measurement used strictly for deliverability, and
Italy exempts genuinely aggregate and anonymous open rates. Neither exemption
describes what we were doing, and CNIL recommends disclosing even exempt pixels
in the privacy policy as good practice.

Our own message still embeds no image, no pixel, no `url()` and no remote
fetch of any kind. `digest_transport.assert_message_is_clean` enforces that
and **must not be weakened to match the copy**. Keeping the two separate is
what makes this reversible: because the tracking is entirely the provider's,
changing provider removes it, instead of sending somebody back through our
templates unpicking pixels we baked in.

**This copy is coupled to a setting nobody in this repo can read, so since
2.20.107 it is DERIVED FROM ONE CONSTANT rather than typed in four places.**
It used to be four independent hand-written claims, and that is exactly how it
drifted: the 2026-08-16 change left `/subscriber-stats` reporting
`open_tracking=none` for three days while the relay measured every send,
because a human had to remember every site and did not.

| Mirror | Where |
|---|---|
| `RELAY_TRACKING_ON` | `railway/digest_layout.py` |
| `ALT_RELAY_TRACKING` | `wordpress-plugin/ai-layoff-tracker/includes/subscribe.php` |

Everything below reads one of those two and must never restate the fact
itself: `TRACKING_SENTENCES` (the email footer, both parts),
`tracking_note()` (the run log), `alt_digest_tracking_line()` (the
always-visible line under the Subscribe button), the `<details>` privacy note,
and the `open_tracking` field in the `/subscriber-stats` payload.

`test_digest_subscription.test_the_two_tracking_constants_agree` fails if the
two mirrors disagree, which is the only thing a test can enforce here. **It
cannot tell you whether either one matches the dashboard.** That is still a
stated belief and not a passing check, and it is unverifiable from inside this
repo by construction. The constant does not fix that; it makes it fixable in
one place instead of five.

#### There is no opens-off, clicks-on setting in Brevo. Checked, not assumed.

**Researched 2026-08-19** against Brevo's help centre, its OpenAPI spec and the
WordPress plugin source. The conclusion is flat: **no setting, no plan, and no
SMTP header disables the open pixel while leaving click tracking on.**

| Asked | Answer |
|---|---|
| A per-message SMTP header (`X-Sib-Track-Opens` or similar) | **Does not exist.** No such header in any Brevo documentation. `X-Mailin-Tag` is a log label with no tracking semantics, and the plugin source confirms it. A search-engine summary claiming otherwise has no official source behind it. |
| Any tracking field in the API | **One, and it is not splittable.** The whole OpenAPI spec contains no `trackOpens`, `openTracking`, `clickTracking` or `disableTracking`. The single control is `contactPixelTrackingConsent`, documented as consent "for open (pixel) **and** click tracking". |
| Reachable from our send paths | **No.** `contactPixelTrackingConsent` is a JSON field on `POST /v3/smtp/email`. The digest goes over the SMTP relay, whose envelope has nowhere to put it; the confirmation goes through the WP plugin, which drops every header except `Content-Type`, `X-Mailin-Tag`, `From`, `Cc`, `Bcc` and `Reply-To`. |
| "Disabling tracking is Enterprise-only" | **Substantially true, weakly sourced.** It appears only in Brevo staff forum posts, never in official documentation. Anonymisation and per-contact consent need no Enterprise plan. |

**So putting the setting in version control is not available for the relay, and
that is a real limitation, not an oversight.** What IS in version control is
our own first-party counter, which is where every click figure actually comes
from. See below.

#### Turning the relay's tracking off costs no data. That was checked too.

**Nothing in this product has ever consumed a Brevo engagement event.**
`alt_digest_brevo_action()` in `includes/digest-api.php` maps `opened`,
`unique_opened`, `proxy_open`, `unique_proxy_open` and `click` to no action at
all, deliberately, with a comment saying so. Only `hard_bounce`,
`invalid_email`, `spam` and `unsubscribed` do anything, and those are delivery
and consent events, not engagement. **They are unaffected by any tracking
setting**, so bounce and complaint handling survives the change intact.

Every click figure the product reports comes from `alt_digest_track_link()` in
`includes/subscribe.php`: a **first-party** counter applied at composition
time, one integer per `(send_id, link)`, no subscriber id, no IP, no user
agent. It is our code, in this repo, covered by tests, and **no provider
setting can reach it**.

That is what makes "opens off, clicks kept" reachable after all. It is not
reached by a split Brevo does not offer. It is reached by turning the **relay**
off entirely and leaving our own counter alone.

#### The flip procedure

**Order matters, and it is dashboard first.** Between the two steps the copy
over-discloses, saying we measure something we no longer measure. That is the
safe direction. Doing it the other way round publishes "we do not record
opens" while the pixel is still firing, which is the exact failure of
2026-08-16 and the one with legal exposure behind it.

1. **The owner changes it in Brevo.** Only he can; do not look for credentials
   to do it. Account dropdown, top right, then **Settings > Contacts >
   Per-contact pixel tracking consent**: set it to **Yes**, and set **Track
   contacts whose consent is unknown** to **No**. Leave the SMTP keys page and
   the WordPress plugin settings alone; neither has a tracking control.
   *If that path does not resolve, have him search the dashboard for
   "per-contact pixel tracking consent" rather than guessing. Brevo has been
   renaming this area and the doc was last edited 2026-07-17.*
2. **Flip both constants in one commit**, run `python3 -m unittest` over the
   four digest test modules, bump `Version:` and `ALT_VERSION`, merge, then
   verify with `python3 railway/reader_freshness.py`.

**One thing to confirm with Brevo support before relying on step 1.** Two
official Brevo sources disagree about what consent `false` actually does. The
help article says Brevo "does not track opens or clicks". The OpenAPI spec says
it "anonymise[s] the open and click events (counted in aggregate statistics
only)", which would mean the pixel still loads and links are still wrapped.
**Those are different outcomes and the difference is the whole point**: under
EDPB Guidelines 2/2023 the consent-gated act is the ACCESS to the reader's
device, so anonymising the result does not cure it. If the pixel still fires,
the copy must not say we send none.

#### If opens are ever wanted back, this is what consent would have to look like

**A design note, not a build.** Do not implement any of this without an
explicit owner decision.

- **Captured when the address is collected**, at the signup form, not asserted
  later. CNIL is explicit that consent must be collected at collection time,
  and that disclosure is not consent.
- **Per purpose, not bundled.** A separate, unticked box for open measurement,
  distinct from the subscription itself. Consent to receive is not consent to
  be measured, and a single box covering both is not freely given.
- **Revocable without unsubscribing.** Withdrawal has to be as easy as giving
  it, and today the only lever a reader has is unsubscribe, which stops the
  thing they asked for. That means a real preference on the manage page,
  writing a per-subscriber column.
- **Never collected by a link inside a tracked email.** This is the trap. Apple
  Mail Privacy Protection and corporate scanners pre-fetch links and images on
  delivery, so a consent link in a tracked message would be "clicked" by
  machines and would manufacture consent from people who never saw it. The
  confirmation email already had a live version of this problem: a scanner
  following its links confirmed and instantly unsubscribed an address with
  nobody present, which is why that body carries no unsubscribe link since
  2026-08-17.
- **A stored record of what was consented to and when**, per subscriber, since
  the controller carries the burden of proof.
- **And it would still not be free.** Because Brevo cannot separate opens from
  clicks, consent `false` costs the relay's click tracking as well. Our own
  counter would carry the clicks regardless, which is an argument for leaving
  the relay off permanently and never asking.

**Where the disclosure lives is now load-bearing, so do not move it back into
the intro.** It was a clause inside `p.alt-digest-intro` for one version and it
cost 96px of the phone-fold budget, which is the whole reason 2.20.76 exists:
everything from the heading to the Subscribe button has to fit one 812px screen
after the `#alt-digest` jump, and the intro is the only prose inside that
budget. Below the button the same sentences cost nothing. Shortening them is
allowed if the two facts survive - the provider records opens and link follows,
and unsubscribing stops both - and `railway/signup_fold.py` is how you find out
what any rewrite costs. The confirmation clause added in 2.20.78 sits in that
same below-the-button paragraph for exactly this reason.

**Every one of these tests now runs in BOTH states**, and that was proved by
flipping the constants and running them, not by reading. That is the property
worth keeping: the flip must not redden CI, because a red run on a correct
change teaches somebody to widen an assertion.

- `tests/test_digest_email_layout.py`, `TheTrackingSentenceIsTrue`, asserts the
  old "no tracking pixels" promise is gone in both states, that each state's
  own promise is present in both body parts, and that our message still carries
  nothing that fetches.
- `tests/test_digest_subscription.py`,
  `test_the_privacy_note_singles_out_the_confirmation_email`, pins the
  confirmation-email warning while the relay measures and **forbids it once the
  relay stops**. A disclosure that outlives the thing it discloses is its own
  kind of false.
- `test_the_two_tracking_constants_agree` pins the two mirrors to each other.

Two habits these tests are written to avoid, both of which bit during
2.20.107. **Do not quote copy in an assertion** when the module that composes
it can be imported: a quoted sentence is a second definition, and it reddens on
a rewording that broke nothing. **Do not slice a template on a phrase from the
copy** for the same reason; slice on structure, or the helper silently returns
an empty string and the failure names the wrong cause.

**One thing no test here can do:** confirm either constant matches the Brevo
dashboard. That is unverifiable from inside this repo, permanently, and the
constants say so in their own comments.

#### Why the old Brevo confirmation path could not be exempted

Brief 08 sends signup and preference confirmations through the local host
mail transport. This section records the earlier Brevo behaviour. See
[the signup and confirmation runbook](RUNBOOK_GROWTH.md#digest-signup-and-confirmation)
for the current path.

**Measured 2026-08-17** on a real send from the live form: the received message
carried Brevo's open pixel twice (an `<!--[if mso]>` variant and a
`display:none` variant), injected at the relay. This is a sharper case than the
digest. A digest goes to somebody who ticked a box; the confirmation goes to a
`status=pending` row, which by the design in `includes/subscribe.php` has
consented to nothing. An open event is therefore created against that address
**before permission exists**, and for a person who never confirms.

**Nothing in this repo can detect it.** Our message embeds no image and
`assert_message_is_clean` passes, because the pixel is added after we hand the
message over. Do not read that green as an absence.

Four levers were checked and here is what each is worth:

| Lever | Reachable? |
|---|---|
| A per-message opt-out in the Brevo WordPress plugin | **No.** The confirmation is `wp_mail` (`alt_digest_send_confirm_email`); the plugin replaces the mailer and exposes no tracking control. |
| `contactPixelTrackingConsent` on the recipient | **Not from either of our paths.** It is a field on the HTTP API call `POST /v3/smtp/email`. The confirmation goes through the WP plugin; the digest goes over the **SMTP relay** (`DIGEST_TRANSPORT=smtp`), and an SMTP envelope has nowhere to put it. |
| Turn tracking off in Brevo | Account-wide only, and Brevo's own position is that outright disabling is an Enterprise-plan request. It would take the digest's deliberate measuring with it. |
| Anonymous email tracking (Brevo dashboard) | Account-wide only, same collateral. |

So as of 2.20.78 the answer is **disclosure**: the always-visible tracking line
under the form and the privacy note both say this one message is measured
before the reader has agreed to anything, and the note tells them the only
thing they can actually do about it (do not open it; nothing else is ever sent
to an unconfirmed address).

**The one option that would separate the two messages**, if the owner ever
wants it, is a piece of work rather than a setting: give `digest_transport.py`
a Brevo HTTP-API transport, pass `contactPixelTrackingConsent: true` per
confirmed subscriber, then turn on per-contact tracking consent in Brevo with
unknown-consent contacts anonymised. The confirmation, still going out through
`wp_mail` with no such field, would then be anonymised by default while the
digest keeps the tracking it discloses. That couples us harder to Brevo and
needs an owner decision on the dashboard half, so it is written down here
rather than half-built.

### The confirmation email's From line

**Measured 2026-08-17, by sending a real confirmation from the live form and
reading the received message.** The address was already
`newsletter@asktherecruiter.com`. It was never `wordpress@`, even though
`alt_digest_from_header()` returned `array()` and wp_mail's own default is
`WordPress <wordpress@...>`. The Brevo WordPress plugin (`mailin/v1`, live in
the install's REST namespaces) routes wp_mail and substitutes its configured
sender. The alert emails date the changeover: 13:31 UTC on 2026-08-16 they came
from `wordpress@`, and by 23:54 the same job's mail came from `newsletter@`.

So the address was never the defect. **The display name was**: the received
message carried a bare address and no name, beside a subject that leads with
the brand. 2.20.77 sets `From: AskTheRecruiter Trackers
<newsletter@asktherecruiter.com>` plus `Reply-To: info@asktherecruiter.com`.
Same mailbox the digest sends as through `DIGEST_FROM`, because a From on any
other mailbox breaks DKIM and SPF alignment and makes deliverability worse
rather than better.

**Whether Brevo lets that header through is a measurement, not a belief.** The
plugin already replaces the address, so it may replace the whole line, and a
header we set that is silently discarded is worse than no header because the
file then looks configured. The check is one Gmail search of a received
confirmation:

```
from:Trackers newer_than:2d in:anywhere
```

`Trackers` appears in the display name and in no address on this domain, so a
hit means the header survived and a miss means Brevo overwrote it.

**RESULT, measured 2026-08-17 against the deploy of 2.20.77: it did NOT
survive. Brevo replaces the whole From line, not only the address.** A real
confirmation sent from the live form after the deploy still arrived as a bare
`newsletter@asktherecruiter.com` with no display name.

Two controls make that a fact rather than an absence of evidence, and rerun
them before trusting a future negative:

| Search | Result | What it proves |
|---|---|---|
| `from:Trackers` | nothing | our display name is not in the received From |
| `from:UpdraftPlus` | matches | `from:` DOES match display names, not just addresses |
| `from:Backed` | nothing | `from:` does NOT leak into the subject line |

Without the second and third rows the first is worthless, because "no hit"
would equally mean "the operator cannot see display names".

**So the only lever that changes what a reader sees is the Brevo dashboard.**
Set the sender name there. `alt_digest_from_header()` stays as it is: it states
the intended identity in code, it costs nothing while the relay overrules it,
and it becomes live the day the relay changes, which the whole Brevo coupling
is designed to allow. Deleting it would silently hand readers `WordPress
<wordpress@...>` on that day.

Do not try a different header, do not add a `wp_mail_from_name` filter hoping
to win a race with a plugin that replaces `wp_mail` wholesale, and do not
change the address to something Brevo will accept: an unaligned From is a worse
outcome than an unnamed one.

**Never put an emoji or any graphical character in that display name.** Gmail
treats one there as interface spoofing, and the display name is the single
placement with a documented hard block. `tests/test_digest_link_identity.py`
holds that, by codepoint rather than by a list of characters.

### The email design has one rule: it must survive a forward

`railway/digest_layout.py` owns everything about how the message looks. The
site still composes every figure and every entry through its own endpoints,
and the layout module is not allowed to derive one.

**Gmail and most webmail delete `<head>` and every `<style>` block when a
message is forwarded or quoted.** A digest read by recruiters and journalists
gets forwarded constantly, so a design that lives in a stylesheet is a design
that exists only in the first inbox it reaches. Everything is therefore inline
on the element, the message carries no style block at all, and the layout is
nested presentational tables because Outlook on Windows draws mail with Word,
which has no flexbox, no grid and no CSS positioning. The width is
`width="100%"` capped by `max-width:600px`, so it is fluid on a phone with no
media query, because media queries die on a forward too.

`tests/test_digest_email_layout.py` deletes the head and every style block and
asserts the message is byte for byte the same one. If you add a style block,
a class, a media query or a flexbox rule, that test fails and it is right.
`assert_message_is_clean` in `digest_transport.py` already refuses `<style>`
outright, along with every tag or attribute that fetches from a server, so
there is no image, no pixel and no CSS `url()` to add either. Do not weaken
that check to make a design fit.

Two things this cannot check from a runner: how Outlook 2016 and Gmail's own
renderers actually draw it, and how a client that inverts the message treats
the palette. The palette is checked for 4.5:1 upright AND inverted by
arithmetic, and every colour is declared rather than inherited, but a real
client test is an owner step with a real inbox.

### Changing provider is one variable

`DIGEST_TRANSPORT` is the whole switch, and the seam lives in
`railway/digest_transport.py`.

| value | what it uses | what it needs |
|---|---|---|
| `dryrun` | nothing. Prints the message. | nothing. The default |
| `resend` | Resend's HTTP API | `RESEND_API_KEY` |
| `smtp` | any SMTP relay: Brevo, SES-SMTP, Postmark, Mailgun | `DIGEST_SMTP_HOST`, `DIGEST_SMTP_USER`, `DIGEST_SMTP_PASSWORD`, optional `DIGEST_SMTP_PORT` |

The `smtp` path is the reason there is no Brevo client and no SES client:
nearly every provider speaks SMTP, so switching to one is four secrets and no
code. SES's own HTTP API is deliberately not built. It would need AWS request
signing to reach a service that SES-SMTP already reaches, and speculative code
nobody has run is not a saving.

### What it costs, and the honest caveat

**Provider pricing moves. Re-check before deciding anything on these numbers.**
Read on the dates given, from the providers' own pricing pages.

| provider | free tier | paid | verified |
|---|---|---|---|
| Resend | 3,000 emails/month, **capped at 100 per day** | Pro $20/month for 50,000 | 2026-08-14, resend.com/pricing |
| Amazon SES | $200 of new-account AWS credit, 12 months | **$0.10 per 1,000** a la carte, no monthly minimum. Essentials $0.16 per 1,000 | 2026-08-14, aws.amazon.com/ses/pricing |
| Brevo | a daily-capped free tier, widely quoted at 300/day | tiered monthly | NOT verified from this session; the pricing page did not render. Check it yourself before relying on it |

Read that as: **at any list size this tracker has now, every free tier is free,
and the choice does not matter yet.** Two things would change it.

- **Resend's 100 per day cap bites before its 3,000 per month cap does.** A
  daily digest to 150 confirmed subscribers exceeds the free plan on day one
  while using 4,500 of a 3,000 monthly allowance. Watch the daily number in
  `ops_status.py [4c]`, not the monthly one.
- **SES is roughly 10 to 20 times cheaper per email at volume**, and that is
  the reason to move, once the volume exists. It costs an AWS account and a
  written request to leave the SES sandbox, which is a real afternoon. Do it
  when the bill justifies it, and reach it through `DIGEST_TRANSPORT=smtp`.

At $0.10 per 1,000, a weekly digest to 1,000 subscribers is about **$0.005 per
send and $0.02 a month**. The relay is not going to be what this project spends
money on.

### Bounces and complaints

`POST /wp-json/layoffs/v1/digest-webhook` handles them. It is not key gated,
because a provider cannot send our key. It **fails closed when no credential is
configured**, and it supports **two providers at once, chosen by what the
request carries** rather than by a setting, so a migration does not need a code
change and cannot silently stop processing bounces because somebody forgot to
flip a variable.

| provider | how it authenticates | what you configure |
|---|---|---|
| Brevo | a shared token in a request header. **Brevo does not sign webhooks** | `ALT_DIGEST_BREVO_WEBHOOK_TOKEN` |
| Resend | Svix HMAC signature over the body | `ALT_DIGEST_WEBHOOK_SECRET` |

A **hard** bounce sets the row to `bounced`; a **spam complaint** or an
unsubscribe sets it to `unsubscribed`. Both stop sending at once and both carry
`unsubscribed_at`, so the 30-day retention purge erases them on the same
promise as any other departure. A **soft** bounce changes nothing: dropping
someone because their inbox was full for an hour is data loss dressed up as
hygiene. `blocked` also changes nothing, on purpose - that is Brevo refusing to
send to an address on ITS blocklist, which is a consequence of an earlier
suppression and not new evidence about the mailbox.

#### Arming it under Brevo

**Read this first: Brevo does not sign its webhooks.** No HMAC, no signing
header, no JWT (checked against Brevo's own "Secure webhook calls" page,
2026-08-15). There is nothing to verify the body against, so the endpoint
cannot be as strong as the Resend path is, and that is the provider's property
rather than a gap in this code. The strongest thing Brevo offers is a shared
secret in a header, which is what this uses. Treat that token as a password:
it is replayable by anyone who ever sees one request, and TLS is doing all of
the confidentiality work.

1. **Generate a long random token** and put it in `wp-config.php`:
   `define('ALT_DIGEST_BREVO_WEBHOOK_TOKEN', '<48+ random chars>');`
2. **Create the webhook in Brevo**, Transactional, URL
   `https://asktherecruiter.com/blog/wp-json/layoffs/v1/digest-webhook`, and
   subscribe to `hardBounce`, `softBounce`, `spam`, `unsubscribed`, `blocked`
   and `invalid`. Brevo spells events one way when you SUBSCRIBE (`hardBounce`)
   and another way in the payload it then DELIVERS (`hard_bounce`); both
   spellings resolve, so do not be alarmed by the mismatch.
3. **Attach the token.** Either the webhook's bearer token
   (`"auth": {"type": "bearer", "token": "<token>"}`) or a custom header named
   `X-Alt-Webhook-Token`. **If the bearer token 401s, switch to the custom
   header** - Apache with PHP as CGI strips `Authorization` before PHP ever
   sees it, and on this host that is a live possibility. A wrong token and a
   stripped header produce the identical 401, which is exactly why both are
   accepted.
4. **Never put the token in the URL**, though many guides suggest it. Web servers
   log the full request line, so a secret in a path or query string is written
   permanently to a file we do not control. A test enforces this.
5. **Leave `batched` OFF.** Brevo's batched payload shape is not documented;
   all three plausible shapes are accepted here defensively, but none of them
   has been seen from a real delivery.

Optional extra hardening, not built and not checked: allowlist Brevo's
published sending CIDR ranges at the host. Their list is behind a page that
returned 403 to the session that wrote this, so it is a suggestion rather than
a verified step.

To rotate the token: change it in Brevo first, then in `wp-config.php`. The gap
between the two drops bounces for its duration, which is harmless and
self-correcting.

Until the webhook is armed, bounce handling is UNKNOWN rather than working, and
`ops_status.py [4c]` will report `bounced 0` because nothing has told us
otherwise. That is a real gap, not a passing check. **A 200 from the endpoint
is not proof it works either** - the honest test is to send to Brevo's own
bounce simulator address and then read the subscriber row.

### Two senders, one list

The built-in `wp_mail` cron still exists and still works. It stands down
automatically whenever the external relay has claimed a tier within
`ALT_DIGEST_CLAIM_HOURS` (36), and it resumes by itself if the relay stops
running. Independently of that lease, **both senders read one definition of
who is due** (`alt_digest_due_rows`), which excludes anyone already sent to
inside the current period. So even two senders racing in the same minute cannot
put two copies in one inbox. Do not add a recipient query anywhere else.

### The public edition archive

Every edition that goes out is kept forever at
`/ai-layoff-tracker/editions/<tier>/<slug>/` (`weekly/2026-W33`,
`daily/2026-08-18`), listed at `/ai-layoff-tracker/editions/` in three
sections, one per stream. `includes/digest-archive.php` owns all of it.

**It archives the COMPOSED CONTENT, never a rendered message.** Capture re-runs
the three composers at `send_id = 0`, so the stored copy cannot carry a click
URL and never sees a recipient; `alt_edition_public_safe()` then checks it
against an allowlist of URL path shapes and query keys, on the way in and again
on the way out. A section that fails is not archived and not rendered, and the
log names the RULE, never the value. Never archive anything `build_message()`
assembled: that is where the unsubscribe token lives.

**It is populated at COMPOSE time and published at SEND time.** Both senders
call `alt_edition_capture()` where they compose and `alt_edition_publish()`
where they record the send, so a preview, a dry run, a `DIGEST_TEST_TO` send
and a run with nobody due all leave nothing public.

**Weekly is indexed, daily is not.** One setting,
`alt_edition_tier_indexable()`. Do not hard-code that decision anywhere else:
the robots filters, the canonical and `/layoff-editions-sitemap.xml` all read
it. Daily editions keep their permanent URLs and are linked from the index, so
nothing breaks; they are simply not offered to the crawler, because ~365
near-identical pages a year is the profile Search Console is already refusing
on this site.

**A published edition is IMMUTABLE.** If a figure in a sent edition is later
revised, do NOT edit the archive. Attach a dated correction:

```bash
curl -s -X POST "$WP_SITE_URL/wp-json/layoffs/v1/edition-correction" \
  -H "X-Layoff-API-Key: $WP_API_KEY" -H "Content-Type: application/json" \
  -H "User-Agent: AiLayoffTracker/1.0 (+https://asktherecruiter.com)" \
  --fail-with-body -d '{"freq":"weekly","slug":"2026-W33","note":"The US figure of 5,000 was revised to 7,240 on 2026-09-02 after three late WARN notices."}'
```

The note renders above the edition; the edition's own text never changes.

### The digest is sending nothing, or the wrong thing

- **The cron minutes are :07 and :37, not :00 and :30, and that is deliberate.**
  GitHub queues every repository's on-the-hour schedule at once and documents
  that those are the most delayed; measured 2026-09-06 to 2026-09-11 the
  `0 10 * * *` daily tick started at 13:56 UTC every day and the Monday
  `30 11 * * 1` tick at 16:36. Only the minute moved (2026-09-11); the hours,
  the DST pairing and the slot guard are unchanged, and a run that still starts
  more than an hour late prints `LATE TICK: scheduled HH:MM UTC, started HH:MM
  UTC` in its log. Do not move them back to the hour for tidiness.

- **`credential=REJECTED`, or nothing is arriving at all**: the relay is
  refusing us. See "The digest cannot authenticate" immediately below. Note
  that this is NOT the same as a stale row: a rejected credential now reports
  itself on the very next run, whether or not anybody was due.
- **`digest_mailer` reads `degraded` with `<freq>: NOT SENT`**: that tier was
  NOT delivered, because the site could not be read at all - five bounded
  attempts over about three minutes, and the detail names what answered
  (almost always `HTTP 503`, the deploy maintenance window). **Nothing was
  claimed and nobody was stamped, so the next scheduled run repeats the
  period**; one of these after a deploy is a non-event and the row goes green
  again on the next run. What to do: nothing, unless it repeats. Two or three
  in a row means the host is not merely deploying - check the site is up
  (`ops_status.py [1]`), then the sibling repo's `host-watch` issues. The run
  itself is GREEN on purpose (exit 3, mapped to a warning in `digest-send.yml`)
  because an outage that manufactures red runs manufactures CI alerts nobody
  can act on; this health row is the signal instead. Do NOT answer a repeat by
  widening the retry count.
- **`digest_mailer` is STALE in `ops_status.py [2]`** (3-day ceiling): the
  sender stopped completing. Check `digest-send.yml`'s last run, then the WP
  cron, and remember the health row is stamped on COMPLETION so a fatal
  mid-run leaves it stale on purpose.
- **A section is missing from the email**: that is the design. The site's own
  `/aggregate` composed nothing for that period, so the digest omits it rather
  than printing a zero it cannot stand behind. Check the endpoint before
  changing the sender.
- **A run printed `REFUSED to send`**: composition produced a message that
  breaks the published privacy note (an image, a remote fetch, a missing
  unsubscribe header). That is a defect in this repo, never a provider
  problem, and it is not retried. Fix the composer.
- **A whole tier got nothing on one day of the week**: read the run log for
  the tiers it opened with. `digest-send.yml` runs once a day and
  `resolve_freqs()` decides which tiers go out inside it: daily every day,
  weekly as well on a Monday, as two independent passes. A log that names one
  tier on a Monday is the 2026-08-17 defect returning. Do NOT answer it by
  adding a second cron line. One schedule is the point, and the fix belongs in
  `resolve_freqs()`.
- **Subscribers are vanishing without complaining**: check whether a GET can
  write the row again. `alt_digest_unsubscribe()` must render a page on GET
  and write only on POST, and the marker that tells a reader's button apart
  from a provider's one-click POST must be read from `$_POST` alone. A GET
  that unsubscribes is invisible: a corporate link scanner fetches the URLs in
  a delivered message, the reader never learns their subscription stopped, and
  nobody files a complaint. Do not put an unsubscribe link back into the
  confirmation email's body either. The `List-Unsubscribe` header covers every
  client that offers a stop button.
- **Somebody who takes two tiers got one email on a Monday**: the per-period
  guard has gone back to being shared. It must read
  `alt_digest_last_sent_column($freq)`, so `last_sent_daily` and
  `last_sent_weekly` each keep their own clock. A single `last_sent_at` lets
  whichever pass runs first hide every subscriber from the second, which is
  the same silence in a different shape.

### A subscriber route is 404ing (`ops_status.py [1c]`)

**What you are looking at.** One of the only two links a reader is ever given
is not answering on the deployed site:

    /blog/ai-layoff-tracker/confirm/<token>
    /blog/ai-layoff-tracker/unsubscribe/<token>

**Do the unsubscribe first if you have to choose.** A dead confirm link means
a list that stays empty. A dead unsubscribe means mail people cannot stop
receiving, and that produces spam complaints instead of unsubscribes. Complaint
rate is what ends a sending domain, and the `List-Unsubscribe-Post` header on
every message we send promises Gmail and Yahoo a working POST endpoint.

**A 404 here is decidable, and that is deliberate.** No handler in
`subscribe.php` answers a bad token with a 404. An unknown, expired or already
used token redirects to `?alt_dg=expired`, and a one-click POST for a token
that matches nothing answers a bare 200. So a 404 means the ROUTE did not
resolve. It never means the token was rejected. The two are different defects
with different fixes, and `tests/test_subscriber_routes_live.py` pins the
property that keeps them apart.

**In order:**

1. `python3 railway/subscriber_routes.py`. It names the failing shape, needs no
   key, and draws a probe token that cannot be any subscriber's.
2. Check `alt_digest_public_route_dispatch()` is still hooked on
   `parse_request`. That hook is why the route works on the first request after
   an FTP upload. **Do not answer a 404 by adding a rewrite rule.** A rule only
   exists once the table is flushed, FTP deploys bypass every hook that would
   flush it, and the window where the rule is missing is a window where a real
   reader's confirmation link 404s.
3. Check the deploy landed at all: `ops_status.py [1]` and `[1b]`. A half
   uploaded plugin serves the old `subscribe.php`, and the old one did not have
   this route.
4. Re-run the probe until it reads PASS. **UNKNOWN is not a pass**: a probe
   that never reached the host has told you nothing.

**Never answer this by weakening the handlers.** The per-tier guards
(`last_sent_daily` / `last_sent_weekly`), the RFC 8058 headers, and the rule
that a GET asks while only a POST writes are all load bearing.

### The digest cannot authenticate (`credential=REJECTED`)

**What you are looking at.** The relay refused `DIGEST_SMTP_USER` /
`DIGEST_SMTP_PASSWORD` (or `RESEND_API_KEY`). It is a settled fact, not a bad
minute: it fails identically on the next run, and **only the owner can clear
it**, because clearing it means rotating a secret. Nothing in this repo touches
a credential.

**Where it shows up**, in the order a person meets it:

1. `ops_status.py [4c]` prints `credential REJECTED` with the relay's own reply
   and sends you here. That is the session-start signal.
2. `digest-send.yml` exits 2, which reddens the run, which mails the owner
   through the ordinary `ci_alert.py` path.
3. The `digest_mailer` health row reads `degraded` with `credential=REJECTED`
   in the detail, so the health page shows it too.

**Do this:**

1. Rotate the credential at the provider (Brevo: SMTP & API -> SMTP keys) and
   paste the new value into the `DIGEST_SMTP_PASSWORD` repository secret.
   Paste the key ONLY, with no surrounding whitespace and no `smtp-relay`
   prefix. A bad paste is the most common cause and looks identical to a
   revoked key from here.
2. Prove it **without emailing anybody**: run `digest-send.yml` by hand with
   `verify_only` set to `1`. That connects, authenticates, hangs up, and stops.
   It reads no recipient, builds no message, stamps no `last_sent` column and
   writes no health row. A green run means the credential is good.
3. Let the next scheduled run send normally. Do not force a catch-up send: the
   per-tier guard in `alt_digest_last_sent_column()` is what stops a second
   copy reaching somebody, and reaching around it is how a list gets mailed
   twice.

**Do NOT** answer this by widening what counts as a pass. The four states are
distinct on purpose and the distinctions are the whole guard:

| State | Means | Run |
|---|---|---|
| `OK` | the relay accepted us | green |
| `REJECTED` | the relay refused us. A human must rotate a secret | **red, exit 2** |
| `ABSENT` | nothing is armed. Dormant by design | green |
| `UNKNOWN` | could not be established: relay unreachable, no user set, a provider with no check | green, and **not a pass** |

In particular: a missing key must never become a red run (that is how red runs
stop meaning anything), an unreachable relay must never be read as REJECTED (it
would send the owner to rotate a secret that was never broken), and UNKNOWN
must never be recorded as `ok`.

**Why the check exists at all.** Between 2026-08-17 and 2026-08-19 the armed
Brevo credential was answering `535 5.7.8` and every scheduled run was green.
The credential path was only walked when there was a message in hand, the list
had nobody due, and `0 sent of 0 eligible` is a true and complete description
of such a run. The mailer's health row recorded `ok` each day. The only runs
that touched the relay were manual test sends, which stay out of the health
ledger on purpose. So every automatic signal was green and the fault was three
days old before anybody looked. Every run now logs in before it reads a single
recipient, and the health row carries the credential state beside the counts.

### Changing any copy in the signup (READ THIS FIRST, it has broken four times)

**The bar.** Everything from the signup's heading to its Subscribe button has
to fit one 812px phone screen after a reader follows the hero button's
`#alt-digest` jump. The jump pays a 92px anchor offset, so the real budget is
about 720px from the top of the block, on both the tracker and a blog post.

**The one command.**

```bash
python3 railway/signup_fold.py            # measure, print the per-element breakdown
python3 railway/signup_fold.py --record   # ... and stamp it, once you are happy
```

It renders both fixtures in headless Chrome and prints what every part of the
block costs. `--record` writes `railway/signup_fold_stamp.json`, which is a
hash of the copy above the button plus the figures it measured. It REFUSES to
record a surface that clears the fold by under 80px, because a Mac renders
these fixtures 34 to 49px shorter than the CI runner does and "it fits by
2.3px" is a sentence this component has already shipped once.

**What goes red, and when.** `tests/test_signup_fold_stamp.py` needs no browser
and runs in a millisecond: it fails the moment the copy stops matching the
stamp, locally, before the push. The real pixel bars are still
`tests/test_digest_route_is_findable.py` and
`tests/test_signup_reaches_landing_pages.py`, they still need Chrome, and they
are still the authority. The stamp only stops you reaching them by surprise.

**Where the height actually is** (375x812, tracker, measured at 2.20.76):
intro 108px, the three consent rows 172px, the frequency row 68px, the email
row 70px, and about 100px of heading, padding and gaps. The intro is the only
one of those written rather than laid out, which is why it is the one that
breaks. **Below the Subscribe button the budget ends**, so the tracking
disclosure and the privacy note are free: that is why they live there and why
moving prose back up into the intro is not a neutral edit.

**Do not answer a fold failure by raising 812.** It is an iPhone viewport, not
a preference.

## The site moved host: replay what was written after the export

A hosting move copies the database at one instant and switches traffic at a
later one. Every row, health post and tip written to the OLD host in between
is on a machine that is about to be switched off, and nothing in this repo
sees it go: the collectors reported success, the rows existed, and the new
host simply never had them. On 2026-09-07 that window ran from the export to
the evening cutover and took at least one published row (The Trade Desk,
posted by news-catchup at 15:09 UTC) and the health rows of every weekly job
that ran that Monday (TECHLOG 2026-09-12).

So a move is not finished when the site answers from the new origin. Finish
it with this, on the SAME day, before the old host is cancelled:

1. Note the highest row id and the newest `checked_at` on BOTH hosts
   (`/query?sort=newest&per_page=1`, `/source-health`). A gap is the size of
   the loss; write the number in TECHLOG even when it is zero.
2. Re-run the collectors whose windows still cover the gap, through the
   machinery, never by hand: `news-catchup.yml` (14 days of news),
   `warn-import.yml` (a full re-upsert), `edgar-history-sweep.yml`.
3. For anything the windows no longer cover, submit the source link through
   the contact page tip form; `process-tips.yml` feeds it to the extractor
   with every guard. Never post a row directly.
4. Expect `ops_status [2]` to show the weekly jobs STALE until each has run
   once on the new host. That is the trace, not a breakage; do not silence it.

## Back up the subscriber list (addresses + consent records)

**State today: DISARMED.** `ops_status.py [9b]` says so at session start, and it
will keep saying so until the owner does the four steps below. That is a known
open gap, not a fault, and it is deliberately his call: it involves a private
key that must not be lost.

**Why this is not part of the weekly export.** The weekly job publishes to a
GitHub Release in a PUBLIC repository, so `wp_alt_subscribers` can never be in
it, and the exclusion is structural on both sides. The subscriber backup is a
separate route with a separate promise: **the host seals it before it answers**,
so nothing that touches the file afterwards can read it. Full design in
docs/RECOVERY.md section 2.

### Arming it

```bash
# 1. Generate the keypair. The PRIVATE half never leaves this machine, never
#    enters the repository, and never enters a runner.
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 \
    -out ~/.ssh/atr-subscriber-backup.key
chmod 600 ~/.ssh/atr-subscriber-backup.key

# 2. Put the PUBLIC half where the plugin ships it from.
openssl pkey -in ~/.ssh/atr-subscriber-backup.key -pubout \
    -out wordpress-plugin/ai-layoff-tracker/data/subscriber-backup.pub.pem

# 3. Bump the plugin Version: and ALT_VERSION, commit, merge. The deploy
#    workflow FTPS-uploads it. Verify the deploy is green before step 4.

# 4. Prove it, then use it.
python3 railway/subscriber_backup.py --status
python3 railway/subscriber_backup.py --pull
python3 railway/subscriber_backup.py --open ~/Backups/atr-subscribers/<newest> \
    --key ~/.ssh/atr-subscriber-backup.key
```

**Then back up the private key somewhere that survives losing this Mac.** A
password manager entry is fine. An encrypted blob nobody can decrypt is not a
backup, and that is the one failure this design cannot detect for you.

### Running it, once armed

`python3 railway/subscriber_backup.py --pull`. It writes one sealed file per run
to `~/Backups/atr-subscribers`, mode 0600. It refuses any destination inside the
checkout. Run it before the host migration and after any large signup week.

### Restoring

`--open <file> --key <private> --out <path>` writes JSON Lines of every column
of `wp_alt_subscribers`. Loading them back into a fresh install is a MySQL
insert and is **not drilled** - the same open gap the layoff-row restore drill
records for its own insert path, and for the same reason: there is no throwaway
WordPress here.

### Things that will look like a problem and are not

- **`--status` returns 503 `alt_sbk_disarmed`.** Correct. No key is deployed, so
  the route does not read the table at all.
- **`--verify` says PASS and you want to know if it really opens.** It does not
  answer that, on purpose, and it says so. Only `--open` does.
- **The drill workflow says UNKNOWN.** The runner had no `php` or no `openssl`.
  UNKNOWN is not a pass; look at why the image changed.

### Things that are a problem

- **`--status` says the host is sealing to a key this repository does not vouch
  for.** The public key on the host is not the one committed here. Either a
  deploy raced, or somebody changed it. Do not pull until it matches: a backup
  sealed to an unknown recipient is one nobody can open.
- **`alt_sbk_unpinned_column`.** The subscriber table gained a column nobody has
  reviewed. Read the schema first. Then add it to `alt_sbk_columns()` and to
  `COLUMNS` in `railway/subscriber_backup.py`, which a test asserts agree. Do
  not widen the check.

## The blog reading surface (and how to move it out of this plugin)

**What ships today.** `wordpress-plugin/ai-layoff-tracker/assets/blog-reading.css`
plus `includes/blog-typography.php`. The include gates on `is_singular('post')`
and every selector in the stylesheet is additionally scoped `body.single-post`,
so nothing it does can reach the tracker, the health page, the sources page or a
`layoffs` permalink.

**Say the awkward part when asked.** This is a tracker-named plugin styling the
site's ARTICLES. It lives here only because the plugin's FTPS deploy is this
project's only write channel to asktherecruiter.com. It is not where it belongs.

**Moving it to its proper home** (needs wp-admin, so a human does it):

1. Appearance > Editor > Styles > the pencil icon > **Additional CSS**.
2. Paste the contents of `assets/blog-reading.css`, minus the `body.single-post`
   scoping if you prefer, though leaving it is harmless and safer.
3. Add the two `@font-face` rules that `alt_blog_reading_font_css()` builds,
   pointing at the active theme's own Vollkorn files.
4. Delete `includes/blog-typography.php`, drop its `is_readable` block from
   `ai-layoff-tracker.php`, delete `assets/blog-reading.css`, and delete
   `railway/tests/test_blog_reading_surface.py` (its fixture describes CSS that
   would no longer be in this repo). Bump the version and deploy.

A child theme is the better home still, because Additional CSS is also
database-held and therefore invisible to every grep, which is the exact property
that made the two defects in TECHLOG 2026-08-15 so hard to find.

**Three stylesheets fight for this page and NONE of them is on the filesystem.**
When something on a post looks wrong and no file explains it, walk the CSSOM
rather than grepping:

```js
for (const s of document.styleSheets) {
  const n = s.ownerNode;
  console.log(s.href || 'INLINE<' + n.tagName + '#' + n.id + '.' + n.className + '>');
}
```

The three that matter, by id:

| id | Where it is stored | What it does to articles |
|---|---|---|
| `wp-block-library-inline-css` | a `wp_add_inline_style('wp-block-library', ...)`, so a WPCode PHP snippet or the theme's functions | `.entry-content p/h2/h3` sizes AND `margin: x 0 y !important`, which is what un-centres the headings |
| `global-styles-inline-css` | Site Editor > Styles > Additional CSS, in the `wp_global_styles` post | under 782px, zeroes the `.alignfull` negative margins, so the gutters stack to 78px |
| `wpcode-css-snippet` (class, no id) | WPCode plugin, `wpcode` CPT rows | pins `max-width:100%!important` on containers and on `blockquote` |

**If a heading goes flush-left again**, something re-introduced a `margin`
shorthand on a constrained child. Never answer it by widening the column;
`test_blog_reading_surface.py` fails on the shorthand in our own file and
`test_every_heading_shares_the_paragraph_left_edge` fails on the rendered
result.

**If the phone column collapses again**, re-measure the ancestor chain before
changing anything:

```bash
python3 railway/reader_freshness.py     # first: is the reader even on this build
```

then walk `getBoundingClientRect()` and `paddingLeft` from a paragraph up to
`body`. Three paddings that do not cancel is the signature.

## Research pointers
- WARN scraping: https://github.com/biglocalnews/warn-scraper (Big Local News)
- GDELT DOC 2.0 API: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ (keyless; ~gentle rate limits, 429s happen)
- SEC EDGAR full-text search: https://efts.sec.gov/LATEST/search-index?q= (declare a User-Agent per SEC policy)
- Extraction model: `google/gemini-2.5-flash-lite` via OpenRouter (openai SDK, `base_url` override) — see `railway/extractor.py`.
  Classification is PINNED separately to `google/gemini-2.5-flash-lite` (`OPENROUTER_CLASSIFY_MODEL`; it no longer follows `OPENROUTER_MODEL`. Was `deepseek/deepseek-chat` until 2026-09-03 - moved off it on compliance grounds, not a benchmark result; see docs/TECHLOG.md, "DeepSeek was still wired into six live call sites").
  Swapped 2026-08-07 against the news-path gold set (`docs/recall-reference-sets/news-corroborated-2026-08.goldset.json`), 30/30 at 0.388x cost.
  NOTE: if `OPENROUTER_MODEL` is pinned in the Railway environment, the code default does NOT reach the main cron - change it there too.
- Comparable trackers for editorial judgment: technology-sector trackers (crowdsourced), announcement-survey monthly reports, WARN databases by ProPublica/USA Today

## Accepted risks / known limitations (documented, not bugs)
- ~98% of WARN links are state LIST pages — most states publish no per-notice URL
  (UI labels these "(list)"; AZ/KS/DE/ME/KY link per-notice).
- Multi-state remote employers file overlapping counts in several states (disclosed in
  methodology; Monday report flags them).
- WARN filings carry no industry/reason → industry/reason charts reflect SEC+news entries.
- Year/quarter/month SQL uses non-sargable date functions — fine at ~100K rows, revisit
  if the table grows 10×.
- `is_user_logged_in`-gated REST nocache suppression means logged-in admins always see
  fresh (uncached) API data; anonymous visitors may be ≤60s behind.
- FTPS deploys upload files in place (no atomic swap on ChemiCloud), so each deploy has a
  ~30–60s window where a PHP-hitting request can 500 on a truncated file. Supercached
  HTML shields most anonymous traffic; a 500 observed right after a push is this window,
  not an outage — re-check after the deploy run goes green before reverting anything.

## "Tests" timed out (the suite outgrew its wall)

**Do not lower `timeout-minutes` and do not raise it as a first move.** A lower
ceiling makes a slow suite fail sooner, not pass; a higher one silences the
alarm that catches this class. **Measure first** — that is not advice, it is
where the answer has been every time so far.

```bash
cd railway
time python3 run_tests.py --group rest        # everything that does not need a browser
time python3 run_tests.py --group rendered    # the 14 modules that drive real Chrome
```

CI runs those two as parallel matrix jobs, so the wall clock is the larger half,
not the sum. The split is derived from each module's own source (does it import
`cdp`?) and `tests/test_test_groups.py` proves the halves are total and
disjoint, so a module can never fall out of both and stop running unnoticed.

For per-module numbers, run the suite under a timing result class and sort by
module. Every self-timeout in this repo's history has had a real, local cause:

| Date | Cost | Cause |
|---|---|---|
| 2026-08-14 | ~90s/test | `CronWiringTests` did not stub `local_news`; a real 87-query RSS pull with a 1s pacing sleep |
| 2026-08-18 | 20.1s/test, 140.6s | the SAME harness, one table row later: `regional_feeds` + `national_feeds` unstubbed, paying 15.0s + 5.0s of `time.sleep(GAP)` |
| 2026-08-18 | 37.3s | `test_national_feeds` / `test_regional_feeds` set `*_GAP_SECONDS` in the environ, but `GAP` is read at IMPORT time and `test_cost_funnel` imports the collectors first under `discover` |
| 2026-08-18 | 100.8s | `reader_segments()` recomputing one 100-second walk in two tests |

So the checklist is: **a sleep, a network call, or work repeated per test that
belongs per module.** Fix it where it lives. `CronWiringTests` now patches
`time.sleep` and `socket.getaddrinfo` to raise a **BaseException** (an
`AssertionError` is swallowed by `cron.run()`'s own `except Exception` — that
was verified, not assumed), so the next unstubbed source fails loudly in the
test that forgot it instead of quietly buying twenty seconds a run.

If measurement genuinely says the suite is that big, raising the ceiling is a
legitimate answer — but write the measured runtime and the date beside it, the
way the comment in `tests.yml` does, so the next person can see whether it
drifted again.

## The self-healer (draft PRs from red CI — what it may and may never do)

`.github/workflows/self-heal.yml` listens for every workflow completing, and
when one fails on **main** with a NEW, code-shaped cause, it asks Claude (the
pinned `anthropics/claude-code-action`) to reproduce the failure from the run's
log, diagnose it, and open a **DRAFT pull request** with a test-verified fix.
A second, adversarial pass then reviews the draft — re-derives the failure,
tries to break the fix — and posts its verdict as a PR comment.

**The healer MERGES ITS OWN DRAFT when every condition holds** (owner
authorization, 2026-08-14: "a human clicks merge — I want you to click merge,
I'm okay with that"). The click is delegated; the conditions are not, and
every one resolves UNKNOWN to "stay a draft":
1. the forbidden-path guard job passed;
2. the adversarial reviewer's machine-readable verdict is **exactly**
   `SELF-HEAL-REVIEW-VERDICT: LOOKS SOUND` — absent, ambiguous, or any other
   verdict keeps the draft;
3. the diff is source/test files only — **never** `.github/` and never
   anything in `self_heal.FORBIDDEN`;
4. the merged preview runs the offline suite and introduces **no failure main
   does not already have**. That is the honest form of "green except the
   documented live-data reds": a standing red fails both runs and subtracts
   out; anything new blocks the merge.

A blocked merge is a decision, not a failure — the job stays green, comments
on the PR, and leaves the draft for a human.

**What it will never do** (enforced in three layers: the gate in
`railway/self_heal.py`, the action's tool allowlist, and the `guard` job that
diffs the branch after the fact and goes red on a violation):
- never merges, never pushes to main, never dispatches or re-runs a workflow;
- never touches `railway/spend.py`, `railway/headline_incidents.json`,
  `railway/alert_outbox.json`, either hash-pinned lock, `docs/HANDOFF.md`, or
  `self-heal.yml` itself (`self_heal.FORBIDDEN` is the one list);
- never heals the known-expected reds: live-data invariant FAILs (a human
  closes those with `--close-incident`; ci_alert has already emailed them),
  host-outage-shaped failures, cancellations from outside a job (a superseded
  push, a concurrency group), branch/PR reds (they have an author), or the
  alert workflows themselves. The classification is REUSED from `ci_alert.py` —
  one definition, so a failure cannot be healed and classified needs-a-human at
  the same time.

**A SELF-TIMEOUT IS HEALED, and until 2026-08-18 it was not even seen.** A job
killed by its own `timeout-minutes` is reported by GitHub as `cancelled`, not
`timed_out` — character-identical at the conclusion level to a run a new push
superseded. `ci_alert.py` learned that months ago and mails those as **CI
SELF-TIMEOUT**; the healer's job condition said `conclusion == 'failure'` and
had not. On 2026-08-18 "Tests" self-killed at 15m0s on main and **six Self-heal
runs in the next half hour were `skipped`, no PR opened**. Two components
reading one event with two vocabularies, and nothing comparing them.

The discrimination now lives in exactly one place and both call it:
`ci_alert.self_timeout_of_run(repo, run_id)` (reads the job's **check-run
annotations** — a self-killed job has no failed STEP, so `--log-failed` is
empty) and `ci_alert.is_self_timeout_cause(cause)` for a caller holding the
cause string. The workflow's `if:` now admits `cancelled` **because a workflow
expression cannot read annotations** — only the gate step can, so the routine
cancellations are skipped there, by name, with the reason in the log. Do not
put `failure`-only back to save that minute: the saving is the bug. The
healer's own hard limit ("never widen a ceiling, floor, timeout") is what keeps
the fix honest — the answer to a self-timeout is to make the job fit, and
raising the ceiling stays a human's judgement call.

**Budget is structural:** one healer at a time (concurrency group), one open
PR per cause fingerprint (the branch name is the ledger), hard ceiling of 3
open healer PRs.

**To arm it:** add the `CLAUDE_CODE_OAUTH_TOKEN` repository secret (Settings →
Secrets and variables → Actions). Until then every run gates, prints what it
would have done, and exits green with a notice naming the secret.

**To turn the AUTO-MERGE off and keep the drafts** (the one-line kill
switch): set the repository variable `SELF_HEAL_AUTOMERGE_DISABLED=true`
(Settings → Secrets and variables → Actions → Variables). The healer keeps
diagnosing, drafting and reviewing; the click returns to you.

**To disable the whole healer:** set the repository variable
`SELF_HEAL_DISABLED=true` (same page), or delete the workflow file.

**When a heal breaks something** — every auto-merge is ONE squash commit, and
`docs/HEALING-LOG.md` is the revert index (date, workflow, run URL, cause,
PR, merge SHA, files, reviewer verdict; newest first). Revert with
`git revert <merge sha>` from that entry. `docs/TECHLOG.md` carries the
narrative for the same heal under the same date. Both are written
best-effort, AFTER the merge, and can never fail a heal — so an empty stretch
in the log is not proof nothing merged; cross-check
`git log --grep 'self-heal: auto-merged'` on main.

**To test the gate:** `gh workflow run self-heal.yml -f run_id=<a past run id>`
— or locally, `python3 railway/self_heal.py gate --run-id <id> --workflow
"<name>" --conclusion failure`. The gate is offline-tested in
`railway/tests/test_self_heal.py`, including the forbidden-path guard's
red-on-violation exit.

## The VPS watchdog fired (`vps-heartbeat.yml` red, or a `vps:` email)

The owner's Contabo VPS `atr-runner` (Ubuntu 24.04, 6 cores, 11 GB, 193 GB
disk) is the self-hosted GitHub Actions runner for three repositories
(`ai-layoff-tracker`, `talent-intelligence-tracker`, `asktherecruiter-sandbox`),
labels `self-hosted, Linux, X64, contabo`, runner names `atr-runner-<repo>`. A
box that is down does not fail a job. Every job on the `contabo` label QUEUES,
and every surface in this repo reads "no run happened" as "nothing is wrong".
Two workflows turn that silence into a signal:

| workflow | runs | reads | red when |
|---|---|---|---|
| `vps-heartbeat.yml` | ON the box, every 30 min | disk, memory, load, swap, `systemctl is-active actions.runner.*`, `/var/run/reboot-required` | `/` under 15% or under 20 GB free; any runner service not `active` |
| `vps-watch.yml` | OFF the box (ubuntu-latest), hourly | `gh api repos/<repo>/actions/runners` for all three repos; the heartbeat's newest run | never red for a fault (it mails instead); exit 3 on a GitHub API error, which is UNKNOWN |

A pending reboot, a high load or swap in use is a notice in the run summary,
never a failure.

**Fault conditions and their dedupe keys** (`railway/vps_watch.py`, mailed
through `ops_notify`, ledger `railway/alert_state.json`, one email per key and
RECOVERED once):

- `vps:offline:<repo>`: that repo's `atr-runner-*` runner is not `online`, or
  no runner with that prefix is registered at all.
- `vps:heartbeat-stale`: the heartbeat's newest run started more than two hours
  ago, or its latest completed run did not succeed, or it has never run.
- A red heartbeat run is ALSO mailed by `ci-alert.yml` under its own
  `vps-heartbeat:main:<fingerprint>` key, carrying the actual assertion (which
  floor, which service).

**What is automatic, and what is not.** The owner asked whether the watchdog
can "use the cloud to fix it". Honestly:

- Automatic: the deduped email, the RECOVERED email, the red run in the Actions
  tab, and the open alarm printed by `ops_status.py [4b2]` at the next session
  start.
- NOT automatic: any remediation. No workflow can reboot the box or restart a
  service, because nothing in GitHub holds an SSH key to it and the only agent
  on the box is the runner that is dead. The self-healer (`self-heal.yml`) only
  opens draft PRs for CODE-shaped failures on main; a dead box is not one and
  it has no way onto the box either. A Claude session cannot be started by a
  workflow to go and fix it today.
- The place these alerts get READ is the owner's own morning-routine Claude
  session once he signs in on the VPS. Until then, the fix is by hand:

| fault | what to do |
|---|---|
| box unreachable (every repo `vps:offline:*` at once, heartbeat stale) | Contabo customer panel: reboot, or open the VNC console and look at it |
| one repo offline, box up | `ssh` in, `cd ~/runners/<repo>`, `sudo ./svc.sh status`, then `sudo ./svc.sh start`; if the runner was removed from the repo, re-register it with `./config.sh` |
| disk floor | the heartbeat summary names the usage; clear `~/runners/*/_work/`, `docker system prune`, old journals (`journalctl --vacuum-time=7d`), then rerun the heartbeat by dispatch |
| reboot pending | notice only; reboot from the panel at a quiet hour. The runner services are enabled and come back on boot |

**Wiring.** `vps-watch.yml` needs `RESEND_API_KEY` and `OPS_MAIL_TO` like every
ops workflow, plus one thing the others do not: listing a repository's runners
is an admin-scoped read, so the workflow's own `GITHUB_TOKEN` cannot see the
OTHER two repos' runners. Add a fine-grained PAT as the `VPS_WATCH_TOKEN`
secret with Administration: read on the three repos. Until it exists, those
readings are UNKNOWN (exit 3, no mail), never a pass. Do not "fix" an UNKNOWN by
treating it as online.

**Do not** widen the two-hour ceiling to quiet a stale heartbeat: the heartbeat
runs every 30 minutes, so two hours is already four missed ticks. If the
heartbeat is stale because a long sandbox job holds the runner, that is the
runner being starved, which is worth knowing.

## Company page dates (lastmod, "Last updated", dateModified) look wrong

Source: `includes/company-content-date.php`. Each company keeps a signature of what its page shows (never `updated_at`) and the date it last changed, in ONE option, `alt_company_content_state` (autoload off, about 8,000 entries). First sighting takes the newest honest content date, never today. A changed signature takes today (UTC). An unchanged one keeps its date.

- Many URLs share a recent date: a displayed field really changed for them (check the corrections log). A bulk `updated_at` touch alone cannot do this.
- A changed page kept its old date: two simultaneous requests rewrite the whole option and one change can be lost; it corrects at the next change. Not a wrong "today".
- To rebuild from scratch: delete the option. Every company then returns to its honest baseline date on the next read (never today). Do not delete it to "refresh" dates.

## Report page dates (sitemap lastmod, dateModified) look wrong
Month dates come from `alt_report_months_lastmod()` (includes/report-content-date.php), state in option `alt_report_content_state` (per month: signature of displayed row fields, date it last changed). A year, quarter or archive takes the newest of its months. `updated_at` is never read. If every report suddenly shows today, the option was deleted and rebuilt (first sighting uses the newest created/announcement/layoff date, capped at today); check the option exists. Same single-option race note as `alt_company_content_state`.
