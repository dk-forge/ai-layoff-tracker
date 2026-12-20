---
title: Rank Math fields can be read back over the REST API by editors
date: 2026-12-20
files: wordpress-plugin/ai-layoff-tracker/includes/rank-math-meta.php, wordpress-plugin/ai-layoff-tracker/ai-layoff-tracker.php, railway/tests/test_rank_math_meta.py
tests: The four Rank Math fields are registered as single REST-visible post meta; a reader without edit rights never receives them; the file writes nothing
rollback: Revert this change; the fields stop appearing in the REST meta of a post and the article publisher fails closed again
env: none
---

The article publisher needs to read the Rank Math focus keyword, title, description and score on a draft before it publishes. The four fields are now registered as post meta and removed from any REST response unless the caller can edit that post. Nothing writes or computes a score.
