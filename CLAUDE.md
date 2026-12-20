# AI Layoff Tracker: orientation for Claude Code

> **RULES CHANGED 18 Dec 2026 11:16 Amsterdam (Dk).** Only the five rules in [dk-forge/todo ASKTHERECRUITER.md](https://github.com/dk-forge/todo/blob/main/ASKTHERECRUITER.md) apply: 1) close before you open (every PR links its card with "Refs #N", the card closes only after the fix is live in production with proof, 2 closed per card opened); 2) merge needs green CI and the other agent's review, never your own PR; 3) production needs a ready rollback and a check after; 4) ask Dk first only for production data deletes, money, database plan changes, restarting the job import; 5) never close the lawyer cards ("Legal after revenue"). Any older rule, rule number, priority order or open-PR cap in this file (including the 25-open-PR cap) is superseded.

> **INDEPENDENT REVIEW IS PROVIDER-NEUTRAL (Dk 20 Dec 2026).** A genuinely independent Codex, ChatGPT or Claude reviewer satisfies the review rule; Claude is never mandatory, and nobody reviews or merges their own work. The reviewer approves the exact head by commenting `<!-- independent-review:v1 sha=<head> verdict=approved reviewer=<provider>[:<session>] -->` (the legacy `claude-review:v1` stamp still counts). `independent-review.yml` turns that into the commit status `independent-review`, which the merge train reads with every other check; a new push voids it. Limit: every agent comments through one GitHub account, so `reviewer=` is self-declared; the author comes from the PR body and branch prefix, and the gate catches mistakes and same-provider self-review, not a session that lies. All CI, security and rollback gates still apply. The merge train lists `independent-review` under `required_statuses`: a head without that status is not started, never merged. The gate runs on `pull_request` from the PR branch's own copy of the workflow file, so a PR that edits the gate is judged by its own edit; review gate-file changes by hand. Detail and tests: `railway/independent_review.py`, `railway/tests/test_independent_review.py`.

**Shared rules** (one page: priority order, proof, merge, who asks Dk) live once in [dk-forge/todo docs/UNIVERSAL_STANDARD.md](https://github.com/dk-forge/todo/blob/main/docs/UNIVERSAL_STANDARD.md). Lessons: dk-forge/todo `docs/LEARNINGS.md`. Short form: **1 production errors, 2 user feedback (trackers deploy live), 3 GitHub at zero, 4 tech debt, 5 roadmap; never start a lower line while a higher one has work.** Host is ChemiCloud, never say Bluehost (`railway/tests/test_no_bluehost_outside_history.py`). A Codex security finding blocks the merge.

Live tracker of verified layoffs (SEC 8-K, US state WARN, worldwide news via GDELT), flagging the ones companies attribute to AI.
Site https://asktherecruiter.com/blog/ai-layoff-tracker/ · API `https://asktherecruiter.com/blog/wp-json/layoffs/v1/` · corrections via /blog/contact/.

**Full text of every rule below, with the incident that earned it: [docs/CLAUDE-DETAIL.md](docs/CLAUDE-DETAIL.md)** (moved verbatim 2026-11-29). Read the matching section before changing that area.

## Start here, every session
Run `python3 railway/ops_status.py` (read-only, no keys). Exit 0 = healthy and verified. Exit 2 = a human is needed: a broken source, a FAILING data-integrity check (do that FIRST, it is a wrong number already published), a red workflow (`[4]`), or a job DEFERRED 3x (`[4d]`). Exit 3 = could not check, which is UNKNOWN and never a pass. Section `[4]` needs `gh`. Cloud sessions: [docs/CLOUD-SESSION.md](docs/CLOUD-SESSION.md); another session HOLDING [docs/HANDOFF.md](docs/HANDOFF.md) means do not edit. Security alerts: `railway/security_alerts.json` (absent or over 2 days old is UNKNOWN, never zero). Do NOT add "check the mailboxes" to the ritual; Sentry and the GitHub API serve the same facts.

## Alerting and mail (detail: CLAUDE-DETAIL "Red CI now emails the owner" to "THREE DAILY CHECKS")
- Red CI emails the owner via `ci-alert.yml` / `railway/ci_alert.py`, deduped by CAUSE not run, RECOVERED once. Do not "fix" the quiet on a repeat.
- A live-data failure is deduped by INCIDENT (`<workflow>:live.data`), not by branch; never broaden to non-live failures or merge two slices/invariants into one key.
- Operational mail goes through Resend (`opsmail.py`), always via `railway/ops_notify.py`. One From (`AI Layoff Tracker Ops <ops@asktherecruiter.com>`), one prefix `[AI Layoff Tracker] `, stamped only by `opsmail.send_once`. Never build your own sender, never POST to `/alert`, never give the reader digest the ops prefix. Destination is repo variable `OPS_MAIL_TO` (errornotifications-production@); do not move it back without asking. `tests/test_ops_sender.py` enforces.
- The ledger is `railway/alert_state.json`; THE CLAIM IS COMMITTED BEFORE THE SEND (git push is the compare-and-swap). Never write it after the send; the drain calls `ci_alert.deliver`, never `post_alert`.
- Undeliverable alert = HELD in `railway/alert_outbox.json`, drained every 30 min. A delivery failure is NOT a red run (exit 0); never restore `exit 1` on a failed POST. The host watch lives in the sibling repo; do not duplicate it.
- `mail-auth-watch`, `dmarc-report-check`, `mailbox-janitor` run daily and report themselves.

## Read before changing anything
| Doc | Use |
|---|---|
| [docs/HANDOFF.md](docs/HANDOFF.md) | Session baton; claim before editing, release after. **380 KB: read only the top holder block** |
| [docs/CLOUD-SESSION.md](docs/CLOUD-SESSION.md) | Operate from a cloud session |
| [docs/ENVIRONMENT-SETUP.md](docs/ENVIRONMENT-SETUP.md) | Host allowlist, throwaway test DB |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data flow, endpoints, schema, filters |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | "X is broken, do Y", deploy, add/tune a source. **250 KB: grep the heading, never read whole** |
| [docs/RUNBOOK_GROWTH.md](docs/RUNBOOK_GROWTH.md) | Growth features: where each lives and how it breaks |
| [docs/TECHLOG.md](docs/TECHLOG.md) | Change and incident history. **2 MB: grep by date or topic only** |

## 60-second model (detail: CLAUDE-DETAIL "The 60-second mental model")
1. `wordpress-plugin/ai-layoff-tracker/`: WP plugin on ChemiCloud (`/blog`, Cloudflare in front). Front end is server-side (`/query`, `/aggregate`, `/facets`); data in `wp_alt_layoffs`.
2. `railway/`: Python ingest on the cron in `railway/railway.toml`, LLM extraction via OpenRouter (`google/gemini-2.5-flash-lite`), POST `/add`. `OPENROUTER_CLASSIFY_MODEL` does NOT govern AI causation; `ai_explicit` uses `MODEL` in two places on purpose. AI-causation quality is UNKNOWN (193/200 gold, 7 unlabelled): do not round it to a pass and do not move a production model on it; quote `ab_ai_causation.py` output, never a hand projection. `ai_explicit` requires THE EMPLOYER to attribute the cuts to AI. WARN skips the LLM (`warn_import.py`, daily 13:00 UTC).
3. `.github/workflows/`: FTPS deploy on push to main plus all data jobs.
4. Every source funnels into one `extract_layoff_data` -> `post_to_wordpress` pipeline; `report_source_health(...)` feeds `health_digest.py`.

## Session ritual: the 4 surfaces (start, during, end of EVERY session)
Live tracker; Health page (`/ai-tracker-health/`, investigate any degraded/stale source); Sources page (`/sources/`, lists exactly the live collectors, update the same session you add/remove one and add its label to `assets/health.js` `meta{}`); private benchmark `scratchpad/bm-live.html` (LOCAL only, never commit; `benchmark_freshness.py` = `ops_status [6]` checks its AGE only). Hard bars: any source/metric change updates Sources + Health labels + benchmark in the same session; no horizontal overflow on mobile; no em-dashes in UI copy; verify live before claiming.

## Iron rules (one line each; the why and the incident are in CLAUDE-DETAIL "Iron rules")
- Browser-ish `User-Agent` on every request to the WP host (ModSecurity blocks `python-requests`). `WP_SITE_URL` is `https://asktherecruiter.com/blog`, never the bare domain.
- FTP deploys bypass WP hooks: bump plugin `Version:` + `ALT_VERSION` on EVERY deploy; anything that must exist needs a retry-until-verified hook. `version-collision.yml` fails a second merge claiming the same number.
- Never trust freeform values: countries/industries go through fixed vocabularies; counts parse the FIRST number. Date bounds: LLM path nulls pre-2015; WARN/bulk accepts from 2000; upper bound today+~3y.
- WARN entries are exempt from fuzzy/cross-outlet dedup. A changed job count changes the dedup hash: corrections need `/bulk-purge` + full re-import.
- Data jobs FAIL LOUDLY (non-zero on any failed batch, `curl --fail-with-body`).
- **Never make a paid model call outside `spend.metered_call()`**; retry only via `metered_call(attempts=N, retry_sleep=S)`; every paid client sets `max_retries=0`; a budget stop is UNDECIDED, never a verdict or a red run. Pinned by `tests/test_one_request_per_metered_call.py`.
- **Never write a row directly.** New sources build a raw dict that MUST set `raw_text`, then `extract_layoff_data` -> `post_to_wordpress` (mirror `sources/newsapi.py`). Key-gated sources ship DORMANT with dry-run diagnostics.
- Competitor names and numbers never enter the repo or GitHub logs; they live only in the local benchmark. Never ask the owner for `BENCHMARK_FEED_URLS`/`BENCHMARK_COMPANIES` (tracker-diff is dormant by owner decision 2026-07-28).
- Learning loop (`tracker_diff.py --learn`) is armed, costs $0, and every name leaves through one sink (`_email_rules`). Never log a subject for debugging (`tests/test_tracker_learning_leak.py`). Do not lower `RULE_FLOOR` to answer a quiet loop.
- Curated digest (`curated_probe.py`) is a recall probe, never a source; no workflow, ever; no request built from an item's URL; do not widen the recall denominator.
- A rotating query set must NEVER derive its own run counter: call `run_slice.rotate(TERMS, PER_RUN)` (`tests/test_rotation_covers_ring.py`).
- "Started" is not "finished": `run_completion.py` / `ops_status [2e]` pair `running` with a terminal note. Do not widen `GRACE` to answer a repeat.
- NEVER type a cadence into reader-facing copy; derive it from `railway/railway.toml` via `alt_ingest_cadence_phrase()`. No fallback phrase (`tests/test_cadence_is_derived.py`).
- `country_basis=any` unions job-location OR employer-HQ on purpose; do not "fix" the discrepancy.
- "Ran" is not "brought back anything new": `source_freshness.py` judges each source against its own history. Quiet and broken differ (`ALPHA_DARK` 0.01 emails, `ALPHA_QUIET` 0.05 advisory). Never answer a dark source by widening a threshold or writing UNAVAILABLE into `source_state.json` (only a human sets it).
- A source that never reports does not show green, it does not show: `source_inventory.py` diffs the `meta{}` registry against the ledger. A declared-but-unbuilt collector is not a broken one; build it or delete the label and record why. Never add an "acknowledged" list.
- Source health is not data integrity (`railway/data_integrity.py`: PASS / FAIL / UNKNOWN; absence is not a pass). The email digest runs `Transport.verify()` every run: ABSENT green, REJECTED red, UNKNOWN never a pass; do not collapse ABSENT into REJECTED or read a 4xx as REJECTED.
- A headline FAIL is closed by a human via `--close-incident` (reviewer, reason, row IDs, replacement baseline), never by the calendar or by hand-editing the JSON. A containment pair is ONE observation or nothing; never answer UNJUDGED with a new tolerance.
- Retiring a source takes THREE steps: drop from `cron.py`, add to `alt_retired_sources()`, stop every path posting health under that id. Staleness ceilings must match the job's real cadence.
- THE DEFAULT TEST RUN OPENS NO CONNECTION TO THE DEPLOYED SITE. Live tests are opt-in (`ALT_LIVE_TESTS=1`, `railway/tests/live_host.py`); never default the gate on, never register a module in `LIVE_MODULES` to pass the guard.
- Do not claim "100% automated"; it is ~99%.

## Dependencies are hash-pinned. Never `pip install` a name.
Edit `railway/requirements.txt` / `requirements-min.txt`, regenerate `requirements.lock` / `requirements-min.lock` with `pip-compile --generate-hashes --strip-extras`, READ the diff. Workflows install with `--require-hashes`; `pip install --upgrade pip` is banned (`tests/test_dependency_pinning.py`). Full recipe: CLAUDE-DETAIL "Dependencies".

## Verify a change is live (detail: CLAUDE-DETAIL "Verify a change is actually live")
- `curl` `/aggregate?cb=$RANDOM` and the page's `ver=` prove the ORIGIN only. Also run `python3 railway/reader_freshness.py` (bare URL, browser UA); it needs version AND `<!-- alt-build ... build=Y -->` to agree. Never widen its 240s window.
- Wait for the deploy by commit SHA, never "latest run": `gh run list --workflow='Deploy WordPress plugin' -L 5 --json headSha,status`.
- Egress-blocked session (`ops_status` prints ENVIRONMENT BLOCK, exit 3): a green deploy run is the proof; the visual check is unavailable.

## Mistakes and proof
One page rules: dk-forge/todo `docs/UNIVERSAL_STANDARD.md` (section 2 proof, section 5 mistakes). Log every mistake in dk-forge/todo `docs/LEARNINGS.md` the same day with `Fix:` and `Status:`. Never say done, fixed, merged or running without proof read this session; otherwise say "not checked". Current state: dk-forge/todo `docs/STATE.md`.
