---
version: 2.20.548
type: improvement
area: checks
date: 2026-12-29
---
The weekly finish-line check now reads the full sitemap list in eight parts, so "every page returns 200" can be answered for every listed page instead of stopping at a page cap. A part that does not report leaves the answer unknown, never a pass. The page list is found once and shared by every part and the final merge; a part read from any other list, or a missing list, leaves the answer unknown.
