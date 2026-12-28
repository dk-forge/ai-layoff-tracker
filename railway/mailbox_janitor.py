#!/usr/bin/env python3
"""Read a notification mailbox, summarise it, and delete what it has read.

WHY THIS EXISTS. `errornotifications-sandbox@` held 2,106 messages on
2026-09-08, growing at ~31/day, and nobody had ever read it. Reconnaissance
found 1,455 GitHub notifications and 535 Railway ones. Buried in that was
exactly ONE live problem: a weekly job on main that had been failing for two
weeks. One real signal in 2,106 messages is not a monitoring channel, it is a
place signals go to die.

WHAT THIS IS NOT. It is not a replacement for monitoring. Almost everything in
that mailbox duplicates a signal that can be queried directly and better:
workflow outcomes come from the GitHub API as structured data, not as prose in
an email. The right long-term fix is to stop sending most of it. This exists to
keep the mailbox from becoming a disk problem in the meantime, and to make sure
that if something genuinely new appears there, a human is told.

THE SAFETY LINE, same as the DMARC fetcher. Only messages this has actually
read and classified are deleted, and only once they are older than the
retention window. A message it could not parse stays put: a janitor that
deletes what it failed to understand destroys evidence of its own bug.

RETENTION, not immediate deletion. The window exists so a human can still open
the mailbox and see recent traffic with their own eyes. Deleting on read would
make this script the only witness to its own behaviour.

Pure stdlib.
"""
from __future__ import annotations

import email
import email.header
import email.utils
import imaplib
import os
import re
import ssl
import time
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

ABSENT, OK, REJECTED, UNKNOWN = "ABSENT", "OK", "REJECTED", "UNKNOWN"

_GITHUB_NOTIFICATION = "github: notification"
_SENTRY_KNOWN = "sentry: known statement timeout"
_SENTRY_REGRESSION = "sentry: statement timeout after the fix"

#: Classes of routine notification. Order matters: first match wins.
_CLASSES: tuple[tuple[str, re.Pattern[str]], ...] = (
    # Our OWN operational mail lands in this mailbox too (ci-alert, RECOVERED,
    # the health digest, this janitor's own red-run notices). On 2026-09-10
    # and 09-11 the janitor read its own "RECOVERED: ... needs a human" and
    # "... could not be read" subjects, classified them "other", escalated,
    # and went red about itself two days running. Every one of those is a
    # copy of a signal that already lives in the alert ledger, so it is
    # routine here, exactly as GitHub's own notifications are. Matched by the
    # stamped prefix and the ops sender, both of which opsmail.send_once sets
    # and nothing else does.
    ("ops mail (ours)",
     re.compile(r"^\s*(?:re:\s*|fwd?:\s*)*\[AI Layoff Tracker\]|ops@asktherecruiter\.com", re.I)),
    # Dependabot's own signature is its SUBJECT shape ("Bump x from 1 to 2");
    # the sender is the generic notifications@github.com, so matching on the
    # word alone misses every one of them and they fall to "other".
    ("github: dependabot",
     re.compile(r"dependabot|\bbump\b .* \bfrom\b .* \bto\b", re.I)),
    ("github: run failed", re.compile(r"run failed|workflow run", re.I)),
    # PR and issue conversation mail ("Re: [owner/repo] title (PR #1318)").
    # On 2026-10-15 twelve of these turned the sandbox leg red as "NEW mail a
    # human should read": they fell to "other", and one PR title containing
    # "unrefunded" tripped the word list besides. A PR thread is already on
    # GitHub as structured data; its email copy is noise to file. Matched on
    # the notifications sender only, so a human writing about a repo is not
    # swallowed, and listed AFTER the two github classes above so their
    # labels still count separately.
    (_GITHUB_NOTIFICATION, re.compile(r"notifications@github\.com", re.I)),
    ("railway: build failed", re.compile(r"build failed", re.I)),
    ("railway: deploy crashed", re.compile(r"deploy(ment)? crashed", re.I)),
    ("cpanel/system", re.compile(r"cpanel|lfd|exim|quota", re.I)),
)

#: Classes that ALWAYS deserve a human, decided from the measured traffic
#: rather than guessed.
#:
#: MEASURED 2026-09-08 on 400 real messages: 251 github run-failures, 62
#: unclassified, 48 railway build failures, 34 railway deploy crashes, 4
#: dependabot, 1 cpanel. The first escalation rule matched the word "main",
#: which GitHub puts in EVERY notification subject ("Run failed: Frontend CI -
#: main"), so all 251 CI failures escalated and the report said nothing. That
#: is the exact defect its own test warned about, and a synthetic fixture let
#: it ship.
#:
#: GitHub outcomes are deliberately NOT here. They are available as structured
#: data from the API, they are already watched, and an email about them is a
#: worse copy of a signal we have.
_ESCALATE_CLASSES: frozenset[str] = frozenset({
    "railway: deploy crashed",   # a service is down; nothing else watches this
    "cpanel/system",             # disk, quota, security on the host itself
    "other",                     # unclassified means a shape we have not seen
    _SENTRY_REGRESSION,          # the fixed timeout is back: nothing else may be quiet about it
})

#: Words alarming enough to escalate whatever class they arrive in. Kept
#: deliberately narrow and free of anything that appears in routine subjects:
#: no "main", no "production", no "failed", all of which are ambient noise in
#: this stream.
_ESCALATE = re.compile(
    r"payment|stripe|charge(?:back)?|refund|"
    r"data loss|corrupt|breach|unauthori[sz]ed|"
    r"quota exceeded|disk full|out of (?:disk|space|memory)|"
    r"certificate (?:expir|invalid)|suspend",
    re.I,
)


#: NEW versus STILL IN THE WINDOW. Until 2026-09-21 every sweep went red on any
#: escalating subject it could see, and a message stays visible for the whole
#: 14-day retention window, so ONE crash notice reddened fourteen consecutive
#: daily runs. The sandbox leg was red on every run on record for that reason
#: alone, and a job that is always red escalates nothing: on 2026-09-21 it sat
#: in ops_status [4] beside two real faults and read the same as them.
#:
#: The runner keeps no state (contents: read), so the mailbox carries it. A
#: LIVE sweep tags what it has escalated with this IMAP keyword, in one STORE,
#: and the next sweep reports a tagged message as "still in the window": a
#: note, not a red run. A dry run tags nothing, and a STORE the server refuses
#: tags nothing, and both leave the message NEW, which is the safe direction.
#: This is not an age rule on purpose: "older than a day is old" would let a
#: skipped schedule swallow a message that was never reported once.
_SEEN_KEYWORD = "$AltEscalated"

#: Mail dated before this was already escalated, daily, by the regime above.
#: A fixed instant and never a rolling age: nothing dated after it can be
#: waved through without having been red once.
_KEYWORD_EPOCH = datetime(2026, 9, 22, tzinfo=timezone.utc)


def _scrub(text, secrets: list[str]) -> str:
    out = str(text)
    for s in secrets:
        if s:
            out = out.replace(s, "***")
    return out


def _age_days(msg, now: datetime) -> float | None:
    raw = msg.get("Date")
    if not raw:
        return None
    try:
        dt = email.utils.parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return (now - dt).total_seconds() / 86400.0


def _decode_header(raw: str) -> str:
    """Undo RFC 2047 encoded-words ("=?utf-8?q?...?=").

    A sender encodes the WHOLE header, not just the non-ASCII part, the
    moment a subject carries so much as one em-dash or emoji -- ordinary
    for a PR title. Left undecoded, "run_failed" (Q-encoding turns every
    space into "_") never matches the literal "run failed" the classifier
    looks for, the message falls through to "other", and "other" always
    escalates. A header that fails to decode is returned as-is rather than
    raising: a garbled classification is no worse than today's, but a crash
    here must never stop the sweep.
    """
    try:
        parts = email.header.decode_header(raw)
        return str(email.header.make_header(parts))
    except (email.errors.HeaderParseError, UnicodeDecodeError, LookupError):
        return raw


#: Known mail, not routine mail in general: Sentry digests for the SANDBOX
#: database "canceling statement due to statement timeout". Fixed and live on
#: 20 Dec; Sentry has the issues, and its quota ran out so the digests repeat.
#: Anchored three ways so nothing else rides along: the real Sentry sender
#: (never a name in the subject), the sandbox project tag at the START of the
#: subject (a production tag stays "other"), and the dated cutoff below.
_SENTRY_SENDER_DOMAIN = "md.getsentry.com"
_SENTRY_SUBJECT = re.compile(
    r"^\s*(?:re:\s*|fwd?:\s*)*ATR-SANDBOX-[A-Z0-9]+\b.*canceling statement due to statement timeout", re.I)
#: A digest dated on or after this instant (or with no date) is by the
#: argument above a REGRESSION and escalates like any unclassified mail.
_SENTRY_TIMEOUT_FIXED = datetime(2026, 12, 21, tzinfo=timezone.utc)


def _received_at(blob: bytes) -> datetime | None:
    """When OUR server received the message (IMAP INTERNALDATE). Unlike the Date
    header, which the sender writes, this is set by the receiving server, so a
    backdated Date cannot make a newly delivered message look old."""
    parsed = imaplib.Internaldate2tuple(bytes(blob))
    if parsed is None:
        return None
    return datetime.fromtimestamp(time.mktime(parsed), tz=timezone.utc)


def _sentry_age_gate(label: str, received: datetime | None) -> str:
    """Known only if it was RECEIVED before the fix; no receipt time fails closed."""
    if label != _SENTRY_KNOWN:
        return label
    if received is None:
        return _SENTRY_REGRESSION
    return _SENTRY_KNOWN if received < _SENTRY_TIMEOUT_FIXED else _SENTRY_REGRESSION


def _is_sentry_sender(sender: str) -> bool:
    """The From header must hold exactly ONE address, and its domain must be
    exactly the Sentry one: no display-name text, no look-alike suffix, no
    second address. Anything malformed fails closed (not Sentry)."""
    addrs = email.utils.getaddresses([sender or ""])
    if len(addrs) != 1:
        return False
    addr = addrs[0][1].strip().lower()
    local, at, domain = addr.rpartition("@")
    return bool(local) and at == "@" and domain == _SENTRY_SENDER_DOMAIN


def _classify(subject: str, sender: str) -> str:
    if _is_sentry_sender(sender) and _SENTRY_SUBJECT.search(subject):
        return _SENTRY_KNOWN
    blob = f"{subject} {sender}"
    for label, pat in _CLASSES:
        if pat.search(blob):
            return label
    return "other"


def sweep(host: str, user: str, password: str, retain_days: int,
          dry_run: bool, limit: int = 0) -> tuple[str, dict, str]:
    """Return (state, findings, detail). Never raises, never leaks."""
    if not limit:
        try:
            limit = int(os.environ.get("JANITOR_MAX_PER_RUN", "100"))
        except ValueError:
            limit = 100
    secrets = [password]
    now = datetime.now(timezone.utc)
    classes: Counter[str] = Counter()
    escalate_counts: dict[str, int] = {}
    old_counts: dict[str, int] = {}
    new_nums: list[bytes] = []
    marked = 0
    deletable: list[bytes] = []
    unreadable = 0
    total = 0
    torn_down_badly = False
    try:
        # NOT `with`. IMAP4_SSL.__exit__ calls LOGOUT, and on 2026-09-08 the
        # sandbox sweep did all of its work, deleted what it had read, and then
        # died on that logout: the server had already dropped a connection it
        # had just been made to delete and expunge through. The exception
        # escaped from the teardown, the whole sweep resolved to UNKNOWN, and
        # the run went red saying "the mailbox could not be read" while
        # messages were in fact being cleared. Every janitor run on record
        # failed this way.
        #
        # A session that is being closed cannot be allowed to invalidate work
        # that already happened. Teardown is best effort and is REPORTED, never
        # promoted to a verdict.
        m = imaplib.IMAP4_SSL(host, 993, ssl_context=ssl.create_default_context(),
                              timeout=60)
    except (imaplib.IMAP4.error, OSError, ssl.SSLError) as exc:
        return UNKNOWN, {}, _scrub(exc, secrets)
    try:
        try:
            try:
                m.login(user, password)
            except imaplib.IMAP4.abort as exc:
                # `abort` is a subclass of `error`: imaplib raises it for a
                # dropped socket ("socket error: EOF"), not a refused
                # credential. Catching it as `error` would send the owner
                # to rotate a password that was never the problem.
                return UNKNOWN, {}, _scrub(exc, secrets)
            except imaplib.IMAP4.error as exc:
                return REJECTED, {}, _scrub(exc, secrets)
            typ, _ = m.select("INBOX")
            if typ != "OK":
                return UNKNOWN, {}, "could not select INBOX"
            typ, data = m.search(None, "ALL")
            if typ != "OK":
                return UNKNOWN, {}, "mailbox search failed"
            ids = (data[0] or b"").split()[:limit]
            total = len(ids)
            broke_early = False
            # ONE batched FETCH per chunk, not one per message. Measured
            # 2026-09-08: fetching 400 messages individually had the server
            # close the connection ("EOF occurred in violation of protocol")
            # before the sweep finished, twice. A batched fetch of only the
            # three header fields this needs is one round trip per hundred
            # messages instead of one per message.
            CHUNK = 100
            fields = "(FLAGS INTERNALDATE BODY.PEEK[HEADER.FIELDS (SUBJECT FROM DATE)])"
            for i in range(0, len(ids), CHUNK):
                chunk = ids[i:i + CHUNK]
                spec = b",".join(chunk).decode()
                try:
                    typ, raw = m.fetch(spec, fields)
                except (imaplib.IMAP4.error, OSError, ssl.SSLError):
                    broke_early = True
                    break
                if typ != "OK" or not raw:
                    unreadable += len(chunk)
                    continue
                # A batched FETCH interleaves (metadata, bytes) tuples with
                # bare separators. Pair each payload back to its message id
                # from the metadata prefix, which is the only reliable link.
                parsed = 0
                for pos, item in enumerate(raw):
                    if not isinstance(item, tuple) or len(item) < 2:
                        continue
                    # FLAGS may arrive before the literal (in the metadata) or
                    # after it (in the bare bytes that close the response).
                    tail = raw[pos + 1] if pos + 1 < len(raw) else b""
                    flags_blob = (item[0] if isinstance(item[0], (bytes, bytearray)) else b"") + \
                                 (tail if isinstance(tail, (bytes, bytearray)) else b"")
                    already = _SEEN_KEYWORD.encode().lower() in bytes(flags_blob).lower()
                    meta = item[0] if isinstance(item[0], (bytes, bytearray)) else b""
                    mnum = meta.split(b" ", 1)[0].strip() if meta else b""
                    if not mnum.isdigit():
                        continue
                    parsed += 1
                    msg = email.message_from_bytes(item[1])
                    subject = _decode_header(str(msg.get("Subject") or ""))
                    sender = _decode_header(str(msg.get("From") or ""))
                    label = _sentry_age_gate(_classify(subject, sender), _received_at(flags_blob))
                    classes[label] += 1
                    # A GitHub notification never escalates on its words: a PR
                    # title is free text ("restore unrefunded packs") and the
                    # word list is for mail about OUR systems.
                    if label in _ESCALATE_CLASSES or (
                            label != _GITHUB_NOTIFICATION and _ESCALATE.search(subject)):
                        # Collapse duplicates: 16 copies of one subject is one
                        # finding, and printing it 16 times buries the others.
                        key = re.sub(r"\s+", " ", subject[:110]).strip()
                        age_e = _age_days(msg, now)
                        pre_epoch = (age_e is not None and
                                     now - timedelta(days=age_e) < _KEYWORD_EPOCH)
                        if already or pre_epoch:
                            old_counts[key] = old_counts.get(key, 0) + 1
                        else:
                            escalate_counts[key] = escalate_counts.get(key, 0) + 1
                            new_nums.append(mnum)
                    age = _age_days(msg, now)
                    if age is not None and age > retain_days:
                        deletable.append(mnum)
                # Messages the server was asked for and did not return are
                # UNREADABLE, not absent. Batching hides them unless the count
                # is reconciled, and an unreadable message must never be
                # deleted or quietly forgotten.
                if parsed < len(chunk):
                    unreadable += len(chunk) - parsed
            removed = 0
            if new_nums and not dry_run:
                # BEFORE any delete: an expunge renumbers, and these are
                # sequence numbers. ONE command for the whole set, because the
                # server drops a session after about a hundred STOREs.
                try:
                    typ, _ = m.store(b",".join(new_nums).decode(), "+FLAGS",
                                     _SEEN_KEYWORD)
                    if typ == "OK":
                        marked = len(new_nums)
                except (imaplib.IMAP4.error, OSError, ssl.SSLError):
                    # Untagged means NEW again next run. Red twice beats a
                    # message nobody was ever told about.
                    marked = 0
            if broke_early:
                # Do not delete on a truncated pass. The counts are partial and
                # a delete decision taken on partial information is the kind of
                # thing that quietly removes the wrong thing.
                deletable = []
            if deletable and not dry_run:
                # MEASURED 2026-09-11: the server drops the session after
                # roughly 100 STORE calls, and one expunge at the very end
                # meant everything flagged after the drop was lost and the
                # flags before it were never committed. So: HIGHEST sequence
                # number first (an expunge renumbers only what sits above the
                # removed message, so the lower numbers still to come stay
                # valid) and an EXPUNGE after every chunk, so a dropped
                # connection costs at most one chunk of work. A run that is
                # cut off reports what it removed and the next pass carries on.
                chunk_size = 50
                ordered = sorted(deletable, key=lambda b: int(b), reverse=True)
                for i in range(0, len(ordered), chunk_size):
                    chunk = ordered[i:i + chunk_size]
                    flagged = 0
                    try:
                        for num in chunk:
                            m.store(num, "+FLAGS", "\\Deleted")
                            flagged += 1
                        m.expunge()
                    except Exception:
                        # Whatever was flagged in this chunk without an
                        # expunge is still on the server; count only what
                        # an expunge committed.
                        broke_early = True
                        break
                    removed += flagged
        except (imaplib.IMAP4.error, OSError, ssl.SSLError) as exc:
            return UNKNOWN, {}, _scrub(exc, secrets)
    finally:
        # LOGOUT only. Deliberately not CLOSE, which expunges every message
        # flagged \Deleted: a teardown must not be able to remove anything the
        # sweep did not decide to remove.
        try:
            m.logout()
        except Exception:
            torn_down_badly = True

    findings = {
        "total": total, "classes": classes,
        "escalate": [f"x{n:<4} {sub}" for sub, n in
                     sorted(escalate_counts.items(), key=lambda kv: -kv[1])[:15]],
        "still_in_window": [f"x{n:<4} {sub}" for sub, n in
                            sorted(old_counts.items(), key=lambda kv: -kv[1])[:15]],
        "marked": marked,
        "unreadable": unreadable, "eligible": len(deletable),
        "removed": 0 if dry_run else removed, "dry_run": dry_run,
        "retain_days": retain_days, "partial": broke_early,
        "unclean_logout": torn_down_badly,
    }
    note = " (PARTIAL: the server closed the connection mid-sweep; the next run continues)" if broke_early else ""
    if torn_down_badly:
        note += " (the server dropped the session at logout; the sweep above had already finished)"
    return OK, findings, f"{total} message(s) listed{note}"


def main() -> int:
    host = os.environ.get("JANITOR_IMAP_HOST", "").strip()
    user = os.environ.get("JANITOR_IMAP_USER", "").strip()
    pw = os.environ.get("JANITOR_IMAP_PASSWORD", "")
    if not (host and user and pw):
        print("MAILBOX JANITOR: ABSENT -- no credential configured. Not armed.")
        return 0
    retain = int(os.environ.get("JANITOR_RETAIN_DAYS", "14") or 14)
    dry = os.environ.get("JANITOR_DRY_RUN", "true").lower() != "false"

    # PASSES. One session reads at most JANITOR_MAX_PER_RUN messages and the
    # server tolerates about a hundred deletes before it drops the session
    # (2026-09-11), so a mailbox holding thousands drains at a crawl if every
    # run is one pass. JANITOR_MAX_PASSES lets one run open fresh sessions
    # back to back until a pass finds nothing eligible or removes nothing.
    # Scheduled runs keep 1; a manual clear-out passes 20. Every pass is a
    # complete sweep with its own escalation report, so nothing is skipped.
    try:
        max_passes = max(1, int(os.environ.get("JANITOR_MAX_PASSES", "1") or 1))
    except ValueError:
        max_passes = 1
    total_removed = 0
    zero_passes = 0
    seen_escalations: dict[str, int] = {}
    seen_old: dict[str, int] = {}
    for n in range(1, max_passes + 1):
        state, f, detail = sweep(host, user, pw, retain, dry)
        if n > 1:
            print(f"\n  pass {n}: {state} -- {detail}")
        if state == REJECTED:
            print(f"MAILBOX JANITOR: {state} -- {detail}\n")
            print("  Login refused. Rotate the mailbox password and update the secret.")
            return 2  # REJECTED. Distinct from 4; see the note at the escalation return.
        if state != OK:
            print(f"MAILBOX JANITOR: {state} -- {detail}\n")
            print("  Could not read the mailbox. UNKNOWN, not a pass.")
            return 3
        total_removed += f["removed"]
        # An escalation is REPORTED at the end, never a reason to stop
        # clearing: the first clear-out stopped after two passes on old
        # crash notices that were already fixed, and left thousands behind.
        for line in f["escalate"]:
            seen_escalations[line] = seen_escalations.get(line, 0) + 1
        for line in f["still_in_window"]:
            seen_old[line] = seen_old.get(line, 0) + 1
        if dry or f["eligible"] == 0:
            break
        # A pass that removed nothing is usually the server dropping the
        # session before the first expunge; one more try is cheap, two in a
        # row means the mailbox really will not give more this run.
        zero_passes = zero_passes + 1 if f["removed"] == 0 else 0
        if zero_passes >= 2:
            break
    if max_passes > 1:
        # A later pass sees what an earlier pass tagged, so a subject that was
        # NEW in any pass of this run is reported NEW, never as old.
        f = dict(f, removed=total_removed,
                 still_in_window=[s for s in sorted(seen_old, key=lambda s: -seen_old[s])
                                  if s not in seen_escalations][:15],
                 escalate=sorted(seen_escalations, key=lambda s: -seen_escalations[s])[:15])
        detail = f"{detail}; {n} pass(es), {total_removed} removed in total"
    print(f"MAILBOX JANITOR: {state} -- {detail}\n")

    for label, n in f["classes"].most_common():
        print(f"    {n:>6}  {label}")
    if f["unreadable"]:
        print(f"    {f['unreadable']:>6}  UNREADABLE (left in place on purpose)")
    print(f"\n  older than {f['retain_days']}d and eligible to clear: {f['eligible']}")
    print("  " + (f"DRY RUN, nothing deleted. Set JANITOR_DRY_RUN=false to clear."
                  if f["dry_run"] else f"deleted: {f['removed']}"))

    if f["still_in_window"]:
        print("\n  ALREADY ESCALATED, still inside the retention window (a note, not a red run):")
        for s in f["still_in_window"]:
            print(f"    - {s}")
    if f["escalate"]:
        print("\n  NEW SUBJECTS A HUMAN SHOULD SEE (not escalated by any earlier live sweep):")
        for s in f["escalate"]:
            print(f"    - {s}")
        if f["dry_run"]:
            print("  DRY RUN: nothing was tagged, so these stay NEW until a live sweep reports them.")
        elif f.get("marked"):
            print(f"  tagged {f['marked']} message(s) {_SEEN_KEYWORD}; the next sweep lists them as already escalated.")
        else:
            print("  The server did not accept the tag, so these will be reported NEW again.")
        # 4, NOT 2. These two failures share nothing except being red.
        #
        # 2 means the credential is broken and a human must rotate a
        # password. 4 means the janitor worked perfectly and found mail
        # worth reading. Collapsed into one code, the workflow could only
        # say "needs a human, OR the login was refused", and on
        # 2026-09-23 that sent a reader to reset two WORKING mailbox
        # passwords -- which would have broken the error-triage cron and
        # the DMARC check, both of which share those credentials.
        #
        # An alarm that cannot say which of two unrelated things happened
        # makes the reader guess, and the guess is expensive in exactly
        # one direction.
        return 4
    print("\n  Nothing in this mailbox matched the escalation vocabulary.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
