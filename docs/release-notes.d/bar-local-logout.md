---
version: 2.20.571
type: fix
area: header
date: 2026-12-30
---
The new site bar's Log out no longer points at an app page that is not live yet. It clears this device's saved sign-in and community flag and goes to the app home page, where the person appears signed out. When the app's /logout page is live, Log out goes there again. The bar is still off by default.
