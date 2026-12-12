---
version: 2.20.427
type: fix
area: data quality
date: 2026-12-12
---
The "AI named as the reason" flag now follows the cause the employer gave. A new report, or a duplicate report merged into an existing entry, can no longer switch the flag on unless the cause is stated as primary or contributing. Rows that carried the flag with only a passing mention are being re-read against their sources.
