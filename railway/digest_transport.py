"""One seam between the digest and whoever carries it.

WHY A SEAM RATHER THAN A VENDOR.

At this list size every provider's free tier covers the sending for months, so
picking one now is a decision made without the data that would settle it. What
would actually cost money later is welding the digest to one vendor's SDK and
paying to unpick it. So the digest builds a `Message` and hands it to a
`Transport`, and which transport runs is one environment variable.

  DIGEST_TRANSPORT=dryrun   render to stdout, send nothing. THE DEFAULT.
  DIGEST_TRANSPORT=resend   Resend's HTTP API. Needs RESEND_API_KEY.
  DIGEST_TRANSPORT=smtp     any SMTP relay: Brevo, SES-SMTP, Postmark, Mailgun.
                            Needs DIGEST_SMTP_HOST + DIGEST_SMTP_USER +
                            DIGEST_SMTP_PASSWORD.

SES's own HTTP API is deliberately NOT built. SES-SMTP reaches the same service
through the smtp path with no new code, and a speculative second AWS client is
code nobody has run. Add it when a measured bill says it is worth an AWS
signing implementation, not before.

WHAT THE MESSAGE CARRIES, AND WHAT THE RELAY ADDS.

The message that leaves here embeds no image, no pixel, no url() and no remote
fetch of any kind. That is enforced on the MESSAGE, in
`assert_message_is_clean`, called by the base class immediately before any
transport does its work. A new provider cannot opt out of it: `Transport.send`
is not the method a provider overrides. Do not weaken that check.

WHAT CHANGED ON 2026-08-16. The owner turned open and click tracking ON in
Brevo. Brevo injects its pixel and rewrites the links at the relay, after we
have handed the message over, so a reader IS measured even though our template
measures nobody. The footer used to promise the opposite, in the very email
that was being tracked, so the footer now says plainly what happens
(`digest_layout.TRACKING_SENTENCES`).

The distinction between our message and the relay's rewrite is worth keeping
rather than collapsing. Because the tracking is entirely the provider's,
changing provider removes it. If we baked a pixel into our own templates we
would have to unpick every one of them instead.

Nothing in this repo can read that dashboard setting, so nothing here claims a
verdict about it: `tracking_note()` states what is believed to be on and names
the copy that has to change if it is ever turned off.

CAN IT STILL AUTHENTICATE? A SEPARATE QUESTION FROM WHETHER IT SENT.

Every transport also answers `verify()`: connect, authenticate, hang up, with
no message built and no recipient read. It exists because until 2026-08-19 the
credential was only ever exercised by a real delivery, so a run with an empty
list could not tell a working relay from one refusing us, and for three days it
did not. `resolve_transport` still cannot arm anything by accident, and a
MISSING credential is still not a fault - see the four states below.
"""
from __future__ import annotations

import json
import os
import re
import smtplib
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

RESEND_ENDPOINT = "https://api.resend.com/emails"
# A read-only route, used ONLY to ask whether the key is accepted. It is a
# GET and it is not the send endpoint, so a credential check cannot become a
# send by a typo in one string.
RESEND_VERIFY_ENDPOINT = "https://api.resend.com/domains"
UA = "AiLayoffTracker/1.0 (+https://asktherecruiter.com)"


class DigestPolicyError(RuntimeError):
    """The message breaks a promise we published. Never sent, never retried."""


class TransportError(RuntimeError):
    """The provider refused or could not be reached. One recipient's problem."""


@dataclass
class Message:
    """One digest, addressed to one person.

    `to` is the only field holding personal data. It is never printed by
    anything in this package: `redacted()` is what goes in a log line.
    """

    to: str
    subject: str
    html: str
    text: str
    from_addr: str
    reply_to: str = ""
    headers: dict = field(default_factory=dict)
    # Inline chart PNGs (owner decision 2026-10-15): dicts with cid, filename,
    # png (bytes) and alt. Carried INSIDE the message as Content-ID parts, so
    # opening it fetches nothing. assert_message_is_clean admits an <img> only
    # when its src is cid: and names one of these.
    images: tuple = ()

    def redacted(self) -> str:
        """A stable, non-reversing label for logs. Never the address."""
        local, _, domain = self.to.partition("@")
        keep = local[:1] if local else "?"
        return f"{keep}***@{domain or '?'}"


# ---------------------------------------------------------------------------
# Proving the credential without sending anything
# ---------------------------------------------------------------------------

# THE FOUR STATES, AND WHY THERE ARE FOUR RATHER THAN TWO.
#
# On 2026-08-19 the armed SMTP credential was being rejected by the relay with
# 535 5.7.8 and every scheduled run was green, because every scheduled run had
# nobody due: the credential path is only walked when there is a message to
# carry, so a broken password and a quiet list are the same run. The only two
# runs that touched the relay were manual test sends, which are deliberately
# kept out of the health ledger, so they reddened a dispatch nobody was
# watching and recorded nothing.
#
# A LOGIN with no message after it settles that question and costs one short
# connection. What it must NOT do is collapse the answers together:
#
#   OK        the relay accepted the credential. The only pass.
#   REJECTED  the relay refused it. A FAULT: it fails identically tomorrow and
#             a human has to rotate a secret. This is the state that has to be
#             loud, because it is the one that was silent.
#   ABSENT    nothing is armed. A state, never a fault - the whole sender is
#             dormant by construction and a red run for an unset secret is how
#             a red run stops meaning anything.
#   UNKNOWN   the question could not be settled: the relay was unreachable,
#             there is no user to LOGIN as, or the transport has no check. NOT
#             a pass. Absence of a signal never resolves to one here.
ABSENT = "absent"
OK = "ok"
REJECTED = "rejected"
UNKNOWN = "unknown"

# The SMTP replies that mean "your credential is wrong", as opposed to "come
# back later". 535 is what Brevo answered. 530 is a relay demanding AUTH we did
# not offer, and 534/538 are mechanism refusals - all of them settled facts
# about the credential rather than weather, so all of them are a fault. A 4xx
# is explicitly NOT here: a temporary auth failure is UNKNOWN.
_AUTH_REJECT_CODES = frozenset({530, 534, 535, 538})


@dataclass
class CredentialCheck:
    """What one attempt to authenticate established. Never a message sent."""

    state: str
    transport: str
    detail: str

    @property
    def is_fault(self) -> bool:
        """Only a refusal is a fault. Absent and unknown are not."""
        return self.state == REJECTED

    @property
    def is_pass(self) -> bool:
        return self.state == OK

    def line(self) -> str:
        return f"{self.state.upper()}: {self.detail}"


# ---------------------------------------------------------------------------
# The policy
# ---------------------------------------------------------------------------

# Tags that make a mail client fetch something from a server, which is how open
# tracking works whatever it is called. A digest is text and links, so the whole
# family is refused rather than the one tag people remember.
_REMOTE_TAGS = ("picture", "source", "video", "audio", "iframe",
                "object", "embed", "svg", "link", "script")
_IMG_TAG_RE = re.compile(r"<\s*img\b([^>]*)>", re.I)
_IMG_SRC_RE = re.compile(r'\bsrc\s*=\s*"([^"]*)"', re.I)
_IMG_ALT_RE = re.compile(r'\balt\s*=\s*"([^"]+)"', re.I)
_OWN_IMG_RE = re.compile(r"https://(www\.)?asktherecruiter\.com/[^\s\"'<>]*$", re.I)
_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
# The ONE style block a message may carry: email_theme's dark-mode overrides.
# Anything else in a <style> (an @import, a url(), a light-mode rule a forward
# would delete) is refused.
_DARK_ONLY_RE = re.compile(
    r":root\{color-scheme:light dark;supported-color-schemes:light dark;\}"
    r"@media \(prefers-color-scheme: dark\)\{[^@{}]*(?:\{[^{}@]*\}[^@{}]*)*\}"
    r"(?:\.et-card img\.goomoji\{[^{}@]*\})?")
_TAG_RE = re.compile(r"<\s*(/?)([a-zA-Z][a-zA-Z0-9]*)")
_ATTR_RE = re.compile(r"\b(src|srcset|background|poster|data-src)\s*=", re.I)
_CSS_URL_RE = re.compile(r"url\s*\(", re.I)
_HREF_RE = re.compile(r'href\s*=\s*["\']([^"\']*)["\']', re.I)


def assert_message_is_clean(message: Message) -> None:
    """Refuse to send anything that breaks the published privacy note.

    Raises DigestPolicyError. This is not a warning: a message that would carry
    a pixel is not sent in a degraded form, it is not sent.
    """
    if not isinstance(message, Message):
        raise DigestPolicyError("not a Message")
    if "@" not in (message.to or ""):
        raise DigestPolicyError("no recipient address")
    if not (message.subject or "").strip():
        raise DigestPolicyError("no subject")
    html = message.html or ""
    lowered = html.lower()

    # 1. Nothing that fetches from a server when the message is opened.
    #
    #    Since 2026-10-15 (owner decision) a chart may be an <img>, but ONLY an
    #    inline one: src="cid:<id>" naming a PNG part this message carries,
    #    with alt text. Any other src (http, data:, //, a pixel) is refused
    #    exactly as before, and every other remote tag still is too.
    cids = {}
    for image in (message.images or ()):
        if not isinstance(image, dict) or not image.get("cid") \
                or not isinstance(image.get("png"), (bytes, bytearray)) \
                or not bytes(image["png"]).startswith(b"\x89PNG") \
                or not str(image.get("alt") or "").strip():
            raise DigestPolicyError("an inline image part is not a labelled PNG")
        cids[str(image["cid"])] = image
    for found in _IMG_TAG_RE.finditer(html):
        attrs = found.group(1)
        src = _IMG_SRC_RE.search(attrs)
        # OUR OWN IMAGES (owner, 2026-11-19, todo#2763): the logo and article
        # covers, https on our own host, each with alt text. The provider's
        # open pixel is already disclosed in the footer; a foreign host is not.
        if src and _OWN_IMG_RE.match(src.group(1)):
            if not _IMG_ALT_RE.search(attrs):
                raise DigestPolicyError("an image from our site has no alt text")
            continue
        if not src or not src.group(1).startswith("cid:") \
                or src.group(1)[4:] not in cids:
            raise DigestPolicyError(
                "the rendered digest contains an <img> that is not one of its "
                "own inline chart parts. The privacy note promises no remote "
                "images and no tracking pixels, and every remote image is an "
                "open tracker whatever it is called")
        if not _IMG_ALT_RE.search(attrs):
            raise DigestPolicyError("an inline chart has no alt text")
    styles = _STYLE_BLOCK_RE.findall(html)
    if len(styles) > 1 or (styles and not _DARK_ONLY_RE.fullmatch(styles[0].strip())):
        raise DigestPolicyError(
            "the rendered digest carries a <style> block other than the one "
            "dark-mode override, so part of its design would vanish on forward")
    scrubbed = _IMG_TAG_RE.sub("", _STYLE_BLOCK_RE.sub("", html))
    for _, tag in ((m.group(1), m.group(2).lower()) for m in _TAG_RE.finditer(scrubbed)):
        if tag in _REMOTE_TAGS or tag == "style":
            raise DigestPolicyError(
                f"the rendered digest contains a <{tag}> tag. The privacy note "
                f"promises no images and no tracking pixels, and every tag that "
                f"fetches from a server is an open tracker whatever it is called")
    if _ATTR_RE.search(scrubbed):
        raise DigestPolicyError(
            "the rendered digest carries a src or background attribute, which "
            "makes the reader's mail client fetch a remote file")
    if _CSS_URL_RE.search(html):
        raise DigestPolicyError(
            "the rendered digest carries a CSS url() value, which is a remote "
            "fetch wearing a stylesheet")

    # 2. A plain text part, and a real one. A single space would satisfy a
    #    truthiness check and satisfy no reader.
    text = (message.text or "").strip()
    if len(text) < 20:
        raise DigestPolicyError("the message has no usable plain text part")
    if "<" in text and ">" in text:
        raise DigestPolicyError("the plain text part contains markup")

    # 3. RFC 8058 one-click unsubscribe, in the headers AND reachable in both
    #    bodies. A header alone leaves a reader without a client that honours it
    #    with no way out.
    lu = _header(message, "List-Unsubscribe")
    lup = _header(message, "List-Unsubscribe-Post")
    if not lu:
        raise DigestPolicyError("List-Unsubscribe header is missing")
    if not re.fullmatch(r"\s*<https://[^>]+>\s*", lu):
        raise DigestPolicyError(
            f"List-Unsubscribe must be one https URL in angle brackets, got {lu!r}")
    if (lup or "").strip() != "List-Unsubscribe=One-Click":
        raise DigestPolicyError(
            "List-Unsubscribe-Post must be exactly List-Unsubscribe=One-Click "
            "(RFC 8058), or mailbox providers will not offer the one-click button")
    unsub_url = lu.strip()[1:-1]
    if unsub_url not in html:
        raise DigestPolicyError("the HTML part carries no unsubscribe link")
    if unsub_url not in text:
        raise DigestPolicyError("the plain text part carries no unsubscribe link")

    # 4. Every link is http(s). javascript: and data: in a mail body are only
    #    ever an attack, and a relative href in an email resolves to nothing.
    for href in _HREF_RE.findall(html):
        if not href.lower().startswith(("http://", "https://", "mailto:")):
            raise DigestPolicyError(f"link {href!r} is not an absolute http(s) URL")

    # 5. A From and, when set, a Reply-To that parse as addresses.
    if "@" not in parseaddr(message.from_addr or "")[1]:
        raise DigestPolicyError("From is not a usable address")
    if message.reply_to and "@" not in parseaddr(message.reply_to)[1]:
        raise DigestPolicyError("Reply-To is set but is not a usable address")

    # 6. And the address itself never travels in a link. The whole token design
    #    exists so it does not, and a composer bug is the way it would.
    if message.to.lower() in lowered or message.to.lower() in text.lower():
        raise DigestPolicyError(
            "the recipient's address appears in the message body, where it "
            "would end up in a URL or a forwarded copy")
    # Owner rule 2026-12-08: every email carries WHY it was sent and to WHOM.
    headers = {str(k).lower(): str(v).strip() for k, v in (message.headers or {}).items()}
    for tag in ("x-atr-purpose", "x-atr-audience"):
        if not headers.get(tag):
            raise DigestPolicyError(f"missing {tag} tag (purpose and audience are required)")


def _header(message: Message, name: str) -> str:
    for key, value in (message.headers or {}).items():
        if str(key).lower() == name.lower():
            return str(value)
    return ""


def tracking_note() -> str:
    """What the run log says about measurement. Believed, never verified.

    This used to read "tracking must be OFF", which was the policy until the
    owner turned it on. A stale requirement in a run log is worse than none:
    it reads like a passing check to the next person scanning the output.

    It reads the same constant the reader-facing copy does, so the run log and
    the footer cannot describe different states. Still a belief, still not a
    check, and it says so in both states.
    """
    from digest_layout import RELAY_TRACKING_ON

    if RELAY_TRACKING_ON:
        state = ("Relay tracking is ON, so the provider adds a pixel and "
                 "rewrites links after we hand the message over, and both are "
                 "tied to an address.")
    else:
        state = ("Relay tracking is OFF, so the provider adds no pixel and "
                 "rewrites no links. Click totals still come from our own "
                 "first-party counter, which no provider setting can reach.")
    return (state + " Our own message embeds neither, in both states. Nothing "
            "here can read that dashboard, so this is a stated belief and not "
            "a passing check. RUNBOOK 'Open and click tracking' holds the "
            "procedure and every string driven by it.")


# ---------------------------------------------------------------------------
# Transports
# ---------------------------------------------------------------------------

class Transport:
    """Base class. Providers implement `_deliver`, never `send`.

    That split is the whole point: the policy check lives in `send`, so a
    provider added in five years cannot skip it by forgetting to call it.
    """

    name = "base"
    sends = False          # does this transport put a message on the wire?

    def send(self, message: Message) -> str:
        assert_message_is_clean(message)
        return self._deliver(message)

    def _deliver(self, message: Message) -> str:
        raise NotImplementedError

    def verify(self) -> CredentialCheck:
        """Can this transport authenticate? Answered WITHOUT sending anything.

        The default is UNKNOWN rather than OK, so a provider added later that
        forgets to implement this reports "not established" instead of
        inheriting a pass it never earned.
        """
        return CredentialCheck(
            UNKNOWN, self.name,
            f"the {self.name} transport has no credential check, so whether it "
            f"can authenticate is not established by this run")

    def describe(self) -> str:
        return self.name


class DryRunTransport(Transport):
    """Renders the exact message to stdout and sends nothing.

    This is the DEFAULT, and it is also what an absent key falls back to, so
    the failure mode of a misconfiguration is a printed email rather than an
    unintended one.
    """

    name = "dryrun"
    sends = False

    def __init__(self, reason: str = "", stream=None):
        self.reason = reason
        self.stream = stream
        self.rendered: list[Message] = []

    def _deliver(self, message: Message) -> str:
        self.rendered.append(message)
        out = self.stream
        write = (out.write if out is not None
                 else (lambda s: print(s, end="")))
        lines = [
            "\n" + "=" * 68,
            f"\nDRY RUN, nothing sent. Recipient {message.redacted()}",
            f"\nFrom:    {message.from_addr}",
            f"\nReply-To: {message.reply_to or '(none)'}",
            f"\nSubject: {message.subject}",
        ]
        for key, value in (message.headers or {}).items():
            lines.append(f"\n{key}: {value}")
        lines.append("\n" + "-" * 68 + "\nPLAIN TEXT PART\n" + "-" * 68 + "\n")
        lines.append(message.text.rstrip() + "\n")
        lines.append("-" * 68 + "\nHTML PART\n" + "-" * 68 + "\n")
        lines.append(message.html.rstrip() + "\n")
        for image in (message.images or ()):
            lines.append(f"INLINE IMAGE cid:{image['cid']} "
                         f"{len(bytes(image['png']))} bytes, alt: {image['alt']}\n")
        lines.append("=" * 68 + "\n")
        write("".join(lines))
        return "dryrun"

    def verify(self) -> CredentialCheck:
        """ABSENT, always. There is no credential, and that is not a fault.

        This is the state the whole sender is designed to sit in until somebody
        arms it, so it must never be confused with a refusal. It is equally not
        a pass: nothing has been proved about any relay.
        """
        return CredentialCheck(
            ABSENT, self.name,
            f"nothing is armed ({self.reason or 'dry run'}), so there is no "
            f"credential to prove. Dormant, not broken, and not verified either")

    def describe(self) -> str:
        return f"dryrun ({self.reason})" if self.reason else "dryrun"


class ResendTransport(Transport):
    """Resend's HTTP API. One request per message, no SDK, no new dependency.

    Chosen as the first real provider because it is the least setup: an
    account, two DNS records, one key. Its free tier covers this list for
    months. It is not the cheapest at volume, which is why the seam exists.
    """

    name = "resend"
    sends = True

    def __init__(self, api_key: str, timeout: int = 25, opener=None):
        if not api_key:
            raise ValueError("ResendTransport needs an API key")
        self.api_key = api_key
        self.timeout = timeout
        self.opener = opener or urllib.request.urlopen

    def _deliver(self, message: Message) -> str:
        payload = {
            "from": message.from_addr,
            "to": [message.to],
            "subject": message.subject,
            "html": message.html,
            "text": message.text,
            "headers": dict(message.headers or {}),
        }
        if message.reply_to:
            payload["reply_to"] = message.reply_to
        if message.images:
            import base64
            payload["attachments"] = [
                {"filename": image.get("filename") or f"{image['cid']}.png",
                 "content": base64.b64encode(bytes(image["png"])).decode("ascii"),
                 "content_id": image["cid"], "content_type": "image/png"}
                for image in message.images]
        request = urllib.request.Request(
            RESEND_ENDPOINT,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": UA,
            },
            method="POST",
        )
        try:
            with self.opener(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", "replace")[:200]
            except Exception:  # noqa: BLE001
                pass
            # The address can appear in a provider error. It must not reach a
            # log, so the message id is what is quoted, never the body verbatim.
            raise TransportError(f"resend returned HTTP {exc.code}: "
                                 f"{_scrub(detail)}") from None
        except Exception as exc:  # noqa: BLE001
            raise TransportError(f"resend unreachable: {_scrub(str(exc))}") from None
        try:
            return str(json.loads(body).get("id") or "sent")
        except Exception:  # noqa: BLE001
            return "sent"

    def verify(self) -> CredentialCheck:
        """One authenticated GET. Lists domains, sends nothing, costs nothing.

        401 and 403 are the API saying the key itself is wrong, which is the
        same settled fact as an SMTP 535. Every other outcome - a 5xx, a
        timeout, an unparseable answer - leaves the question open and reports
        UNKNOWN rather than borrowing either verdict.
        """
        request = urllib.request.Request(
            RESEND_VERIFY_ENDPOINT,
            headers={"Authorization": f"Bearer {self.api_key}",
                     "User-Agent": UA},
            method="GET")
        try:
            with self.opener(request, timeout=self.timeout) as response:
                response.read(2048)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                return CredentialCheck(
                    REJECTED, self.name,
                    f"Resend refused RESEND_API_KEY with HTTP {exc.code}. The "
                    f"key is wrong or revoked and a human has to rotate it")
            return CredentialCheck(
                UNKNOWN, self.name,
                f"Resend answered HTTP {exc.code} to the key check, which says "
                f"nothing about the key. Not established")
        except Exception as exc:  # noqa: BLE001
            return CredentialCheck(
                UNKNOWN, self.name,
                f"could not reach Resend to check the key: {_scrub(str(exc))}. "
                f"Not established, and not a fault")
        return CredentialCheck(
            OK, self.name, "Resend accepted RESEND_API_KEY")


class SmtpTransport(Transport):
    """Any SMTP relay: Brevo, SES-SMTP, Postmark, Mailgun, a mailbox provider.

    One code path covers every provider that speaks SMTP, which is nearly all
    of them, so switching relay is a change of four environment variables and
    no code. The connection is opened per message rather than held: this sends
    to a list measured in hundreds, so a reused socket buys nothing worth the
    reconnection logic it costs.
    """

    name = "smtp"
    sends = True

    def __init__(self, host: str, port: int, user: str, password: str,
                 timeout: int = 30, factory=None):
        if not host:
            raise ValueError("SmtpTransport needs DIGEST_SMTP_HOST")
        self.host = host
        self.port = int(port or 587)
        self.user = user
        self.password = password
        self.timeout = timeout
        self.factory = factory

    def _build(self, message: Message) -> EmailMessage:
        mail = EmailMessage()
        mail["From"] = message.from_addr
        mail["To"] = message.to
        mail["Subject"] = message.subject
        if message.reply_to:
            mail["Reply-To"] = message.reply_to
        for key, value in (message.headers or {}).items():
            mail[key] = value
        # SES message tags (no-op for other relays): purpose and audience.
        hv = {str(k).lower(): str(v) for k, v in (message.headers or {}).items()}
        if "x-ses-message-tags" not in hv and hv.get("x-atr-purpose"):
            mail["X-SES-MESSAGE-TAGS"] = (
                f"purpose={_ses_tag(hv.get('x-atr-purpose'))}, "
                f"audience={_ses_tag(hv.get('x-atr-audience'))}")
        mail.set_content(message.text)
        mail.add_alternative(message.html, subtype="html")
        if message.images:
            html_part = mail.get_payload()[1]
            for image in message.images:
                html_part.add_related(bytes(image["png"]), maintype="image",
                                      subtype="png", cid=f"<{image['cid']}>",
                                      filename=image.get("filename") or
                                      f"{image['cid']}.png",
                                      disposition="inline")
        return mail

    def _deliver(self, message: Message) -> str:
        mail = self._build(message)
        try:
            with self._connect() as client:
                if self.user:
                    client.login(self.user, self.password)
                client.send_message(mail)
        except Exception as exc:  # noqa: BLE001
            raise TransportError(f"smtp {self.host}: {_scrub(str(exc))}") from None
        return "smtp"

    def _connect(self):
        """Open a connection the way `_deliver` opens one. One definition.

        A second way of dialling the relay would let the check pass on a path
        the send does not take, which is a check that proves the wrong thing.
        """
        if self.factory is not None:
            return self.factory(self.host, self.port, timeout=self.timeout)
        if self.port == 465:
            return smtplib.SMTP_SSL(self.host, self.port, timeout=self.timeout,
                                    context=ssl.create_default_context())
        client = smtplib.SMTP(self.host, self.port, timeout=self.timeout)
        client.starttls(context=ssl.create_default_context())
        return client

    def verify(self) -> CredentialCheck:
        """Connect, STARTTLS, LOGIN, QUIT. No message is built and none is sent.

        This is the whole point of the exercise: the relay's answer to LOGIN is
        the same answer it gives during a real send, so a run with nobody due
        can still tell a working credential from a rejected one. `with client`
        is the QUIT.

        WHAT COUNTS AS A REFUSAL is narrow on purpose. An auth reply in
        `_AUTH_REJECT_CODES` is settled and is a fault. A 4xx, a dropped
        connection, a DNS failure or a timeout is weather, and reports UNKNOWN
        so a bad ten seconds on the relay never rotates a good secret.
        """
        if not self.user:
            return CredentialCheck(
                UNKNOWN, self.name,
                f"DIGEST_SMTP_USER is not set, so this transport sends without "
                f"a LOGIN and there is no credential at {self.host} to prove")
        try:
            with self._connect() as client:
                client.login(self.user, self.password)
        except smtplib.SMTPResponseException as exc:
            # SMTPAuthenticationError is a subclass, so this one handler covers
            # both, and the CODE decides - not the class. A 4xx authentication
            # error is a relay asking us to come back, not a wrong password.
            code = 0
            try:
                code = int(exc.smtp_code)
            except Exception:  # noqa: BLE001
                pass
            raw = getattr(exc, "smtp_error", "") or ""
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "replace")
            text = _scrub(str(raw or exc))
            if code in _AUTH_REJECT_CODES:
                return CredentialCheck(
                    REJECTED, self.name,
                    f"the relay at {self.host} refused DIGEST_SMTP_USER / "
                    f"DIGEST_SMTP_PASSWORD with {code} {text}. Settled: it "
                    f"fails identically on the next run until the secret is "
                    f"rotated")
            return CredentialCheck(
                UNKNOWN, self.name,
                f"the relay at {self.host} answered {code} {text} to LOGIN, "
                f"which is not a settled verdict on the credential")
        except Exception as exc:  # noqa: BLE001
            return CredentialCheck(
                UNKNOWN, self.name,
                f"could not reach the relay at {self.host} to check the "
                f"credential: {_scrub(str(exc))}. Not established, not a fault")
        return CredentialCheck(
            OK, self.name,
            f"the relay at {self.host} accepted DIGEST_SMTP_USER / "
            f"DIGEST_SMTP_PASSWORD. No message was built and none was sent")


def _ses_tag(value) -> str:
    """SES tag values allow only letters, digits, _ - . and @."""
    return re.sub(r"[^A-Za-z0-9_.@-]", "_", str(value or ""))[:256]


def _scrub(text: str) -> str:
    """Take any address out of a provider's error before it reaches a log."""
    return re.sub(r"[\w.+-]+@[\w.-]+\.\w+", "[address]", str(text))


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------

def resolve_transport(env=None, stream=None):
    """Pick a transport from the environment. Returns (transport, notice).

    DORMANT BY CONSTRUCTION. The default is dryrun, and a named provider
    missing its credential falls BACK to dryrun with a notice naming the exact
    secret. There is no configuration that sends by accident, and no
    configuration that turns a missing key into a red run.
    """
    env = os.environ if env is None else env
    choice = (env.get("DIGEST_TRANSPORT") or "dryrun").strip().lower()

    if env.get("DIGEST_DRY_RUN", "").strip().lower() in {"1", "true", "yes"}:
        return DryRunTransport("DIGEST_DRY_RUN is set", stream), (
            "DRY RUN requested: the exact messages are printed and nothing is sent.")

    if choice in {"", "dryrun", "none", "off"}:
        return DryRunTransport("DIGEST_TRANSPORT is not set to a provider", stream), (
            "DORMANT: DIGEST_TRANSPORT is not set to a provider, so nothing "
            "sends. Set DIGEST_TRANSPORT=resend and add the RESEND_API_KEY "
            "repository secret to start sending.")

    if choice == "resend":
        key = env.get("RESEND_API_KEY", "").strip()
        if not key:
            return DryRunTransport("RESEND_API_KEY is not set", stream), (
                "DORMANT: DIGEST_TRANSPORT=resend but the RESEND_API_KEY secret "
                "is not present in this run, so nothing sends. Add RESEND_API_KEY "
                "as a repository secret once the Resend domain is verified.")
        return ResendTransport(key), f"sending through Resend. {tracking_note()}"

    if choice == "smtp":
        host = env.get("DIGEST_SMTP_HOST", "").strip()
        password = env.get("DIGEST_SMTP_PASSWORD", "").strip()
        if not (host and password):
            return DryRunTransport("DIGEST_SMTP_HOST or DIGEST_SMTP_PASSWORD is not set",
                                   stream), (
                "DORMANT: DIGEST_TRANSPORT=smtp but DIGEST_SMTP_HOST or "
                "DIGEST_SMTP_PASSWORD is not present in this run, so nothing sends.")
        return SmtpTransport(host, env.get("DIGEST_SMTP_PORT", 587),
                             env.get("DIGEST_SMTP_USER", ""), password), (
            f"sending through the SMTP relay at {host}. {tracking_note()}")

    # An unknown name is a typo, and a typo must not silently send through a
    # default provider. It sends nothing and says what it did not recognise.
    return DryRunTransport(f"DIGEST_TRANSPORT={choice!r} is not a known transport",
                           stream), (
        f"DORMANT: DIGEST_TRANSPORT={choice!r} is not one of dryrun, resend or "
        f"smtp, so nothing sends. Fix the value rather than adding a fallback.")


# The human-readable half of every From line this sender produces. One
# definition, because a brand that renders two ways across two emails reads as
# two senders. The provider supplies its own name on messages WordPress relays,
# so if this is ever changed the Brevo dashboard's sender name has to change
# with it - that half is not reachable from this repo.
SENDER_NAME = "Ask The Recruiter"


def sender_identity(env=None) -> tuple[str, str]:
    """From and Reply-To, on the verified domain.

    DIGEST_FROM overrides, but the default is a real mailbox on the domain the
    DNS records are added for. A From on any other domain fails DKIM alignment
    and lands in spam, which is why this is not a free-text field in practice.
    """
    env = os.environ if env is None else env
    from_addr = (env.get("DIGEST_FROM") or "").strip()
    if not from_addr:
        from_addr = formataddr((SENDER_NAME, "digest@asktherecruiter.com"))

    # A DISPLAY NAME IS ADDED IF THE SECRET DOES NOT CARRY ONE, AND THAT IS THE
    # POINT. DIGEST_FROM is pasted into a secrets field by a human, and a human
    # pastes an address. On 2026-08-17 it held a bare
    # `newsletter@asktherecruiter.com`, so the digest arrived from an address
    # while the confirmation email - relayed by a provider that supplies its own
    # sender name - arrived from "Ask The Recruiter". Two messages, one brand,
    # two identities, and the one that looked like a machine was the one asking
    # to be trusted with a subscription.
    #
    # The address is NEVER touched. It is the half that has to stay on the
    # domain the DKIM and SPF records were added for, and rewriting it would
    # break alignment and land the mail in spam. Only the human-readable half
    # is filled in, and only when it is missing: a secret that already carries
    # a name is passed through exactly as written, because someone who typed a
    # name meant it.
    name, addr = parseaddr(from_addr)
    if addr and not name:
        from_addr = formataddr((SENDER_NAME, addr))

    reply_to = (env.get("DIGEST_REPLY_TO") or "info@asktherecruiter.com").strip()
    return from_addr, reply_to
