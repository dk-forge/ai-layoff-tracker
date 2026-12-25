---
version: 2.20.491
type: fix
area: security
date: 2026-12-25
---
The sign-up, contact and export forms now count each visitor separately behind Cloudflare, instead of counting every visitor as the Cloudflare server. Spam limits and the Turnstile check now see the real visitor address.
