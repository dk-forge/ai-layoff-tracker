---
version: 2.20.569
type: fix
area: header
date: 2026-12-30
---
Someone signed in to the app who opened the blog or a tracker more than an hour later saw "Log in" instead of "Dashboard", because the stored access token lasts about an hour and only the app refreshes it. The bar now also counts a stored refresh token as signed in. It is only a display hint and grants nothing; signing out in the app removes the stored session, so the bar shows "Log in" again.
