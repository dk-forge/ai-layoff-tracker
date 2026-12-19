---
version: 2.20.447
type: fix
area: subscription
date: 2026-12-16
---
Unsubscribe returns a retryable HTTP 503 when the local subscriber update fails, for both a person's confirmation and a provider's one-click POST. It does not report success or mirror an unchanged subscription. Already unsubscribed and purged-token requests retain their idempotent success behavior. The offline PHP harness verifies the failed-write row and token stay unchanged and remain selected by the daily eligibility query. No live subscriber was changed and no email was sent.
