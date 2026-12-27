---
version: 2.20.519
type: fix
area: site
date: 2026-12-27
---
includes/site-footer.php: the Free tools footer column linked /blog/webinars, which returns 404 (checked live 27 Dec; also 404 at /webinars). It sat on every page, so the finish-line crawl (todo#3890) counted it as a broken internal link. Link removed. The other 24 "broken" links in that 7 Dec report are report-page filter links logged as status 0 (crawler timeouts); the same URLs return 200 today. Refs dk-forge/todo#3890.
