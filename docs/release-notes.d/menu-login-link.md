---
version: 2.20.578
type: fix
area: header
date: 2026-12-31
---
Log in in the top bar, the phone menu and the footer now goes to the sign-in page (/signin), like the app home page. It used to go to the home page with ?login=1, which no longer opens anything, so on a phone the menu looked broken. The phone menu list also fits the screen on iPhone (it no longer runs under the browser toolbar).
