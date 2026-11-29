# AI Layoff Tracker: orientation for Codex

Live tracker of verified layoffs (SEC 8-K, US state WARN, worldwide news via GDELT), flagging the ones companies attribute to AI. Site https://asktherecruiter.com/blog/ai-layoff-tracker/ · API `https://asktherecruiter.com/blog/wp-json/layoffs/v1/`.

**Read [CLAUDE.md](CLAUDE.md) first; it is the single source of rules for every agent (Claude and Codex).** This file used to carry its own copy of the iron rules and it had drifted (it still said DeepSeek-V3 and a 2015 to today+18mo date window), so it now only points there. Full rule text: [docs/CLAUDE-DETAIL.md](docs/CLAUDE-DETAIL.md). Shared owner rules: [dk-forge/todo docs/UNIVERSAL_STANDARD.md](https://github.com/dk-forge/todo/blob/main/docs/UNIVERSAL_STANDARD.md).

- Stack: WP plugin on ChemiCloud (`wordpress-plugin/ai-layoff-tracker/`, install at `/blog`, Cloudflare in front) plus Python ingest in `railway/` (cron in `railway/railway.toml`). System map: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Playbooks: [docs/RUNBOOK.md](docs/RUNBOOK.md) (grep, never read whole). History: [docs/TECHLOG.md](docs/TECHLOG.md) (grep only).
- Start: `python3 railway/ops_status.py`. Before a push: bump plugin `Version:` + `ALT_VERSION`; browser-ish `User-Agent` on every request to the host; never write a row directly; every paid model call goes through `spend.metered_call()`.
- A Codex security finding (`codex-security-review.yml`) blocks the merge until fixed.
- Verify live: `python3 railway/reader_freshness.py`, and match the deploy run by commit SHA.
