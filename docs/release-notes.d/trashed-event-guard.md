---
version: 2.20.437
type: fix
area: data
date: 2026-12-13
---
An entry an editor trashes now also blocks the same event coming back through another outlet: a new report for the same company, headcount and week (within 7 days) is refused at import. Previously only the exact source report was blocked, so the same layoff could return from a different article.
