---
version: 2.20.507
type: fix
area: seo
date: 2026-12-26
---
New includes/facet-content-date.php: per country, state and industry value, a signature of the displayed row fields plus the announced flag (never updated_at) and the date it last changed, stored in option alt_facet_content_state and cached per data revision (6 h transient, a failed read is never stored). Used by layoff-facets-sitemap.xml lastmod, the page's visible "Last updated" and the Dataset dateModified. Cause: the sitemap read MAX(updated_at-first) per value (67 of 110 URLs dated 2026-12-25) while pages printed the site-wide write stamp. Also: alt_company_content_dates(null), the company sitemap scan, is now cached per data revision. Industry x place pages are unchanged. Refs dk-forge/todo#4216.
