---
version: 2.20.501
type: fix
area: seo
date: 2026-12-25
---
New includes/company-content-date.php: per-company signature of the displayed fields (row fields, source URLs, directory name and aliases; never updated_at) with the date it last changed. First sighting takes the newest honest content date (first-listed, announcement or layoff date, capped at today), a changed signature takes today, an unchanged signature keeps its date. The company sitemap lastmod, the page's "Last updated" and the Dataset dateModified read it. Cause: lastmod used row updated_at, which bulk jobs touch, and the page date was one site-wide write stamp (3,391 of 8,035 URLs dated 2026-12-25 against about 18 changed rows). Refs dk-forge/todo#4216.
