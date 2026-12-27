---
version: 2.20.512
type: fix
area: accessibility
date: 2026-12-27
---
assets/layoffs.css: a phone-only (max-width 640px) text floor. Measured at 375px with Playwright on the live tracker page: 28,204 characters rendered under 14px, down to 10px. The 84 classes that measured under 14px, and their inline children, now render at 14px; with the sheet served locally the figure fell to under 400 characters (the hero and the data strip above it stay at their own size so the email route stays on the first screen, pinned by test_digest_route_is_findable; its bottom edge is unchanged from main in the local render), with no horizontal scroll (document width 375). Also carries the Codex P2 on PR 971: an employer row without a page of its own is skipped as "this entry" only when date, job count and source URL all match. Refs dk-forge/todo#4216 and the first-visit thread note on todo#3350.
