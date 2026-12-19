# Unsubscribe failed-write verification

16 December 2026. Local source main 63d2bc66c6497c1286a89dce8f98cbe6f4f750a3 merged before handoff. No deploy, subscriber mutation on a live site or email send.

- Test-first commit fc546f28: the human POST returned 302 and the provider POST 200 when the real handler's database update returned false. Both now return 503 with a retry message.
- Real PHP/SQLite handler suite: 32 tests passed. The failed-write row retains confirmed status, null unsubscribe timestamp and its token, and remains selected by alt_digest_due_rows('daily'). Existing unknown/purged-token one-click success remains tested.
- Subscription suite: 95 passed. Route guard: 16 passed, 1 live opt-in test skipped. PHP syntax check passed.
- All four documented CI groups ran unchanged: rest 3,556 tests, 2 failures and 19 skips; rest-2 3,609 tests passed with 1 skip; rendered-1 158 tests, 6 errors; rendered-2 133 tests, 13 errors. This is not a full-suite pass.
- Baseline proof: clean main's test_state_liveness fails because railway/new_error_state.json has never been used (19 tests, 1 failure, original Git history preserved). Clean main's offline positive control expects probe.invalid.example but records the enforced proxy (15 tests, 1 failure). Main's nav fixture has the same six querySelectorAll-on-null errors; its blog-reading fixture has the same thirteen children-on-null errors. These failures are outside the unsubscribe patch; next owner Claude for main and fixture repairs.
- PHP 8.4 and extensions were extracted into a user-owned directory from Debian packages; Python dependencies installed from the repository's hash-pinned lock. No system or network policy was changed.
- TIT uses this same subscriber store and flow, as its tests/test_digest_signup_embed.py documents; no separate unsubscribe implementation exists there.

There is no scripts/preflight.sh in this repository. Live release, browser and Sentry verification have not been performed. Next owner: Claude for independent review, CI, merge/deploy through normal gates and live verification. Codex has not requested review while checks are red.
