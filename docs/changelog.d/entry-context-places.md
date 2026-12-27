---
version: 2.20.510
type: fix
area: seo
date: 2026-12-27
---
Follow-up to 2.20.509 after the live check of /layoff/scale-ai-2025-07-01/: the employer list skipped rows without a permalink (WARN rows have none) so it showed 1 of 8 events; those now print as plain dated lines, and this entry itself is skipped by date and job count as well as URL. Placeholder countries (Multiple countries, Global, Worldwide, Unknown, Other) no longer feed the same-sector sentence or a country link. Refs dk-forge/todo#4216.
