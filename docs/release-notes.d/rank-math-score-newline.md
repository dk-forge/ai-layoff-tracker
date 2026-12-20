---
title: The Rank Math score check now rejects a trailing newline
date: 2026-12-20
files: wordpress-plugin/ai-layoff-tracker/includes/rank-math-meta.php, wordpress-plugin/ai-layoff-tracker/ai-layoff-tracker.php, railway/tests/test_rank_math_meta.py
tests: A score of "87" followed by a newline is rejected; 0, 79, 80 and 100 still pass
rollback: Revert this change; the score check goes back to accepting a trailing newline (the score is read-only over REST either way)
env: none
---

Follow-up to 2.20.452: PHP's $ matches before a trailing newline, so the score check now uses the D flag.
