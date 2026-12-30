---
version: 2.20.573
type: fix
area: header
date: 2026-12-30
---
The second row of links at the foot of tracker pages, and the chips row, were too dim on a dark background when the visitor's device asks for dark mode (contrast 2.9 and 1.0 against 4.5 needed). They now take the light text colours in that case, as they already did when dark is chosen on the site.
