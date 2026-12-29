#!/usr/bin/env python3
"""Read the plugin's Listmonk sync state and tell the owner when it is failing.

Why: on 29 Dec 2026 the plugin's Listmonk calls answered 403 and nothing anywhere said so;
the only trace was an option inside WordPress. A reader who confirms an email is a
subscriber in WordPress either way, but the lists Listmonk mails from never see them.

Counts and HTTP codes only. No address, no token, no key. A read that fails is UNKNOWN
(exit 3), never a pass.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

try:
    import blog_read_cache as blog_reads
except ModuleNotFoundError:  # pragma: no cover - imported as railway.<module>
    from railway import blog_read_cache as blog_reads

UA = "AiLayoffTracker/1.0 (+https://asktherecruiter.com)"
SCOPE = "listmonk-sync"
# Results the plugin records after a call Listmonk accepted (listmonk-sync.php).
PROVEN_OK = ("synced", "unlinked")


def fetch(site, path, key):
    req = urllib.request.Request(site.rstrip("/") + path, headers={"X-Layoff-API-Key": key, "User-Agent": UA})
    with blog_reads.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def verdict(config, stats, public=False):
    """('ok'|'failing'|'unconfigured'|'unknown', one-line reason)."""
    if not isinstance(config, dict) or not config.get("ok"):
        return "unknown", "the plugin did not answer the status route"
    if not config.get("configured"):
        return "unconfigured", "the plugin has no Listmonk credentials"
    sync = config.get("sync")
    if not isinstance(sync, dict):
        return "unknown", "the plugin returned no sync status"
    result = sync.get("last_result")
    try:
        code = int(sync.get("last_code") or 0)
    except (TypeError, ValueError):
        return "unknown", "the plugin returned an unreadable HTTP code"
    if result == "failed":
        detail = "" if public else f" ({sync.get('last_detail') or 'no detail'})"
        return "failing", f"the last sync failed with HTTP {code}{detail}"
    if result in PROVEN_OK:
        return "ok", f"the last sync was '{result}' (HTTP {code})"
    # No sync recorded yet, or a result this check does not know: never a recovery.
    return "unknown", "no successful sync is recorded yet"


def report(config, stats, public=False):
    config = config if isinstance(config, dict) else {}
    stats = stats if isinstance(stats, dict) else {}
    sync = config.get("sync") if isinstance(config.get("sync"), dict) else {}
    who = config.get("whoami") if isinstance(config.get("whoami"), dict) else {}
    confirmed = (stats.get("confirmed") if isinstance(stats.get("confirmed"), dict) else {}).get("total")
    lines = [
        f"confirmed subscribers in WordPress: {confirmed}",
        f"sync counts since counting began: {sync.get('counts')}",
        f"last result: {sync.get('last_result')} (HTTP {sync.get('last_code')}) at {sync.get('last_at')}",
        f"last failure at: {sync.get('last_failure_at')}",
    ]
    if not public:
        # The repo is public, so the Actions log is too: account, role and
        # permission names go only into the owner email.
        lines += [
            f"last failure detail: {sync.get('last_detail')}",
            f"Listmonk user: {who.get('username')} (HTTP {who.get('code')}); role: {who.get('user_role')}; "
            f"permissions: {who.get('permissions')}; list role: {who.get('list_role')}",
        ]
    return "\n".join(lines)


def main():
    site, key = os.environ.get("WP_SITE_URL", ""), os.environ.get("WP_API_KEY", "")
    if not site or not key:
        print("UNKNOWN: WP_SITE_URL or WP_API_KEY is not set")
        return 3
    try:
        config = fetch(site, "/wp-json/layoffs/v1/listmonk-config?whoami=1", key)
        stats = fetch(site, "/wp-json/layoffs/v1/subscriber-stats", key)
    except Exception as exc:  # noqa: BLE001
        print(f"UNKNOWN: could not read the plugin ({type(exc).__name__})")
        return 3
    state, reason = verdict(config, stats)
    text = report(config, stats)
    print(f"{state.upper()}: {verdict(config, stats, public=True)[1]}\n{report(config, stats, public=True)}")
    if os.environ.get("LISTMONK_STATUS_DRY"):
        return 0
    import ops_notify
    if state == "failing":
        ops_notify.notify("Listmonk sync is failing",
                          f"{reason}\n\n{text}\n\nNew confirmed subscribers are not reaching the Listmonk lists. "
                          "The user's role or the stored credentials usually changed.",
                          dedupe_key=SCOPE, what="Listmonk sync alert")
    elif state == "ok":  # UNKNOWN and UNCONFIGURED never resolve an alert
        ops_notify.resolve(SCOPE, "Listmonk sync is working again", text, what="Listmonk recovery notice")
    return 3 if state == "unknown" else 0


if __name__ == "__main__":
    sys.exit(main())
