---
title: A failed click-count read now says UNKNOWN instead of zero
date: 2026-12-19
files: wordpress-plugin/ai-layoff-tracker/includes/resume-click.php, wordpress-plugin/ai-layoff-tracker/ai-layoff-tracker.php, railway/tests/test_resume_click_counter.py, railway/tests/fixtures/resume_click_harness.php
tests: A simulated database read failure returns 503 and no totals; a normal read still returns 200
rollback: Revert this change; the report endpoint goes back to answering 200 with zeros on a failed read
env: none
---

If the database read behind /layoffs/v1/resume-clicks fails, the endpoint now answers 503 so railway/resume_loop_report.py reports UNKNOWN instead of "no clicks". The rate-limit key for the redirect is now salted with wp_hash. Follow-up to the Codex review of the click counter.
