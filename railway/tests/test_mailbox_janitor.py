"""A janitor deletes what it has read, never what it failed to read.

`errornotifications-sandbox@` held 2,106 unread messages growing at ~31/day,
and buried in them was exactly ONE live problem: a weekly job on main failing
for two weeks. One real signal in 2,106 is not a channel, it is a place signals
go to die. So this reads the mailbox, says what is in it, escalates anything
that looks like it matters, and clears the rest.

The risk in automating a delete over 2,000 real messages is obvious, and these
tests are the line: a retention window so a human can still look, and an
absolute refusal to delete anything not successfully read and dated.
"""
from __future__ import annotations

import email.message
import email.utils
import pathlib
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from mailbox_janitor import OK, REJECTED, UNKNOWN, _ESCALATE_CLASSES, _classify, sweep  # noqa: E402

NOW = datetime.now(timezone.utc)


def _msg(subject: str, sender: str, age_days: float | None) -> bytes:
    m = email.message.EmailMessage()
    m["Subject"] = subject
    m["From"] = sender
    if age_days is not None:
        m["Date"] = email.utils.format_datetime(NOW - timedelta(days=age_days))
    m.set_content("body")
    return m.as_bytes()


class _Conn:
    def __init__(self, msgs, refuse_login=False, unreadable=()):
        self.map = {str(i + 1).encode(): b for i, b in enumerate(msgs)}
        self.refuse_login = refuse_login
        self.unreadable = {str(i).encode() for i in unreadable}
        self.deleted: list[bytes] = []
        self.marked: list = []
        self.tagged: set[bytes] = set()
        self.flags_after_literal = False
        self.expunged = False
        self.received: dict[bytes, datetime] = {}

    def __enter__(self): return self
    def __exit__(self, *a): return False

    def login(self, u, p):
        if self.refuse_login:
            import imaplib
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")

    def select(self, box): return ("OK", [b"1"])
    def search(self, c, t): return ("OK", [b" ".join(self.map)])

    def fetch(self, spec, fields):
        """Emulate a BATCHED fetch: "1,2,3" in, interleaved tuples out.

        Real IMAP returns (b"<num> (BODY[...] {size}", payload) tuples with a
        bare b")" separator between them, and the message id is only
        recoverable from that metadata prefix. The double has to reproduce that
        shape or the test proves nothing about the parsing.
        """
        nums = [n.encode() for n in spec.split(",")]
        out = []
        for n in nums:
            if n in self.unreadable:
                continue
            fl = b"FLAGS (\\Seen $AltEscalated)" if n in self.tagged else b"FLAGS (\\Seen)"
            when = self.received.get(n, NOW)
            fl += b' INTERNALDATE "' + when.strftime("%d-%b-%Y %H:%M:%S +0000").encode() + b'"'
            if self.flags_after_literal:
                out.append((b"%s (BODY[HEADER] {%d}" % (n, len(self.map[n])), self.map[n]))
                out.append(b" " + fl + b")")
            else:
                out.append((b"%s (%s BODY[HEADER] {%d}" % (n, fl, len(self.map[n])), self.map[n]))
                out.append(b")")
        return ("OK", out)

    def store(self, num, flags, value):
        if value == "\\Deleted":
            self.deleted.append(num)
        else:
            self.marked.append((num, value))
        return ("OK", [b""])

    def expunge(self):
        self.expunged = True; return ("OK", [b""])


def _patch(conn, monkeypatch):
    import mailbox_janitor
    monkeypatch.setattr(mailbox_janitor.imaplib, "IMAP4_SSL", lambda *a, **k: conn)
    # The fixtures are dated relative to NOW, so pin the epoch behind them;
    # otherwise every escalation test would change verdict on a calendar date.
    monkeypatch.setattr(mailbox_janitor, "_KEYWORD_EPOCH", NOW - timedelta(days=365))


def test_only_messages_older_than_the_window_are_cleared(monkeypatch) -> None:
    conn = _Conn([
        _msg("Run failed: Frontend CI", "notifications@github.com", 30),
        _msg("Run failed: Frontend CI", "notifications@github.com", 2),
    ])
    _patch(conn, monkeypatch)
    state, f, _ = sweep("h", "u", "pw", retain_days=14, dry_run=False)
    assert state == OK
    assert conn.deleted == [b"1"], "a recent message must survive for a human to see"
    assert f["removed"] == 1


def test_a_message_it_could_not_read_is_never_deleted(monkeypatch) -> None:
    """A janitor that deletes what it failed to parse destroys the evidence
    of its own bug."""
    conn = _Conn([
        _msg("Run failed", "notifications@github.com", 30),
        _msg("Run failed", "notifications@github.com", 30),
    ], unreadable=(1,))
    _patch(conn, monkeypatch)
    state, f, _ = sweep("h", "u", "pw", retain_days=14, dry_run=False)
    assert f["unreadable"] == 1
    assert conn.deleted == [b"2"]


def test_an_undated_message_is_never_deleted(monkeypatch) -> None:
    """Without a Date header its age is unknown, and unknown is not old."""
    conn = _Conn([_msg("Run failed", "notifications@github.com", None)])
    _patch(conn, monkeypatch)
    sweep("h", "u", "pw", retain_days=14, dry_run=False)
    assert conn.deleted == []


def test_dry_run_deletes_nothing_but_still_counts(monkeypatch) -> None:
    conn = _Conn([_msg("Run failed", "notifications@github.com", 40)])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert f["eligible"] == 1 and f["removed"] == 0
    assert conn.deleted == [] and conn.expunged is False


def test_something_that_matters_is_escalated(monkeypatch) -> None:
    """The whole point: one real signal must not be summarised away."""
    conn = _Conn([
        _msg("Run failed: Frontend CI", "notifications@github.com", 30),
        _msg("Deployment crashed: production backend", "railway@railway.app", 30),
    ])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert any("production" in s for s in f["escalate"]), f["escalate"]


def test_routine_noise_is_not_escalated(monkeypatch) -> None:
    """A list that matches everything reports nothing."""
    conn = _Conn([_msg("Bump vitest from 4 to 5", "notifications@github.com", 30)])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert f["escalate"] == []


def test_our_own_ops_mail_is_routine_never_escalated(monkeypatch) -> None:
    """2026-09-10 and 09-11: the janitor read its own RECOVERED notice
    ("... Mailbox janitor: Something in the notification mailbox needs a
    human"), classified it "other", escalated, and went red about itself two
    days running. Our stamped ops mail is a copy of a ledger entry, routine
    here exactly as GitHub's own notifications are."""
    ops = "AI Layoff Tracker Ops <ops@asktherecruiter.com>"
    recovered = ("[AI Layoff Tracker] RECOVERED: CI RED: Mailbox janitor: "
                 "Something in the notification mailbox needs a human")
    unread = ("[AI Layoff Tracker] CI RED: Mailbox janitor: The mailbox could "
              "not be read. UNKNOWN, not a pass.")
    assert _classify(recovered, ops) == "ops mail (ours)"
    assert _classify(unread, "someone@example.com") == "ops mail (ours)"
    assert _classify("Fwd: [AI Layoff Tracker] weekly health digest", ops) == "ops mail (ours)"
    conn = _Conn([_msg(recovered, ops, 2), _msg(unread, ops, 2)])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert f["escalate"] == [], f["escalate"]


def test_github_pr_and_issue_notifications_are_filed_never_escalated(monkeypatch) -> None:
    """2026-10-15, run 38709218029: twelve PR conversation mails reddened the
    sandbox leg as NEW mail a human should read. The real subjects, including
    one whose title carries "unrefunded", which the word list matches."""
    gh = "Owner <notifications@github.com>"
    subjects = [
        "Re: [dk-forge/asktherecruiter-sandbox] vNEXT \u2014 fix(billing): restore "
        "unrefunded packs when a deletion is cancelled (PR #1322)",
        "Re: [dk-forge/asktherecruiter-sandbox] vNEXT \u2014 fix(signup): funnel fixes (PR #1318)",
        "Re: [dk-forge/asktherecruiter-sandbox] vNEXT \u2014 fix(ux): editor polish batch A (PR #1314)",
        "[dk-forge/ai-layoff-tracker] Labour data roadmap (Issue #478)",
    ]
    for s in subjects:
        assert _classify(s, gh) == "github: notification", s
    conn = _Conn([_msg(s, gh, 2) for s in subjects])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert f["escalate"] == [], f["escalate"]


def test_escalation_words_still_escalate_mail_that_is_not_from_github(monkeypatch) -> None:
    """The GitHub exemption must not soften the word list for anyone else."""
    conn = _Conn([_msg("Re: [dk-forge/x] refund requested (PR #1)", "buyer@example.com", 2)])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert f["escalate"], f


def test_an_unknown_shape_still_escalates() -> None:
    """The class for our mail must not widen 'other' out of existence."""
    assert _classify("Your account has been suspended", "abuse@host.example") == "other"


def test_deletes_are_committed_in_chunks_highest_first(monkeypatch) -> None:
    """MEASURED 2026-09-11: the server drops the session after ~100 STORE
    calls, and a single expunge at the end lost everything flagged after
    the drop. Deletes now go highest sequence number first and expunge
    after every chunk, so a drop costs at most one chunk and the sequence
    numbers still to come are never renumbered from under the sweep."""
    class _Counting(_Conn):
        def __init__(self, msgs):
            super().__init__(msgs)
            self.expunges = 0
            self.order: list[list[bytes]] = []

        def store(self, num, flags, value):
            self.deleted.append(num)
            return ("OK", [b""])

        def expunge(self):
            self.expunges += 1
            self.order.append(list(self.deleted))
            return ("OK", [b""])

    msgs = [_msg("Run failed", "notifications@github.com", 40) for _ in range(120)]
    conn = _Counting(msgs)
    _patch(conn, monkeypatch)
    state, f, _ = sweep("h", "u", "pw", retain_days=14, dry_run=False, limit=200)
    assert state == OK and f["removed"] == 120
    assert conn.expunges == 3, "120 deletes are three chunks of at most 50, each expunged"
    nums = [int(n) for n in conn.deleted]
    assert nums == sorted(nums, reverse=True), "highest sequence number first"


def test_a_dropped_session_mid_delete_keeps_what_was_expunged(monkeypatch) -> None:
    class _Dropping(_Conn):
        def __init__(self, msgs):
            super().__init__(msgs)
            self.calls = 0

        def store(self, num, flags, value):
            self.calls += 1
            if self.calls > 70:
                raise OSError("EOF occurred in violation of protocol")
            self.deleted.append(num)
            return ("OK", [b""])

    msgs = [_msg("Run failed", "notifications@github.com", 40) for _ in range(120)]
    conn = _Dropping(msgs)
    _patch(conn, monkeypatch)
    state, f, detail = sweep("h", "u", "pw", retain_days=14, dry_run=False, limit=200)
    assert state == OK
    assert f["removed"] == 50, "only the first, expunged chunk counts as removed"
    assert f["partial"] is True and "PARTIAL" in detail


def test_a_refused_login_is_rejected_and_touches_nothing(monkeypatch) -> None:
    conn = _Conn([_msg("x", "y@z", 40)], refuse_login=True)
    _patch(conn, monkeypatch)
    state, _f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=False)
    assert state == REJECTED
    assert conn.deleted == []


def test_a_dropped_socket_during_login_is_unknown_not_rejected(monkeypatch) -> None:
    """MEASURED on the mailbox janitor run: `LOGIN => socket error: EOF`.

    `imaplib.IMAP4.abort` is a SUBCLASS of `imaplib.IMAP4.error`, and imaplib
    raises exactly that abort when the socket drops mid-handshake -- not when
    the server refuses a bad credential. Catching it as a plain `error` would
    tell the owner to rotate a password that was never the problem, the same
    mistake the digest mailer's credential check was written to avoid.
    """
    import imaplib

    class _AbortsOnLogin(_Conn):
        def login(self, u, p):
            raise imaplib.IMAP4.abort("socket error: EOF")

    conn = _AbortsOnLogin([_msg("x", "y@z", 40)])
    _patch(conn, monkeypatch)
    state, _f, detail = sweep("h", "u", "pw", retain_days=14, dry_run=False)
    assert state == UNKNOWN, "a dropped socket is not a login refusal"
    assert "EOF" in detail


def test_the_observed_traffic_classifies_rather_than_falling_to_other() -> None:
    """Built from what was actually measured in the real mailbox."""
    assert _classify("Bump x from 1 to 2", "notifications@github.com") == "github: dependabot"
    assert _classify("Run failed: Backend Architecture Gate", "notifications@github.com") == "github: run failed"
    assert _classify("Build failed - ATR-Sandbox", "railway@railway.app") == "railway: build failed"
    assert _classify("Deployment crashed", "railway@railway.app") == "railway: deploy crashed"


def test_a_dropped_connection_mid_sweep_deletes_nothing(monkeypatch) -> None:
    """MEASURED 2026-09-08: a single-session sweep of a 2,106-message mailbox
    had its connection closed ("EOF occurred in violation of protocol").

    A partial pass is still useful, but its counts are partial, and a delete
    decision taken on partial information is how the wrong thing gets removed
    quietly. So a truncated sweep reports what it saw and deletes none of it.
    """
    class _Dropping(_Conn):
        def fetch(self, spec, fields):
            raise OSError("EOF occurred in violation of protocol")

    msgs = [_msg("Run failed", "notifications@github.com", 40) for _ in range(3)]
    conn = _Dropping(msgs)
    _patch(conn, monkeypatch)
    state, f, detail = sweep("h", "u", "pw", retain_days=14, dry_run=False)
    assert state == OK
    assert f["partial"] is True
    assert "PARTIAL" in detail
    assert conn.deleted == [], "a truncated sweep must not delete on partial counts"


def test_the_real_subjects_that_broke_escalation_do_not_escalate(monkeypatch) -> None:
    """THE regression guard, written from live traffic rather than invention.

    The first escalation rule matched the word "main". GitHub puts the branch
    in every notification subject, so all 251 CI failures in a 400-message
    sample escalated and the report said nothing. A synthetic fixture (a
    dependency bump) passed the "routine noise" test and let it ship.

    These are verbatim subjects from the real mailbox.
    """
    real = [
        "[dk-forge/asktherecruiter-sandbox] Run failed: Frontend CI - main",
        "[dk-forge/asktherecruiter-sandbox] Run failed: Backend Architecture Gate - main",
        "[dk-forge/asktherecruiter-sandbox] Run failed: Production E2E Gate - main",
        "Build failed - ATR-Sandbox",
    ]
    conn = _Conn([_msg(s, "notifications@github.com", 30) for s in real])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert f["escalate"] == [], (
        f"CI outcomes must not escalate; they are watched via the API. Got: "
        f"{f['escalate']}"
    )


def test_a_mime_encoded_subject_still_classifies_and_does_not_escalate(monkeypatch) -> None:
    """A second way a real subject broke escalation, distinct from the "main"
    regression above.

    GitHub Q-encodes the ENTIRE Subject header (RFC 2047), not just the
    non-ASCII part, whenever the subject contains so much as one em-dash or
    emoji -- ordinary for a PR title. `_classify` matched literal text like
    "run failed", but the raw undecoded header carries "run_failed" (Q-encoding
    turns every space into "_") split across wrapped encoded-words, so the
    match never fires, the message falls through to "other", and "other"
    always escalates. Verbatim (line-wrapped, multi-encoded-word) header from
    the real sandbox mailbox.
    """
    raw = (
        b"Subject: =?utf-8?q?[dk-forge/asktherecruiter-sandbox]_PR_run_failed:_Frontend_CI_-?=\n"
        b" =?utf-8?q?_Wave_D_=E2=80=94_merge_conflict?=\n"
        b"From: notifications@github.com\n"
        b"Date: " + email.utils.format_datetime(NOW - timedelta(days=30)).encode() + b"\n\n"
        b"body"
    )
    conn = _Conn([raw])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert f["escalate"] == [], (
        f"a routine CI failure with an encoded subject must not escalate; got: {f['escalate']}"
    )


def test_a_crashed_deployment_escalates_even_with_a_dull_subject(monkeypatch) -> None:
    """The signal genuinely not covered anywhere else. It escalates on its
    CLASS, so it does not depend on alarming words appearing in the subject."""
    conn = _Conn([_msg("Deployment crashed", "railway@railway.app", 30)])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert len(f["escalate"]) == 1


def test_repeats_of_one_subject_collapse_to_one_finding(monkeypatch) -> None:
    """16 copies of one subject is one finding. Printing it 16 times buries
    everything else, which is how a report becomes unreadable."""
    conn = _Conn([_msg("Deployment crashed", "railway@railway.app", 30)
                  for _ in range(16)])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert len(f["escalate"]) == 1
    assert "x16" in f["escalate"][0]


def test_a_session_that_dies_at_logout_does_not_erase_the_sweep(monkeypatch) -> None:
    """MEASURED 2026-09-08, and it is why every janitor run on record was red.

    The sweep read the mailbox, classified it and deleted what it had read,
    and then IMAP4_SSL.__exit__ called LOGOUT on a connection the server had
    already dropped after being made to delete and expunge. The exception
    escaped the teardown, the whole sweep resolved to UNKNOWN, and the run
    reported "the mailbox could not be read" while messages were in fact
    being cleared. Work that already happened must not be invalidated by the
    closing of the session that did it.
    """
    class _DiesAtLogout(_Conn):
        def logout(self):
            import ssl
            raise ssl.SSLEOFError("EOF occurred in violation of protocol")

        def __exit__(self, *a):
            self.logout()

    conn = _DiesAtLogout([_msg("Run failed", "notifications@github.com", 40)])
    _patch(conn, monkeypatch)
    state, f, detail = sweep("h", "u", "pw", retain_days=14, dry_run=False)
    assert state == OK, f"a dead logout must not become the verdict, got {state}"
    assert f["removed"] == 1
    assert f["unclean_logout"] is True, "and it must be reported, not swallowed"
    assert "logout" in detail

# --- new versus still in the window (2026-09-21) ---------------------------

CRASH = _msg("Deployment crashed for svc", "notify@railway.app", 0.2)


def _future_epoch(monkeypatch):
    import mailbox_janitor as mj
    monkeypatch.setattr(mj, "_KEYWORD_EPOCH", NOW - timedelta(days=365))


def test_a_new_escalation_is_red_and_is_tagged_in_one_store(monkeypatch) -> None:
    _future_epoch(monkeypatch)
    conn = _Conn([CRASH, _msg("Deployment crashed for other", "notify@railway.app", 0.1)])
    _patch(conn, monkeypatch)
    state, f, _ = sweep("h", "u", "p", 14, dry_run=False)
    assert state == OK and len(f["escalate"]) == 2 and f["still_in_window"] == []
    assert conn.marked == [("1,2", "$AltEscalated")] and f["marked"] == 2
    assert conn.deleted == []


def test_an_already_tagged_escalation_is_a_note_not_a_finding(monkeypatch) -> None:
    _future_epoch(monkeypatch)
    for after in (False, True):
        conn = _Conn([CRASH])
        conn.tagged = {b"1"}
        conn.flags_after_literal = after
        _patch(conn, monkeypatch)
        state, f, _ = sweep("h", "u", "p", 14, dry_run=False)
        assert state == OK and f["escalate"] == [] and len(f["still_in_window"]) == 1
        assert conn.marked == []


def test_a_dry_run_tags_nothing_so_the_message_stays_new(monkeypatch) -> None:
    _future_epoch(monkeypatch)
    conn = _Conn([CRASH])
    _patch(conn, monkeypatch)
    _, f, _ = sweep("h", "u", "p", 14, dry_run=True)
    assert len(f["escalate"]) == 1 and conn.marked == [] and f["marked"] == 0


def test_a_refused_tag_leaves_the_message_new(monkeypatch) -> None:
    _future_epoch(monkeypatch)

    class _NoKeywords(_Conn):
        def store(self, num, flags, value):
            if value != "\\Deleted":
                return ("NO", [b"keywords not permitted"])
            return super().store(num, flags, value)

    conn = _NoKeywords([CRASH])
    _patch(conn, monkeypatch)
    state, f, _ = sweep("h", "u", "p", 14, dry_run=False)
    assert state == OK and len(f["escalate"]) == 1 and f["marked"] == 0


def test_mail_from_before_the_epoch_was_already_escalated_by_the_old_regime(monkeypatch) -> None:
    import mailbox_janitor as mj
    conn = _Conn([_msg("Deployment crashed for svc", "notify@railway.app", 3),
                  _msg("Deployment crashed again", "notify@railway.app", 0.5),
                  _msg("Deployment crashed undated", "notify@railway.app", None)])
    _patch(conn, monkeypatch)
    monkeypatch.setattr(mj, "_KEYWORD_EPOCH", NOW - timedelta(days=1))
    _, f, _ = sweep("h", "u", "p", 14, dry_run=False)
    assert len(f["still_in_window"]) == 1
    # An undated message can never be shown to predate anything: it is NEW.
    assert len(f["escalate"]) == 2 and conn.marked == [("2,3", "$AltEscalated")]


def test_main_is_green_on_old_mail_and_red_on_new(monkeypatch) -> None:
    import contextlib
    import io
    import mailbox_janitor as mj
    _future_epoch(monkeypatch)
    for k, v in {"JANITOR_IMAP_HOST": "h", "JANITOR_IMAP_USER": "u",
                 "JANITOR_IMAP_PASSWORD": "p", "JANITOR_DRY_RUN": "false"}.items():
        monkeypatch.setenv(k, v)
    conn = _Conn([CRASH])
    conn.tagged = {b"1"}
    _patch(conn, monkeypatch)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert mj.main() == 0
    assert "ALREADY ESCALATED" in out.getvalue() and "NEW SUBJECTS" not in out.getvalue()
    conn2 = _Conn([CRASH])
    _patch(conn2, monkeypatch)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        # 4, not 2. A mailbox holding new mail is a WORKING janitor.
        assert mj.main() == 4
    assert "NEW SUBJECTS" in out.getvalue()


def test_a_found_escalation_is_never_confused_with_a_refused_login(monkeypatch):
    """THE AMBIGUITY THIS CLOSES.

    Both returned 2, so the workflow could only say "needs a human, OR
    the login was refused". On 2026-09-23 that reading sent someone to
    reset two WORKING mailbox passwords -- which would also have broken
    the error-triage cron and the DMARC check, since all three share
    those credentials.

    The two states share nothing but being red. 2 means rotate a
    password. 4 means read your mail. An alarm that makes the reader
    guess between them is expensive in exactly one direction.
    """
    import contextlib
    import io

    import mailbox_janitor as mj

    _future_epoch(monkeypatch)
    for k, v in {"JANITOR_IMAP_HOST": "h", "JANITOR_IMAP_USER": "u",
                 "JANITOR_IMAP_PASSWORD": "p", "JANITOR_DRY_RUN": "false"}.items():
        monkeypatch.setenv(k, v)

    conn = _Conn([CRASH])
    _patch(conn, monkeypatch)
    with contextlib.redirect_stdout(io.StringIO()):
        found = mj.main()

    rejected = _Conn([], refuse_login=True)
    _patch(rejected, monkeypatch)
    with contextlib.redirect_stdout(io.StringIO()) as out:
        refused = mj.main()

    assert found == 4, "mail to read is not a credential fault"
    assert refused == 2, "a refused login must keep its own code"
    assert found != refused
    assert "Rotate the mailbox password" in out.getvalue()



# This suite is unittest, not pytest (#288). Without this, every test above is
# collected as nothing at all and the file passes by never running.
from _pytest_bridge import bind  # noqa: E402

SENTRY = "Sentry <noreply@md.getsentry.com>"
TIMEOUT = "ATR-SANDBOX-4F APIError: canceling statement due to statement timeout"


def _msg_dated(date):
    import email.message
    m = email.message.Message()
    if date:
        m["Date"] = date
    return m


def test_sandbox_statement_timeout_digest_from_sentry_is_known_but_only_before_the_fix():
    from mailbox_janitor import _sentry_age_gate
    assert _classify(TIMEOUT, SENTRY) == "sentry: known statement timeout"
    known = _classify(TIMEOUT, SENTRY)
    old = _sentry_age_gate(known, datetime(2026, 12, 15, 10, tzinfo=timezone.utc))
    assert old == "sentry: known statement timeout" and old not in _ESCALATE_CLASSES
    for received in (datetime(2026, 12, 21, tzinfo=timezone.utc), datetime(2026, 12, 27, 10, tzinfo=timezone.utc), None):
        late = _sentry_age_gate(known, received)
        assert late == "sentry: statement timeout after the fix" and late in _ESCALATE_CLASSES


def test_a_backdated_date_header_cannot_hide_a_newly_received_sentry_digest(monkeypatch) -> None:
    """Date is written by the sender; INTERNALDATE is the receiving server's own clock."""
    backdated = _msg(TIMEOUT, SENTRY, 13)  # Date header says 13 days ago, before the fix
    conn = _Conn([backdated])
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert any("statement timeout" in k for k in f["escalate"]), f["escalate"]


def test_a_digest_the_server_received_before_the_fix_stays_known(monkeypatch) -> None:
    conn = _Conn([_msg(TIMEOUT, SENTRY, 13)])
    conn.received[b"1"] = datetime(2026, 12, 15, 10, tzinfo=timezone.utc)
    _patch(conn, monkeypatch)
    _s, f, _d = sweep("h", "u", "pw", retain_days=14, dry_run=True)
    assert not f["escalate"], f["escalate"]


def test_a_production_tag_other_sentry_mail_or_a_spoofed_sender_stays_other():
    assert _classify("ATR-PRODUCTION-4F APIError: canceling statement due to statement timeout", SENTRY) == "other"
    assert _classify("ATR-SANDBOX-50 KeyError: 'plan'", SENTRY) == "other"
    assert _classify(TIMEOUT, "someone@example.com") == "other"
    assert _classify(f"Sentry md.getsentry.com {TIMEOUT}", "someone@example.com") == "other"
    for bad in ("Sentry <notice@md.getsentry.com.example.org>",
                "noreply@md.getsentry.com <attacker@example.com>",
                "\"@md.getsentry.com\" <attacker@example.com>",
                "Sentry <noreply@md.getsentry.com>, Other <x@example.com>",
                "Sentry <noreply@evilmd.getsentry.com>",
                "Sentry <@md.getsentry.com>", "", "md.getsentry.com"):
        assert _classify(TIMEOUT, bad) == "other", bad


MailboxJanitorTests = bind(globals(), "MailboxJanitorTests")

