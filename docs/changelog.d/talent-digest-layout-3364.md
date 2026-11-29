---
version: 2.20.369
type: change
area: digest
date: 2026-11-29
---
- Talent daily email (todo#3364): "At a glance" is a bullet list; "Open roles now" sits right after it (the talent section reserves a slot the sender fills per reader); announced hiring plans are grouped under region then country headings, with the flag hidden from screen readers and the country name as text; "How we count" and "Notes" are the last blocks, as bullets, above the footer.
- Late arrivals: hiring plans we captured since the previous delivered edition whose publication date is before the window are listed once under "Reported earlier, found since our last edition". They are not in the window's counts, and the stored cutoff each delivered edition leaves behind means no later edition lists them again, across any gap (23 or 25 hours at DST included). An unreadable list is held, never estimated. Pinned in railway/tests/test_digest_talent_layout_3364.py.
