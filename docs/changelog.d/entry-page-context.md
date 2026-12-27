---
version: 2.20.509
type: feat
area: seo
date: 2026-12-27
---
New includes/entry-context.php, printed by templates/single-layoff.php before the cite block. Measured 27 Dec 2026: about 95% of the words on a /layoff/ page are shared furniture and about 124 of 2,366 are the entry's own, so the ~3,700 entry pages read as near-duplicates. The block adds the employer's other sourced events (query layer, sourced=1 and exclude_supersets=1), a same-industry, same-country, same-year event count (a count, never a ranking), a one-line source-type explanation and links only to indexable facet, combo and month-report pages. A failed read prints nothing for that part. Refs dk-forge/todo#4216.

Review follow-up (PR 969): the source sentence is chosen from source_type via alt_trust_tier (a WARN notice, an 8-K, a federal record, an employer statement, an ERM record and a news report each get their own line; an official type held at bronze says it is reported, not verified; unknown types get a neutral line), and the block is cached per entry for 6 hours when every read succeeded.
