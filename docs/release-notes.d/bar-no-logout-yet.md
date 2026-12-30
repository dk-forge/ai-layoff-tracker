---
version: 2.20.571
type: fix
area: header
date: 2026-12-30
---
The new site bar no longer shows a Log out item until the app's /logout page is live. That page is the only place that clears the resume text, drafts and cookies a shared computer must not keep, and a link that only half signs out would be worse than none. People log out from the app's own menu in the meantime. The bar is still off by default.
