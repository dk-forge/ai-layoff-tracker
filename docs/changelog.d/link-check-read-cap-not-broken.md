---
title: Broken-link check no longer calls a read-cap refusal a broken page
date: 2026-11-28
files:
  - railway/link_check.py
tests:
  - railway/tests/test_link_check.py
rollback: Revert this change; capped pages read as BROKEN 0 again.
env: No production configuration changed.
---
When the shared hourly blog read cap refuses a public page, no request reaches
the site, so the page was not checked. The link check used to print it as
"BROKEN 0" and email a false "tracker page(s) returning errors" outage, daily
since 2026-11-24, while both pages answered 200. It now prints UNCHKD, sends no
outage mail and no recovery notice, and exits 3 (not passing). A real broken
page beside an unchecked one still alerts as before.
