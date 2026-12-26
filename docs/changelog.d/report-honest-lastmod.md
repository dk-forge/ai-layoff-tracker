---
version: 2.20.504
type: fix
area: seo
date: 2026-12-26
---
New includes/report-content-date.php: per-month signature of the displayed row fields (never updated_at) with the date it last changed, stored in option alt_report_content_state. alt_report_months_lastmod() replaces alt_sitemap_lastmod_by('month') for the report sitemap, report eligibility and the Article/Dataset dateModified; years, quarters and the archive still take the newest of their months. Cause: the old month date was MAX(updated_at) of the month's rows, so one bulk touch dated 201 of 205 report URLs 2026-12-25. Refs dk-forge/todo#4216.
