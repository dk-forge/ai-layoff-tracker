"""Send the email digest. Dormant until a transport key exists.

WHAT THIS IS AND WHAT IT IS NOT.

The signup half already existed and is complete: double opt in, token confirm,
one click unsubscribe, a retention purge, and a keyed counts only stats route.
What did not exist was anything that puts a digest on the wire. This is that.

WHERE THE NUMBERS COME FROM.

Nowhere new. The site composes the sections through its own public /aggregate
and /query endpoints (includes/subscribe.php, alt_digest_compose_layoff), which
is the same code path the tracker page itself reads. There is deliberately no
second definition of a headline number in this file: if the digest and the page
ever disagreed, the digest would be the wrong one and nobody would know. A
figure the endpoint cannot supply is OMITTED. Nothing here fills a gap with a
guess, a carried forward value, or a zero.

WHERE THE ADDRESSES GO.

They stay on the WordPress host except for the moment of relay. This job asks
the keyed /digest-recipients route for the rows due in this period, holds them
in memory, hands each to the transport, and posts back COUNTS and ROW IDS. No
address is printed, logged, or written to disk at any point: log lines carry
`redacted()`, and the provider error scrubber takes any address out of a
provider's own message before it can reach a run log.

DORMANCY.

The default transport is dryrun. A named provider with no credential falls back
to dryrun with a notice naming the exact secret. Both exit 0. A missing key is
a state, not a failure, and a red run for it would train the owner to ignore
red runs.

Env:
  WP_SITE_URL, WP_API_KEY          required, as everywhere else
  DIGEST_TRANSPORT                 dryrun (default) | resend | smtp
  RESEND_API_KEY                   required only for resend
  DIGEST_SMTP_HOST/_PORT/_USER/_PASSWORD    required only for smtp
  DIGEST_FROM, DIGEST_REPLY_TO     identity on the verified domain
  DIGEST_FREQ                      daily | weekly | monthly | auto (default auto).
                                   auto sends daily every day and weekly as
                                   well on a Monday, as two passes in one run.
                                   Naming a tier forces that one, on any day,
                                   and overrides DIGEST_CRON below.
  DIGEST_CRON                      the cron line that triggered this run
                                   (github.event.schedule). Names the slot, so
                                   the tier is read from the schedule rather
                                   than chosen. Two UTC ticks are scheduled per
                                   slot and this is how the one that is not
                                   6:00 / 7:30 Eastern today exits 0 having
                                   done nothing. See railway/digest_slot.py.
  DIGEST_VERIFY_ONLY=1             prove the credential and stop. Connects,
                                   authenticates and hangs up. Reads no
                                   recipient, builds no message, stamps
                                   nothing. Exit 2 only if the relay
                                   REFUSES the credential.
  DIGEST_DRY_RUN=1                 render everything, send nothing
  DIGEST_LIMIT                     stop after N recipients for the whole run,
                                   both tiers together (a first live send)
  DIGEST_PREVIEW=1                 when NOBODY is due, render the live sections
                                   once against a placeholder address so the
                                   email can be read. Ignored by any transport
                                   that sends.
  DIGEST_TEST_TO                   one nominated address. Renders the LIVE
                                   payload for this tier and sends it there
                                   and nowhere else. Reads no subscriber row,
                                   writes none, stamps no last_sent column and
                                   closes no send row.
  DIGEST_TEST_LISTS                which composed sections that one test
                                   message carries, comma separated
                                   (layoff, talent, articles). Default: all of
                                   them, which is what a subscriber to all
                                   three receives.
"""
from __future__ import annotations

try:
    import blog_read_cache as blog_reads
except ModuleNotFoundError:
    from railway import blog_read_cache as blog_reads

import datetime
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import digest_gate
import digest_layout
import digest_slot
import digest_utm
import http_retry
from digest_transport import (ABSENT, OK, REJECTED, UNKNOWN,  # noqa: F401
                              CredentialCheck, DigestPolicyError, Message,
                              TransportError, _scrub, resolve_transport,
                              sender_identity)

UA = "AiLayoffTracker/1.0 (+https://asktherecruiter.com)"

# Politeness pause between messages. Every provider rate limits, and the cheap
# tiers limit hardest. This list is measured in hundreds, so a tenth of a second
# costs a minute on a big send and removes a whole class of failure.
PAUSE_SECONDS = float(os.environ.get("DIGEST_PAUSE", "0.12"))


def _site() -> str:
    return os.environ.get("WP_SITE_URL", "").rstrip("/")


def _key() -> str:
    return os.environ.get("WP_API_KEY", "")


def _call(path: str, params=None, payload=None, timeout: int = 45):
    """One keyed call to the site. Returns parsed JSON or raises."""
    url = f"{_site()}/wp-json/layoffs/v1/{path.lstrip('/')}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        url, data=data,
        headers={"X-Layoff-API-Key": _key(), "User-Agent": UA,
                 "Content-Type": "application/json"},
        method="POST" if data is not None else "GET")
    with blog_reads.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


def _flag(name: str) -> bool:
    """One reading of a yes/no environment variable."""
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes"}


def _today():
    """Today in UTC. One place to read the clock, so a test can pin the day."""
    return datetime.datetime.now(datetime.timezone.utc).date()


# The tiers this sender knows, read from the schedule rather than typed twice:
# a slot digest_slot.py schedules is a tier DIGEST_FREQ may force, and nothing
# else is. Order is the order they are sent on a day that carries several.
TIERS = tuple(dict.fromkeys(entry[0] for entry in digest_slot.SEND_TIMES.values()))


def resolve_freqs(env=None, today=None) -> tuple:
    """Which tiers run today, in the order they are sent.

    `auto` mirrors the site's own cron exactly: daily every day, weekly
    ADDITIONALLY on Mondays UTC. One schedule, so there is one thing to
    watch, and two passes inside the one run on a Monday.

    THE DEFECT THIS ANSWERS, 2026-08-17. This returned a single tier, and on
    a Monday that tier was weekly rather than daily. The workflow runs once a
    day and this function chose what it sent, so every daily subscriber
    received nothing on a Monday. It was silent, it was weekly, and the
    docstring above described the intended behaviour the whole time.

    A subscriber who takes both tiers now receives two emails on a Monday.
    That follows from their own two choices, and it is not merged: merging
    would need the daily pass to know what the weekly pass is about to say.
    The two passes cannot suppress each other either, because the server side
    guard is per tier. See alt_digest_last_sent_column() in subscribe.php.

    DIGEST_FREQ still forces exactly one tier on any day of the week. That is
    what the workflow dispatch input is for.
    """
    env = os.environ if env is None else env
    choice = (env.get("DIGEST_FREQ") or "auto").strip().lower()
    if choice in TIERS:
        return (choice,)
    today = today or _today()
    freqs = ["daily"]
    if today.isoweekday() == 1:
        freqs.append("weekly")
    # The 1st of the month adds the monthly edition, mirroring the scheduled
    # 9:00 Eastern slot (digest_slot.SEND_TIMES) so a manual run on the 1st
    # and the cron agree about what the day carries.
    if today.day == 1:
        freqs.append("monthly")
    return tuple(freqs)


def slot_decision(env=None, today=None):
    """(freqs, skip_reason) for this invocation. One of the two is always empty.

    THE SCHEDULE IS NOW TWO SLOTS, AND THE COMMENT THIS REPLACES ARGUED AGAINST
    THAT. It said: "two schedules is two things to watch, and the reason this
    slot is ten minutes after the site's own is that there is exactly one of
    them." That was written after the 2026-08-17 defect, in which this job ran
    once a day and CHOSE which tier to send, choosing weekly on a Monday, so
    every daily subscriber got nothing on a Monday and nothing said so.

    Read the defect again and it is not about the number of schedules. It is
    about a job SELECTING one of several tiers with no external record of what
    it was supposed to do. A tick that carries its own identity - "I am the
    6:00 Eastern daily slot" - cannot make that mistake, because there is
    nothing left to choose. Two such ticks are two facts, not two guesses.

    What splitting genuinely costs is a second thing that can fail silently:
    the weekly slot could stop firing while the daily one carries on, and the
    mailer's health row would be stamped fresh every day by the daily pass.
    That is paid for, not waved away. Every weekly pass writes its OWN health
    row (`digest_weekly`, see _record_weekly_liveness) whose ceiling is sized
    to the weekly cadence, and ops_status reads it and raises an issue. Do not
    remove that row and leave the split schedule standing.

    THE ORDER OF PRECEDENCE, and each is deliberate:

      1. An explicit DIGEST_FREQ wins, on any day, from any trigger. That is
         what the workflow_dispatch input is for and a human asked for it.
      2. DIGEST_CRON (github.event.schedule) names the slot. digest_slot
         decides whether this tick is the one whose Eastern wall clock matches,
         and a tick that is not ours sends nothing and exits 0.
      3. No cron and no freq - a manual run, or a local one - falls back to
         resolve_freqs, the pre-existing behaviour.

    AN UNREADABLE CRON FALLS FORWARD, NEVER SILENT. If DIGEST_CRON is set to
    something this cannot parse, the answer is resolve_freqs and a loud
    warning, not a skip. The server side per period guard means a second
    delivery attempt in the same period finds nobody due, so sending twice is
    harmless and not sending at all is an edition nobody receives. The
    fallback direction is always "the sender keeps working".
    """
    env = os.environ if env is None else env
    if (env.get("DIGEST_FREQ") or "").strip().lower() in TIERS:
        return resolve_freqs(env=env, today=today), ""

    cron = (env.get("DIGEST_CRON") or "").strip()
    if not cron:
        return resolve_freqs(env=env, today=today), ""

    try:
        tier, reason = digest_slot.tier_for_cron(cron, on_date=today or _today())
    except digest_slot.UnreadableCron as exc:
        print(f"::warning::DIGEST_CRON={cron!r} could not be read ({exc}), so "
              f"the daylight-saving guard was skipped and this run falls back "
              f"to the day-of-week rule. It may send a period that has already "
              f"gone out, which the per-period guard on the site absorbs. An "
              f"unreadable schedule must never turn into a missed edition.")
        return resolve_freqs(env=env, today=today), ""
    if tier is None:
        return (), reason
    print(f"digest: {reason}")
    # THE DELAY, VISIBLE. Measured 2026-09-06 to 2026-09-11 the daily tick
    # started four hours late every day and nothing in the log said so. This
    # changes nothing about what is sent: the slot above was judged from the
    # cron string, and this line only compares that minute to when the runner
    # actually started (GitHub's own stamp when it has one).
    late = digest_slot.late_tick_line(cron, _run_started_at(env))
    if late:
        print(f"digest: {late}")
    return (tier,), ""


def _run_started_at(env=None):
    """When this run began, as an aware UTC datetime.

    GITHUB_RUN_STARTED_AT is not a documented default variable, so the
    workflow may or may not set it; the process start clock is the fallback,
    read once at import so a slow install does not count as delay twice.
    """
    env = os.environ if env is None else env
    raw = (env.get("GITHUB_RUN_STARTED_AT") or "").strip()
    if raw:
        try:
            stamp = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=datetime.timezone.utc)
            return stamp.astimezone(datetime.timezone.utc)
        except ValueError:
            pass
    return PROCESS_STARTED_AT


PROCESS_STARTED_AT = datetime.datetime.now(datetime.timezone.utc)


# ---------------------------------------------------------------------------
# Reading the list through a host that is having a moment
# ---------------------------------------------------------------------------
#
# THE DEFECT THIS ANSWERS, 2026-08-19 (run 32282266653). A scheduled send landed
# while an FTPS deploy was mid-flight, the recipient route answered the 503 that
# WordPress deliberately returns in its maintenance window, and this job printed
#
#     ::error::could not read the recipient list: HTTP 503
#
# and exited 1. Three things were wrong with that at once. The send was skipped
# and nobody was mailed for the day. The run went red, and a red run mails the
# owner a CI alert, for a condition that is neither a defect nor actionable -
# the exact "an outage manufactures red runs which manufacture alerts" shape
# CLAUDE.md warns about. And the skip looked like an infrastructure blip, so
# nothing anywhere recorded that a digest had not gone out.
#
# 503 IS UNKNOWN, NEVER FAIL, matching every other live check against this host
# (subscriber_routes.py, data_integrity.py, published_figures.py). The site
# answered, and answered with the status it returns while a deploy is landing.
#
# But UNKNOWN is a third state, not a quiet pass. A send that did not happen
# because the host was mid-deploy has to be visibly distinguishable from a send
# that had nobody due - `0 sent of 0 eligible` was true, complete and said
# nothing for three days while the credential was dead. So a skipped send names
# itself in the mailer's health row, where ops_status and the weekly digest read
# it, and the run exits 3 (could not tell), never 0 and never 1.
#
# RETRYING BEATS SKIPPING. A deploy window is seconds to a couple of minutes, so
# four more attempts over roughly three minutes usually turn this into a
# non-event and nobody is skipped at all.

# WHAT IS WORTH TRYING AGAIN: the repo's ONE definition, imported rather than
# re-derived. http_retry exists because a retry that lived in one file was
# re-derived by the next scan and drifted, and tests/test_job_deferrals.py
# holds that line.
RETRY_STATUSES = http_retry.TRANSIENT

# WHAT IS NOT OUR DEFECT: the same set minus 500. The two questions are
# genuinely different and collapsing them loses one of them.
#
#   "retry it?"  - yes for a 500 too. The host emits them under load and one
#                  more attempt is free.
#   "excuse it?" - no for a 500. That is PHP erroring INSIDE our own route, on
#                  exactly the path this job exists to read, and a 500 that
#                  survives five attempts is a defect. Excusing it is the F27
#                  failure: a guard that stays green forever.
#
# Everything else in the set is the host's front door rather than our code:
# 503 is WordPress's own maintenance response, 502/504 are the gateway giving
# up, 408/429 are it asking us to wait, 52x are Cloudflare.
EXCUSABLE_STATUSES = frozenset(RETRY_STATUSES) - {500}

# BOUND EVERY ATTEMPT, NOT ONLY THE LOOP. A hung socket with an unbounded read
# is the same defect one layer up: the outer retry never gets its second turn
# and the job burns its whole timeout waiting on one dead connection. So each
# attempt carries its own timeout, and the worst case is arithmetic:
# 5 * 30s of request + 15+30+60+90s of waiting = under 6 minutes, against a
# workflow timeout of 20. A transient halt stops the run, so a Monday's two
# tiers cannot both spend it.
RECIPIENT_ATTEMPTS = 5
RECIPIENT_TIMEOUT_S = 30
RECIPIENT_BACKOFF_S = (15, 30, 60, 90)


def transient_reason(exc):
    """Why this failure is the host having a moment, or None if it is a defect.

    Ordering matters: HTTPError is a URLError is an OSError, so the most
    specific class is read first and an HTTP status we do NOT excuse falls
    through to None rather than being caught by a broader arm below.
    """
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code == 503:
            return "HTTP 503: the site is in its deploy maintenance window"
        if exc.code in EXCUSABLE_STATUSES:
            return f"HTTP {exc.code}: the shared host did not answer"
        return None
    if isinstance(exc, urllib.error.URLError):
        return f"the host could not be reached ({exc.reason})"
    if isinstance(exc, (socket.timeout, TimeoutError, ConnectionError, OSError)):
        return f"the connection to the host failed ({exc})"
    if isinstance(exc, ValueError):
        # A 200 carrying an error page rather than JSON. The route did not
        # answer us; it did not answer us WRONGLY either.
        return "the host answered with a body that was not JSON"
    return None


# What a recipient read produced. `kind` is the only thing the caller branches
# on, so a new outcome cannot be silently read as one of the old ones.
OK_READ, NO_ROUTE, TRANSIENT, FAULT = "ok", "no_route", "transient", "fault"


def read_recipients(freq, attempts=RECIPIENT_ATTEMPTS, sleep=None):
    """(payload, kind, detail). Never raises.

    WHAT A FAILED ATTEMPT CAN LEAVE BEHIND, and why retrying is safe.

    /digest-recipients is not a pure read: it opens a row in the sends table
    before composing, captures an unpublished edition against that id, and
    stamps the tier's external claim (includes/digest-api.php). So an attempt
    whose RESPONSE was lost can leave residue on the server. Each piece was
    checked:

      no address is mailed twice. A message is only ever built from a payload
      we received, so an attempt that produced no payload sent nothing, and the
      next attempt reads the due rows afresh.

      no `last_sent_daily` / `last_sent_weekly` is stamped. Only
      /digest-complete writes those, and it is called once, at the end, under
      `send_id > 0`. The retry cannot hide anybody from tomorrow.

      the claim is idempotent. It is one timestamp per tier, overwritten, and
      its only effect is that the in-WordPress wp_mail sender stands down -
      which is what we want while this job is the one handling the tier.

      the send row is the one piece of residue: a lost response leaves an open
      row reading 0 of 0, and the retry opens a fresh one. That is a log row,
      not a delivery, and it is why the attempt count is 5 rather than 50.

    A 503 in particular leaves nothing at all: WordPress serves its maintenance
    response before any REST handler runs, so the route's body never executed.
    """
    # Looked up at CALL time, not bound as a default. A default of `time.sleep`
    # captures the function object at import and no later patch of it can be
    # seen - which made the suite sleep for real, three and a quarter minutes a
    # test, exactly as production would.
    sleep = time.sleep if sleep is None else sleep
    last, verdict = "", TRANSIENT
    for attempt in range(1, max(1, attempts) + 1):
        try:
            return _call("digest-recipients", {"freq": freq},
                         timeout=RECIPIENT_TIMEOUT_S), OK_READ, ""
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None, NO_ROUTE, "the site has no /digest-recipients route"
            if exc.code not in RETRY_STATUSES:
                return None, FAULT, f"the recipient route returned HTTP {exc.code}"
            fault = f"the recipient route returned HTTP {exc.code}"
            last = transient_reason(exc)
            if last is None:
                # Retried because it might be a blip; NOT excused if it is not.
                # A 500 is our own route erroring, and five of them is a defect.
                last, verdict = fault, FAULT
            else:
                verdict = TRANSIENT
        except Exception as exc:                          # noqa: BLE001
            last = transient_reason(exc)
            if last is None:
                return None, FAULT, f"the recipient route could not be read: {exc}"
            verdict = TRANSIENT
        if attempt < max(1, attempts):
            pause = RECIPIENT_BACKOFF_S[min(attempt, len(RECIPIENT_BACKOFF_S)) - 1]
            print(f"::warning::recipient list not readable ({last}); "
                  f"attempt {attempt} of {attempts}, retrying in {pause}s")
            sleep(pause)
    return None, verdict, f"{last}; still there after {attempts} attempt(s)"


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------

def usable_sections(payload: dict, wanted) -> list:
    """The sections that actually have something true to say.

    THE OMISSION RULE. A section reaches a reader only when the site handed us
    BOTH rendered parts for it. The composer returns nothing at all when its
    endpoint errors or when the period holds no entries, and this refuses to
    paper over that: an absent section is absent from the email. There is no
    branch here that substitutes a zero, a previous period, or a phrase like
    "no data available" dressed up as a figure.
    """
    out = []
    sections = payload.get("sections") or {}
    for name in wanted:
        section = sections.get(name)
        if not isinstance(section, dict):
            continue
        html = (section.get("html") or "").strip()
        text = (section.get("text") or "").strip()
        if html and text:
            # The fourth member is the section's own inbox snippet, composed
            # by the site for the 130-character ceiling. An older plugin build
            # sends no such field, and '' is the honest value for that: it
            # means "fall back", and digest_layout falls back to a line that
            # still describes THIS section rather than walking to another one.
            # The fourth member is the section's own inbox snippet; the fifth
            # is its (metric, minor) fragment for the subject line. Both are
            # composed by the SITE, because both carry a figure and
            # digest_layout may not produce one. An older plugin build sends
            # neither, and '' is the honest value for that.
            out.append((name, html, text,
                        (section.get("preheader") or "").strip(),
                        ((section.get("metric") or "").strip(),
                         bool(section.get("minor")))))
    # LAYOFF NEWS LEADS (owner, 2026-11-04): career reads are the secondary
    # section and always come last, whatever order the lists arrive in.
    return [p for p in out if p[0] != "articles"] + [p for p in out if p[0] == "articles"]


def _same_site(url: str, reference: str) -> bool:
    """Is `url` on the same host as the unsubscribe link the site gave us?

    The unsubscribe URL is the one address in the payload we already trust to
    be ours, so it is the reference. This is not a formality: everything in the
    payload arrives over the network, and a link we print in a mail body under
    our own name has to be a link home.
    """
    try:
        a = urllib.parse.urlsplit(url)
        b = urllib.parse.urlsplit(reference)
    except ValueError:
        return False
    if a.scheme != "https" or a.username or a.password:
        return False
    return bool(a.hostname) and a.hostname.lower() == (b.hostname or "").lower()


def _kicker(payload: dict) -> str:
    """The masthead's second line: which tier this is, and for what window.

    Both facts come from the payload the site sent. When it carries a date
    this cannot read, the line is omitted rather than filled in.
    """
    # THE WEEKLY LEADS WITH WHEN ITS WINDOW ENDED. See
    # digest_layout.body_dateline: a bare range makes a reader work out how
    # current the edition is, and "week ending Sunday, August 16" answers it in
    # the first three words. The ISO week follows, for citation.
    #
    # BODY ONLY. The subject keeps period_phrase, because the subject was
    # settled with the owner and is not being reopened here.
    phrase = digest_layout.body_dateline(payload) or \
        digest_layout.period_phrase(payload)
    if not phrase:
        return ""
    freq = str(payload.get("freq") or "").strip().lower()
    # "Edition" rather than "digest", because the word a masthead uses is the
    # word a reader takes for what this is.
    tier = {"weekly": "Weekly edition", "daily": "Daily edition",
            "monthly": "Monthly edition"}.get(freq, "Edition")
    return f"{tier}, {phrase}"


IMAGE_CHARTS = False  # email redesign 2026-10-28: table bars only, see build_message


# The talent section reserves a place for each reader's "Open roles now" (plugin
# includes/digest-talent-briefing.php: alt_talent_slot_html / alt_talent_slot_text).
_SLOT_HTML = "<!--alt:open-roles-slot-->"
_SLOT_TEXT = "[[alt:open-roles-slot]]"
OPEN_ROLES_START = "<!--alt:open-roles-start-->"
OPEN_ROLES_END = "<!--alt:open-roles-end-->"


def _strip_slot(value: str, slot: str, line: str = "") -> str:
    """The slot removed. In the text part the whole marker line goes."""
    if line:
        value = value.replace("\n" + slot + "\n", "\n")
    return value.replace(slot, "")


def _fill_open_roles_slot(parts: list, html: str, text: str) -> bool:
    """Put the reader's open roles where the talent section reserved it.

    Mutates `parts` in place and returns True when a slot was filled. The HTML
    is bracketed by start/end comments so digest_layout.arrange_section can keep
    the block whole, right after the section's opening, instead of sorting its
    country headings among the section's own.
    """
    for i, part in enumerate(parts):
        if _SLOT_HTML in part[1] and _SLOT_TEXT in part[2]:
            parts[i] = (part[0],
                        part[1].replace(_SLOT_HTML, OPEN_ROLES_START + html + OPEN_ROLES_END, 1),
                        part[2].replace(_SLOT_TEXT, text + "\n", 1),
                        *part[3:])
            return True
    return False


DEAD_LINKS: set = set()  # filled by _quality_gate from the link check


def build_message(payload: dict, recipient: dict, from_addr: str,
                  reply_to: str) -> Message | None:
    """One rendered digest, or None when this person has nothing due.

    The footer is built per recipient because the unsubscribe link is theirs
    alone. Everything above it was composed once for the whole send.
    """
    unsub = (recipient.get("unsub_url") or "").strip()
    if not unsub.startswith("https://"):
        return None
    parts = usable_sections(payload, recipient.get("lists") or [])
    if not parts:
        return None
    # Career reads never make up a layoff-list reader's whole edition (owner,
    # 2026-11-04). The plugin's twin: alt_digest_articles_only_for_layoff_reader.
    if "layoff" in (recipient.get("lists") or []) and [p[0] for p in parts] == ["articles"]:
        return None
    # NEAR YOU (plugin includes/digest-near-you.php, todo#3738): the reader's own
    # place, or a one-line prompt when none is saved. First, layoff readers only,
    # never a reason to send on its own.
    near = recipient.get("near_you_section")
    if (isinstance(near, dict) and "layoff" in (recipient.get("lists") or [])
            and (near.get("html") or "").strip() and (near.get("text") or "").strip()):
        parts.insert(0, ("near_you", near["html"].strip(), near["text"].strip(),
                         "", ("", True)))
    # COMPANY / STATE FOLLOWS (plugin includes/follows.php). Composed by the
    # site per recipient, because it carries figures; appended AFTER the
    # sections the reader consented to, and only for layoff-list readers. It
    # is never a reason to send on its own: the check above already returned.
    follow = recipient.get("follow_section")
    if (isinstance(follow, dict) and "layoff" in (recipient.get("lists") or [])
            and (follow.get("html") or "").strip() and (follow.get("text") or "").strip()):
        parts.append(("follows", follow["html"].strip(), follow["text"].strip(),
                      "", ("", True)))
    # TALENT FOLLOWS (a city or employer on the talent tracker, owner ruling
    # 2026-10-18): same rules, for talent-list readers only.
    tfollow = recipient.get("talent_follow_section")
    if (isinstance(tfollow, dict) and "talent" in (recipient.get("lists") or [])
            and (tfollow.get("html") or "").strip() and (tfollow.get("text") or "").strip()):
        parts.append(("talent_follows", tfollow["html"].strip(), tfollow["text"].strip(),
                      "", ("", True)))
    # OPEN ROLES NOW (owner ruling 2026-11-13): composed by the talent plugin
    # per recipient in their country and topic; same rules as talent follows.
    oroles = recipient.get("open_roles_section")
    # Owner request 2026-11-15: layoff readers get it on the DAILY only.
    lists_ = recipient.get("lists") or []
    wants_roles = ("talent" in lists_
                   or ("layoff" in lists_
                       and str(payload.get("freq") or "").strip().lower() == "daily"))
    if (isinstance(oroles, dict) and wants_roles
            and (oroles.get("html") or "").strip() and (oroles.get("text") or "").strip()):
        # RIGHT AFTER "AT A GLANCE" (todo#3364): the talent section reserves a
        # slot for it. A reader with no talent section (layoff daily) has no
        # slot, and the block stays a section of its own at the end.
        if not _fill_open_roles_slot(parts, oroles["html"].strip(), oroles["text"].strip()):
            parts.append(("open_roles", oroles["html"].strip(), oroles["text"].strip(),
                          "", ("", True)))
    # An unfilled slot never reaches a reader.
    parts = [(p[0], _strip_slot(p[1], _SLOT_HTML), _strip_slot(p[2], _SLOT_TEXT, "\n"), *p[3:])
             for p in parts]
    # Source links the gate found dead (4xx on another host) are unlinked, not sent.
    if DEAD_LINKS:
        parts = [(p[0], digest_gate.unlink_dead(p[1], DEAD_LINKS),
                  digest_gate.strip_dead_text(p[2], DEAD_LINKS), *p[3:]) for p in parts]

    # A way to change WHAT you get, beside the way to stop everything. One
    # click unsubscribe is a blunt instrument: a reader who wants one of three
    # lists and receives three has exactly one button, and pressing it costs us
    # the other two.
    #
    # The URL comes from the site, never from here. An older plugin build does
    # not send the field, and a link guessed into a million inboxes is worse
    # than no link, so an absent or foreign one is simply omitted.
    #
    # 2026-09-27: the link is the reader's OWN preferences page, signed per
    # row, so it comes per RECIPIENT. The payload-level manage_url is the
    # signup form and no longer matches the footer's words, so it is not used;
    # an older plugin that sends no per-recipient URL gets no manage line.
    manage = str(recipient.get("manage_url") or "").strip()
    if not (manage.startswith("https://") and _same_site(manage, unsub)):
        manage = ""
    # Presentation lives in digest_layout: a table shell, every rule inline on
    # the element, and no style block at all, because a forward deletes the
    # head and every style block with it. No figure is composed there either.
    # The subject header is set here, not by render_html, so the same
    # no-em-dash boundary (digest_layout.plain_dashes) is applied here.
    # The personal "near you" block is body only: it never leads the subject,
    # the preview line or the CTA campaign (todo#3738).
    head_parts = [p for p in parts if p[0] != "near_you"] or parts
    subject = digest_layout.with_subject_emoji(
        digest_layout.plain_dashes(digest_layout.subject_line(payload, head_parts)), head_parts)
    if int(payload.get("send_id") or 0) == 0 and int(recipient.get("id") or 0) == 0 and recipient.get("email"):
        # A test send is stamped with the minute so Gmail does not fold it into
        # an earlier edition's thread and hide every repeated line behind "..."
        # (seen 2026-12-01: the owner saw only the lines that differed).
        subject = f"{subject} [test {datetime.datetime.now(datetime.timezone.utc).strftime('%H:%M')}]"
    kicker = _kicker(payload)
    # ONE LINE, AND ONLY WHEN THE SEND IS LATE. See digest_layout.staleness_note
    # for the threshold and for why an unconditional caveat would be worse than
    # none. On the normal Monday 07:30 Eastern slot this is empty.
    notice = digest_layout.staleness_note(payload)
    # The week-numbering convention, and only on the tier that prints a week
    # number. See digest_layout.WEEK_CONVENTION for why it is stated at all.
    edition_note = (digest_layout.WEEK_CONVENTION
                    if str(payload.get("freq") or "").strip().lower() == "weekly"
                    else "")
    # The resume line's link comes from the site like the manage URL, and is
    # held to the same rule: a link printed under our name has to go home.
    resume = str(payload.get("resume_cta_url") or "").strip()
    if not _same_site(resume, unsub):
        resume = ""
    # Up to three inline PNG charts and the dark-mode override (owner decision
    # 2026-10-15). The charts travel inside the message as Content-ID parts,
    # so opening it still fetches nothing; see email_charts.
    # EMAIL REDESIGN 2026-10-28 (owner OK "yes please", 2026-10-28): every
    # chart is a table of horizontal bars again. The PNG charts carried a
    # one-row figures table under them that could not shrink below ~425px, so
    # the weekly scrolled sideways on a 390px phone. `images` stays a list so
    # the transport contract is unchanged. IMAGE_CHARTS turns the PNG path
    # back on in one place; the transport tests still exercise it.
    images: list = []
    cta = digest_layout.cta_url(str(payload.get("to") or ""),
                                str(payload.get("freq") or "daily"),
                                str(head_parts[0][0]) if head_parts else "articles")
    html = digest_layout.render_html(
        parts, subject=subject, preheader=digest_layout.preheader_text(head_parts),
        kicker=kicker, notice=notice, unsub_url=unsub, manage_url=manage,
        edition_note=edition_note, resume_url=resume, images=images if IMAGE_CHARTS else None,
        dark_mode=True, cta=cta)
    text = digest_layout.render_text(parts, kicker=kicker, notice=notice, cta=cta,
                                     unsub_url=unsub,
                                     manage_url=manage, edition_note=edition_note,
                                     resume_url=resume)
    # UTM tags on every link to our own site (owner goal 2026-11-13). Applied
    # to the finished bodies so a link added anywhere upstream is covered; the
    # reader's unsubscribe and preferences links are never touched. See
    # digest_utm for what is tagged and why.
    hosts = digest_utm.own_hosts(unsub)
    tier = str(payload.get("freq") or "")
    html = digest_utm.tag_html(html, tier, hosts)
    text = digest_utm.tag_text(text, tier, hosts)

    return Message(
        to=str(recipient.get("email") or ""),
        subject=subject,
        html=html,
        text=text,
        from_addr=from_addr,
        reply_to=reply_to,
        images=tuple(images),
        headers={
            "List-Unsubscribe": f"<{unsub}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
            # Groups the digest as bulk mail so a vacation responder does not
            # answer it and a filter can see what it is.
            "Precedence": "bulk",
            "Auto-Submitted": "auto-generated",
            # Why this was sent and to whom (owner rule 2026-12-08).
            "X-ATR-Purpose": "digest",
            "X-ATR-Audience": f"digest-{(str(payload.get('freq') or 'daily')).lower()}",
        },
    )


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------

def send_all(payload: dict, transport, from_addr: str, reply_to: str,
             limit: int | None = None):
    """Hand every due message to the transport. Returns (sent_ids, failures).

    PER RECIPIENT FAILURE NEVER LOSES THE RUN. One address the provider refuses
    is one address, and the remaining hundreds still go out. Two kinds are told
    apart because they need different answers:

      a policy error is OUR bug in composition, is not retried, and is loud;
      a transport error is theirs, is retried once, and is counted.
    """
    recipients = payload.get("recipients") or []
    sent_ids, failures = [], []
    for index, recipient in enumerate(recipients):
        if limit is not None and len(sent_ids) >= limit:
            print(f"DIGEST_LIMIT reached at {limit}; "
                  f"{len(recipients) - index} recipient(s) not attempted this run")
            break
        message = build_message(payload, recipient, from_addr, reply_to)
        if message is None:
            continue
        label = message.redacted()
        try:
            transport.send(message)
        except DigestPolicyError as exc:
            # Composition broke a published promise. Never retried, and never
            # quietly dropped: this is a defect in this repo, not a provider
            # having a bad minute.
            print(f"::error::REFUSED to send to {label}: {exc}")
            failures.append((label, f"policy: {exc}"))
            continue
        except TransportError as exc:
            try:
                time.sleep(1.5)
                transport.send(message)
            except Exception as retry_exc:  # noqa: BLE001
                print(f"::warning::delivery failed for {label}: {_scrub(retry_exc)}")
                failures.append((label, f"transport: {_scrub(retry_exc)}"))
                continue
        except Exception as exc:  # noqa: BLE001
            print(f"::warning::unexpected failure for {label}: {_scrub(exc)}")
            failures.append((label, f"unexpected: {_scrub(exc)}"))
            continue
        sent_ids.append(int(recipient.get("id") or 0))
        if transport.sends and PAUSE_SECONDS > 0:
            time.sleep(PAUSE_SECONDS)
    return sent_ids, failures


def _record_health(status: str, entries: int, detail: str) -> None:
    """The mailer's own row. A sender that silently stops must not look green.

    COUNTS ONLY, as everywhere else touching this list. Stamped on completion,
    never before, so a fatal mid run leaves the row stale and the three day
    ceiling in ops_status and the weekly digest turns it red.
    """
    try:
        from source_health import report_source_health
        report_source_health("digest_mailer", status, entries, detail[:240])
    except Exception as exc:  # noqa: BLE001
        print(f"(digest health post skipped: {exc})")


# The weekly tier's OWN liveness row, separate from `digest_mailer` on purpose.
#
# `digest_mailer` is stamped by whichever pass ran, so once the daily tier has
# its own 6:00 Eastern slot that row is refreshed every single morning and says
# nothing whatsoever about the weekly. A weekly slot that stopped firing would
# sit behind a permanently green row. This row is written ONLY by a weekly
# pass, and its ceiling is sized to the weekly cadence (7 days + 2 of slack;
# see health_digest.MAX_AGE_DAYS and ops_status.weekly_digest_lines), so a
# missed Monday is visible by the following Wednesday.
#
# THE IN-WORDPRESS FALLBACK SENDER DELIBERATELY DOES NOT WRITE THIS ROW. Its
# subject is "did the EXTERNAL weekly sender complete a pass", which is exactly
# the thing splitting the cron put at risk. If this job stops and the WP-Cron
# fallback quietly covers the send, readers are fine and this repo still has a
# broken schedule, and that is worth an issue rather than a silence.
WEEKLY_LIVENESS_ROW = "digest_weekly"
# The monthly tier's row, for the same reason and with a ceiling sized to its
# own cadence (31 days + 4 of slack; ops_status.MONTHLY_DIGEST_MAX_AGE_DAYS and
# health_digest.MAX_AGE_DAYS agree). Armed 2026-09-06.
MONTHLY_LIVENESS_ROW = "digest_monthly"
LIVENESS_ROWS = {"weekly": WEEKLY_LIVENESS_ROW, "monthly": MONTHLY_LIVENESS_ROW}


def _record_weekly_liveness(outcome: dict) -> None:
    """Stamp the weekly tier's own row. Only a real pass counts as one."""
    reading = _slot_liveness_reading("weekly", outcome)
    if reading is None:
        return
    status, count, detail = reading
    try:
        from source_health import report_source_health
        # The id is written as a LITERAL and not as WEEKLY_LIVENESS_ROW on
        # purpose: tests/test_source_registry_parity.py sweeps this repo for
        # literal report_source_health("...") call sites and makes every id it
        # finds account for itself on the public health page. A variable here
        # would pass that test by being invisible to it, which is not passing.
        assert WEEKLY_LIVENESS_ROW == "digest_weekly"
        report_source_health("digest_weekly", status, count, detail)
    except Exception as exc:  # noqa: BLE001
        print(f"(weekly liveness health post skipped: {exc})")


def _record_monthly_liveness(outcome: dict) -> None:
    """Stamp the monthly tier's own row. Same rules as the weekly one."""
    reading = _slot_liveness_reading("monthly", outcome)
    if reading is None:
        return
    status, count, detail = reading
    try:
        from source_health import report_source_health
        # Literal id, for the registry-parity sweep (see the weekly twin).
        assert MONTHLY_LIVENESS_ROW == "digest_monthly"
        report_source_health("digest_monthly", status, count, detail)
    except Exception as exc:  # noqa: BLE001
        print(f"(monthly liveness health post skipped: {exc})")


def _slot_liveness_reading(freq: str, outcome: dict):
    """(status, count, detail) for one non-daily tier's own row, or None.

    None means "stamp nothing", and it is returned for a preview, a nominated
    test send, and a pass that never happened (no route, no subscriber table).
    A preview and a test send are excluded for the same reason they are
    excluded from the mailer's row: neither is an edition anybody received,
    and a row they refreshed would let a manual run hide a schedule that had
    stopped. `_run_tier` already leaves `detail` empty for both, so the test is
    simply "did this pass produce a ledger entry". Recording `ok` for a pass
    that never happened would claim an edition that was never attempted.
    """
    if outcome.get("preview") or outcome.get("test"):
        print(f"digest: the {freq} liveness row was NOT stamped - a preview or "
              "a nominated test send is not an edition that went out.")
        return None
    not_sent = outcome.get("not_sent") or ""
    detail = outcome.get("detail") or ""
    if not (not_sent or detail):
        return None
    healthy = not not_sent and outcome.get("code") == 0
    return ("ok" if healthy else "degraded",
            int(outcome.get("sent") or 0),
            (not_sent or detail)[:240])


def health_reading(credential, transport, details, failed_rows, not_sent=()):
    """(status, detail) for the mailer's own health row. Never a silent pass.

    THE DEFECT THIS ANSWERS, 2026-08-19. The armed Brevo credential was being
    rejected with 535 and the mailer's health row read `ok, 0 entries` every
    day, because the row described the SEND and there was nothing to send: the
    list had nobody due, so `0 sent of 0 eligible` was true, complete and
    green. It is a real reading of a run that never touched the relay, and it
    is exactly as green as a run that sent to everybody. Two runs did touch the
    relay and both were manual test sends, which stay out of this ledger on
    purpose, so the one signal that existed was a red dispatch nobody watches.

    So the row now carries the credential state as well as the send counts, and
    the two facts are kept apart. `0 sent of 0 eligible` says nothing about
    whether this job COULD send, and it must never again read as if it did.

    THE SAME LESSON A THIRD TIME, 2026-08-19. A tier the host could not be
    asked about is a digest that did not go out, and until now it left no row
    at all - so the last green row stood, aged, and said a send had happened.
    A skip is named FIRST in the detail, ahead of the counts, because it is the
    thing a reader of the health page needs to see; and it is `degraded`, the
    same not-a-pass-not-a-fault reading an unestablished credential gets.
    `credential=` stays the prefix so ops_status can still parse the state.
    """
    prefix = f"credential={credential.state.upper()}"
    body = "; ".join(details) if details else "no tier recorded a pass"
    if not_sent:
        body = "; ".join(list(not_sent) + [body])

    if credential.state == REJECTED:
        return "degraded", f"{prefix} - {credential.detail}. {body}"
    if not_sent:
        # NOT a pass: an edition this tier's readers never received. NOT a
        # fault either: the host was mid-deploy, nothing is broken here, and
        # the next run repeats the period.
        return "degraded", f"{prefix}; {body}"
    if failed_rows:
        return "degraded", f"{prefix}; {body}"
    if credential.state == UNKNOWN and transport.sends:
        # NOT a pass. The relay could not be asked, so nothing is established,
        # and a green row here would be the same lie in a quieter voice. It is
        # equally not a fault: the run exits 0 and tomorrow settles it.
        return "degraded", f"{prefix} - {credential.detail}. {body}"
    if credential.state == ABSENT:
        # Dormant by design. Green, and the detail says why it is green so the
        # health page never reads it as a sender that is working.
        return "ok", f"{prefix} (dormant, nothing armed); {body}"
    return "ok", f"{prefix}; {body}"


PREVIEW_ADDRESS = "preview@example.invalid"


def _preview_payload(payload: dict, transport):
    """Render the LIVE sections once when the list has nobody due.

    WHY THIS EXISTS. The RUNBOOK tells the owner to read the rendered email
    before arming the sender, and until now that instruction could not be
    followed: with no confirmed subscriber due, the site composes every
    section from the live endpoints and then the job renders nothing, because
    a message is built per recipient. So the one run that exists to be read
    printed a count and no email.

    IT CANNOT SEND. Two independent reasons: it only substitutes when the
    transport does not put anything on the wire, and the address is on
    `.invalid`, a reserved suffix that resolves nowhere. Nothing about the
    sections is faked. The only invented values are the address and the
    unsubscribe token, both of which are presentation for a reader of the log.

    Returns None when this is not a preview run, and the caller keeps the real
    payload untouched.
    """
    if os.environ.get("DIGEST_PREVIEW", "").strip().lower() not in {"1", "true", "yes"}:
        return None
    if transport.sends:
        print("::warning::DIGEST_PREVIEW is set but this transport SENDS, so "
              "the preview was skipped entirely. A preview recipient must "
              "never reach a provider.")
        return None
    if payload.get("recipients"):
        return None
    # The site's OWN order, not alphabetical. Sorting put "From the blog"
    # above both trackers and made an article title the inbox snippet.
    sections = list((payload.get("sections") or {}).keys())
    if not sections:
        print("DIGEST_PREVIEW: the site composed no section, so there is "
              "nothing to preview. That is the live state, not a failure.")
        return None
    print(f"DIGEST_PREVIEW: nobody is due, so the live sections are rendered "
          f"once against a placeholder recipient at {PREVIEW_ADDRESS}. "
          f"Nothing is sent and no send is recorded.")
    preview = dict(payload)
    preview["send_id"] = 0
    preview["recipients"] = [{
        "id": 0,
        "email": PREVIEW_ADDRESS,
        "unsub_url": f"{_site()}/wp-admin/admin-post.php"
                     f"?action=alt_digest_unsub&t=preview",
        "lists": sections,
    }]
    return preview


# A token that belongs to nobody, and cannot be made to belong to anybody.
# The unsubscribe handler looks this up in the subscriber table, finds no row,
# and answers a POST with a bare 200 (includes/subscribe.php,
# alt_digest_unsubscribe). So the RFC 8058 header a test message carries is
# structurally real - one https URL, One-Click POST, our own host - and acts on
# nobody. A test send MUST NOT mint a real token: a token minted for a
# non-subscriber is a live unsubscribe link for somebody else's row the moment
# the minting logic is ever wrong.
TEST_UNSUB_TOKEN = "test-send-belongs-to-no-subscriber"
TEST_UNSUB_PATH = "ai-layoff-tracker/unsubscribe"


def _test_lists(env, sections):
    """Which composed sections the one test message carries.

    Named order is ignored: the SITE's order is kept, because that order is
    what decides the subject and the inbox snippet, and a test that reordered
    them would be showing a layout no subscriber receives.
    """
    raw = (env.get("DIGEST_TEST_LISTS") or "").strip()
    if not raw:
        return list(sections)
    wanted = {p.strip().lower() for p in raw.replace(",", " ").split() if p.strip()}
    return [name for name in sections if name.lower() in wanted]


def _test_payload(payload: dict, freq: str, env=None):
    """Send the LIVE digest to one nominated address and nowhere else.

    WHY THIS EXISTS. "Show me the email" had no answer that put an email in an
    inbox. The dry run prints to a run log, the preview needs nobody to be due
    AND a transport that does not send, and a real send is governed - correctly
    - by the per tier guard, so the day the digest has already gone out is
    exactly the day a demonstration is impossible. Three requests to see it
    went unanswered for that reason.

    WHAT IT DOES NOT TOUCH, and each of these is deliberate:

      the per tier guard. Untouched, unread and unweakened. A test run stamps
      no `last_sent_daily` and no `last_sent_weekly`, because it never calls
      /digest-complete: send_id is forced to 0 and that is the sole condition
      the completion call is made under. Nobody is hidden from tomorrow's run.

      the subscriber table. The one address is the one handed in by the
      operator. No row is read for it, and none is written.

      the unsubscribe path. The link is a token that matches no row, so the
      one-click POST answers 200 and unsubscribes nobody. The header shape is
      the real one, so what the operator sees is what a subscriber gets.

    IT REFUSES rather than competes. If real recipients ARE due for this tier,
    a test run would replace them in this pass. It stops instead and says so:
    a demonstration must never be the reason a subscriber missed a digest.

    Returns (payload, halt_code). `halt_code` is None to carry on, or an exit
    code to stop this tier with.
    """
    env = os.environ if env is None else env
    address = (env.get("DIGEST_TEST_TO") or "").strip()
    if not address:
        return None, None
    if "@" not in address or address.count("@") != 1:
        print(f"::error::DIGEST_TEST_TO is not an address; nothing sent")
        return None, 1

    due = payload.get("recipients") or []
    if due:
        print(f"::error::DIGEST_TEST_TO is set and {len(due)} real recipient(s) "
              f"are due for the {freq} tier right now. A test send would take "
              f"this pass and they would wait for the next one, so nothing was "
              f"sent at all. Run the test when the tier has already gone out, "
              f"which is when the per period guard leaves nobody due.")
        return None, 1

    sections = list((payload.get("sections") or {}).keys())
    if not sections:
        print(f"DIGEST_TEST_TO: the site composed no section for the {freq} "
              f"window, so there is nothing true to send. That is the live "
              f"state, not a failure.")
        return None, 0

    lists = _test_lists(env, sections)
    if not lists:
        print(f"::error::DIGEST_TEST_LISTS names no section the site composed "
              f"for this window. Composed: {', '.join(sections)}. Nothing sent.")
        return None, 1

    print(f"DIGEST_TEST_TO: sending the LIVE {freq} payload to ONE nominated "
          f"address, carrying {', '.join(lists)}. No subscriber row is read or "
          f"written, no last-sent column is stamped, no send row is closed, "
          f"and the unsubscribe link is a token that belongs to nobody.")
    test = dict(payload)
    # The single condition under which /digest-complete is called. Zero here is
    # what makes a test send unable to claim a period.
    test["send_id"] = 0
    test["recipients"] = [{
        "id": 0,
        "email": address,
        "unsub_url": f"{_site()}/{TEST_UNSUB_PATH}/{TEST_UNSUB_TOKEN}/",
        "lists": lists,
    }]
    return test, None


def _quality_gate(payload: dict, from_addr: str, reply_to: str):
    """Render one message per distinct list mix and judge it BEFORE any send.

    Returns None when clean, else the gate report. Runs for dry runs and test
    sends too, so a render is judged wherever it is made. The link check is
    opt in (DIGEST_GATE_LINKS=1) because it touches the network.
    """
    sample, seen = [], set()
    for recipient in payload.get("recipients") or []:
        key = tuple(sorted(recipient.get("lists") or []))
        if key in seen:
            continue
        message = build_message(payload, recipient, from_addr, reply_to)
        if message is not None:
            seen.add(key)
            sample.append(message)
    if not sample:
        return None
    report = digest_gate.run_gate(sample, check_network=_flag("DIGEST_GATE_LINKS"))
    sizes = ", ".join(f"{b // 1024}KB" for b in report["checked"]["html_bytes"])
    print(f"digest gate: {report['checked']['messages']} message(s) [{sizes}], "
          f"{report['checked']['links']} link(s) checked, "
          f"{len(report['failures'])} failure(s), {len(report['warnings'])} warning(s)")
    DEAD_LINKS.update(report.get("dead_links") or [])
    for w in report["warnings"]:
        print(f"::warning::digest gate: {w}")
    for f in report["failures"]:
        print(f"::error::digest gate: {f}")
    if report["ok"]:
        return None
    print("digest gate: NOTHING SENT. Fix the render, then re-run.")
    return report


def _run_tier(freq: str, transport, from_addr: str, reply_to: str,
              limit: int | None) -> dict:
    """One tier's whole pass: ask, render, send, record what went out.

    A PASS IS INDEPENDENT OF THE OTHER ONE, and that is the design. The site
    keys the composer, the recipient query, the send row and the relay lease
    by frequency, so a Monday's two passes share nothing but the connection.
    Neither can consume the other's lease, and neither can mark the other's
    subscribers as already sent to: the per period guard is per tier as well
    (alt_digest_last_sent_column in includes/subscribe.php).

    Returns a small record for the caller to sum. `halt` means stop the run
    rather than try the next tier, because the fault is not about this tier.
    """
    result = {"code": 0, "sent": 0, "failed": 0, "eligible": 0, "detail": "",
              "preview": False, "test": False, "halt": False, "not_sent": ""}
    print(f"digest: freq={freq} transport={transport.describe()}")

    payload, kind, why = read_recipients(freq)
    if kind == NO_ROUTE:
        print("::warning::the site has no /digest-recipients route yet, so "
              "this build of the plugin is older than this job. Nothing "
              "sent and nothing claimed.")
        result["halt"] = True
        return result
    if kind == FAULT:
        # The site answered, and answered wrongly, on the one route this job
        # exists to read. That is a defect and it is loud.
        print(f"::error::could not read the recipient list: {why}")
        result["not_sent"] = f"{freq}: NOT SENT, {why}"
        result["code"] = 2
        result["halt"] = True
        return result
    if kind == TRANSIENT:
        # UNKNOWN, not FAIL. Nothing was claimed and nothing was stamped, so
        # the next run repeats this period cleanly - but it is NOT a pass
        # either: this tier's readers did not get today's edition, and the
        # health row below is what stops that being invisible. The other tier
        # is not attempted; the same host answers both.
        print(f"::warning::the {freq} digest was NOT sent: {why}. Nothing was "
              f"claimed or stamped, so the next run repeats this period. This "
              f"is UNKNOWN, not a failure and not a pass.")
        result["not_sent"] = f"{freq}: NOT SENT, {why}"
        result["code"] = 3
        result["halt"] = True
        return result

    if not payload.get("available"):
        reason = payload.get("reason") or "the site reported no subscriber table"
        print(f"nothing sent: {reason}. This is not a zero subscriber count.")
        result["halt"] = True
        return result

    # A nominated test address takes precedence over the preview: it is the
    # explicit instruction, and the preview only ever substitutes when nobody
    # asked for anything else.
    test, halt = _test_payload(payload, freq)
    if halt is not None:
        result["halt"] = True
        result["code"] = halt
        return result
    if test is not None:
        payload = test
        result["test"] = True
    else:
        preview = _preview_payload(payload, transport)
        result["preview"] = preview is not None
        if preview is not None:
            payload = preview

    send_id = int(payload.get("send_id") or 0)
    eligible = len(payload.get("recipients") or [])
    result["eligible"] = eligible
    composed = sorted((payload.get("sections") or {}).keys())
    # WHAT WAS COMPOSED AND WHAT IS ACTUALLY GOING OUT, because they are not
    # the same thing and the log used to print only the first.
    #
    # THE DEFECT. A test send with DIGEST_TEST_LISTS=talent logged "sections
    # composed: articles, layoff, talent" and delivered talent alone, which is
    # correct behaviour and an unreadable log: the line reports identically
    # whether the filter took effect or not, so it cannot be used to verify the
    # input that it is the only evidence for. Somebody read it as proof the
    # flag was ignored and filed a bug against working code.
    #
    # `included` is the union of what the recipients in this payload will
    # actually receive, taken from the same `lists` field build_message reads,
    # so it cannot drift from the message.
    included = sorted({name for r in (payload.get("recipients") or [])
                       for name in (r.get("lists") or [])
                       if name in (payload.get("sections") or {})})
    print(f"digest: send_id={send_id} period {payload.get('from')} to "
          f"{payload.get('to')}, {eligible} eligible, sections composed: "
          f"{', '.join(composed) if composed else 'NONE'}; "
          f"sections included in what goes out: "
          f"{', '.join(included) if included else 'NONE'}")
    if not composed:
        print("no section could be composed from the live endpoints, so there "
              "is nothing true to say. Sending nothing rather than an empty "
              "digest or an invented figure.")

    gate = _quality_gate(payload, from_addr, reply_to)
    if gate is not None:
        result["code"] = 2
        result["halt"] = True
        result["not_sent"] = f"{freq}: NOT SENT, quality gate failed"
        return result

    sent_ids, failures = send_all(payload, transport, from_addr, reply_to, limit)
    result["sent"] = len(sent_ids)
    result["failed"] = len(failures)

    verb = "would send" if not transport.sends else "sent"
    print(f"digest: {freq}: {verb} {len(sent_ids)} of {eligible} eligible, "
          f"{len(failures)} failed")

    # Only a run that really put messages on the wire closes the send row and
    # stamps the tier's last-sent column. A dry run that claimed a send would
    # make tomorrow's real run skip everyone it printed.
    if transport.sends and send_id > 0:
        try:
            _call("digest-complete", payload={
                "send_id": send_id, "freq": freq, "eligible": eligible,
                "sent_ids": sent_ids, "failed": len(failures),
                "transport": transport.name,
            })
        except Exception as exc:  # noqa: BLE001
            print(f"::warning::could not record the send ({exc}); the messages "
                  f"went out but the log row still reads 0. The per period "
                  f"guard is what stops a second copy, so investigate before "
                  f"the next run.")

    # THE PUBLIC ARCHIVE COPY (asktherecruiter.com/email-archive). Only a real
    # send to the list: never a dry run, a preview or a single test address.
    # digest_archive strips everything that belongs to a reader, writes only
    # where DIGEST_ARCHIVE_DIR points (set by digest-send.yml), and never
    # raises, so it cannot cost the send that already happened.
    if (transport.sends and sent_ids and not result["preview"]
            and not result["test"]):
        import digest_archive
        digest_archive.archive_sent_edition(payload, freq)
        # And the site's own archive page, /ai-layoff-tracker/digest/<date>/,
        # through the keyed API (browser-ish UA via _call). Never raises.
        digest_archive.post_public_record(payload, freq)

    # A preview stays out of the ledger. Its one placeholder recipient is not
    # a delivery, and a health row that counted it would read as a send.
    if result["preview"]:
        print("DIGEST_PREVIEW: nothing recorded, because a placeholder is not "
              "a recipient.")
    elif result["test"]:
        # A test send stays out of the ledger for the same reason a preview
        # does. One nominated address is not the list, and a health row
        # counting it would read as a digest that went out.
        print("DIGEST_TEST_TO: nothing recorded in the mailer's health row, "
              "and no last-sent column stamped. The scheduled run is "
              "unaffected.")
    else:
        result["detail"] = (f"{freq}: {len(sent_ids)} sent of {eligible} "
                            f"eligible via {transport.describe()}, "
                            f"{len(failures)} failed")

    # A failed delivery is not a red run on its own: one refused address among
    # hundreds is normal mail, and reddening for it is how a real outage stops
    # being noticed. Everything failing is a different fact.
    if failures and not sent_ids and eligible:
        print("::error::every delivery failed; the transport or its credential "
              "is wrong. Nothing reached a reader.")
        result["code"] = 2
    return result


# A FAULT OUTRANKS A "COULD NOT TELL", so `max()` is the wrong operator: 3 is
# the weakest of these codes and the largest integer. Same ordering the live
# checks use - FAIL beats UNKNOWN beats PASS - written once here because two
# tiers can disagree and the run needs one exit code.
_CODE_RANK = {0: 0, 3: 1, 1: 2, 2: 3}


def _worst(codes) -> int:
    """The run's exit code: a genuine fault first, then unknown, then clean."""
    return max(codes, key=lambda c: _CODE_RANK.get(c, 3)) if codes else 0


def main() -> int:
    # THE DAYLIGHT-SAVING GUARD RUNS BEFORE EVERYTHING, AND THAT ORDERING IS
    # THE FEATURE. Both candidate UTC ticks for each slot are scheduled and one
    # of them is a no-op, so the no-op has to be genuinely free: it returns
    # before the credential is proved, before a recipient is read, before a
    # message is built and above all before anything is stamped. A skipped tick
    # that wrote the mailer's health row would refresh `checked_at` every day
    # and hide a sender that had stopped - the one failure this whole file is
    # built to make visible.
    #
    # A SKIPPED TICK EXITS 0. It is not a failure; it is the schedule working.
    freqs, skip = slot_decision()
    if skip:
        print(f"digest: {skip}")
        return 0

    if not (_site() and _key()):
        print("WP_SITE_URL and WP_API_KEY are required; nothing attempted")
        return 1

    transport, notice = resolve_transport()
    from_addr, reply_to = sender_identity()
    print(f"digest: tiers={', '.join(freqs)}")
    print(f"digest: {notice}")

    # PROVE THE CREDENTIAL BEFORE READING THE LIST, and prove it whether or not
    # anybody is due. This is one connection, one LOGIN and a QUIT: no message
    # is built, no recipient is read and nothing is stamped. It exists because
    # for three days the only code that ever touched the relay was code that
    # had a message in its hand, so a rejected password and an empty list were
    # the same green run.
    credential = transport.verify()
    print(f"digest: credential {credential.line()}")

    if _flag("DIGEST_VERIFY_ONLY"):
        # Deliberately stamps nothing. This is the "did my rotation work?"
        # button, and a manual run that wrote the mailer's health row would let
        # a human hide a scheduled job that had stopped.
        print("DIGEST_VERIFY_ONLY: the credential was checked and nothing else "
              "was done. No recipient was read, no message was built, no "
              "health row was written.")
        return 2 if credential.is_fault else 0

    if credential.is_fault:
        # A refusal is settled: every message this run would build is a message
        # the relay is going to bounce, so the list is not read and no send row
        # is opened for a send that cannot happen. This IS recorded even on a
        # manual run - the guard that keeps test sends out of the ledger is
        # about deliveries, and a rejected credential is a fact about the
        # mailer no matter who pressed the button.
        print("::error::the relay REFUSED our credential, so nothing was "
              "attempted. This is a fault a human has to clear by rotating the "
              "secret: see RUNBOOK 'the digest cannot authenticate'.")
        status, detail = health_reading(credential, transport, [], 0)
        _record_health(status, 0, detail)
        return 2

    if len(freqs) > 1:
        print(f"digest: {len(freqs)} tiers go out from this one run "
              f"({', '.join(freqs)}), as separate passes. One job, one send "
              f"per tier.")

    raw = os.environ.get("DIGEST_LIMIT", "").strip()
    remaining = int(raw) if raw.isdigit() else None

    codes, details, not_sent = [], [], []
    sent_rows = 0
    failed_rows = 0
    for freq in freqs:
        if remaining == 0:
            # The run's whole allowance is spent. Asking the site for this
            # tier's list would open a send row nothing could ever fill.
            print(f"DIGEST_LIMIT is spent, so the {freq} tier was not asked "
                  f"for. Re-run without a limit to send it.")
            break
        outcome = _run_tier(freq, transport, from_addr, reply_to, remaining)
        if freq == "weekly":
            _record_weekly_liveness(outcome)
        elif freq == "monthly":
            _record_monthly_liveness(outcome)
        codes.append(outcome["code"])
        sent_rows += outcome["sent"]
        failed_rows += outcome["failed"]
        if outcome["detail"]:
            details.append(outcome["detail"])
        if outcome["not_sent"]:
            not_sent.append(outcome["not_sent"])
        if remaining is not None:
            # ONE ceiling for the whole run, not one per tier. DIGEST_LIMIT
            # exists for a first live send, and a Monday that quietly doubled
            # it would defeat the only brake that send has.
            remaining = max(0, remaining - outcome["sent"])
        if outcome["halt"]:
            break

    # A DELIVERY IS A STRONGER PROOF THAN A LOGIN. If the relay was unreachable
    # at check time but then carried real messages, the question the check could
    # not settle has been settled by the run itself, and the row should say so.
    if sent_rows and not credential.is_pass:
        credential = CredentialCheck(
            OK, transport.name,
            f"proved by delivery: {sent_rows} message(s) were accepted by the "
            f"relay during this run")

    # ONE health row for the run, naming every tier it covers. Two rows would
    # overwrite each other and the survivor would describe half the job. It is
    # written whenever a tier completed a pass, and it now carries the
    # credential state as well as the counts, so `0 sent of 0 eligible` can no
    # longer be the whole story.
    #
    # A SKIPPED TIER WRITES IT TOO, and that is the second half of the 503 fix.
    # A run that could not read the list recorded nothing at all, so the last
    # green row stood and aged: the one visible consequence of a missed send
    # was a red run, which was itself the thing being removed.
    if details or not_sent:
        status, detail = health_reading(credential, transport, details,
                                        failed_rows, not_sent)
        _record_health(status, sent_rows, detail)
    return _worst(codes)


if __name__ == "__main__":
    sys.exit(main())
