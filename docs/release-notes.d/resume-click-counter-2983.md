---
title: Count clicks on the layoff-to-resume line on our own server
date: 2026-12-18
files: wordpress-plugin/ai-layoff-tracker/includes/resume-click.php, wordpress-plugin/ai-layoff-tracker/includes/atr-signup-cta.php, wordpress-plugin/ai-layoff-tracker/ai-layoff-tracker.php, railway/resume_loop_report.py, railway/tests/test_resume_click_counter.py, railway/tests/fixtures/resume_click_harness.php, railway/tests/fixtures/digest_compose_harness.php, railway/tests/test_layoff_resume_loop.py, docs/RUNBOOK_GROWTH.md
tests: Tests written first for the redirect target, human and bot counts, HEAD and throttle, no stored address or user agent, the keyed report, the company page and digest links, the fallback when the counter file is absent, and the report script
rollback: Revert this change; the resume line links straight to /resume-score again and the table is left unused
env: none
---

The resume line on company pages and in the daily and weekly digest now goes through /layoffs/v1/resume-go, which adds 1 to a daily total and redirects to the same tagged /resume-score URL. It stores day, medium, company slug and two counts (human, bot), and no address or user agent. PostHog could not answer whether the line was clicked because it records no /blog session. Read the counts with railway/resume_loop_report.py. Pushed, not deployed.
