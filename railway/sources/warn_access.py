"""Robots and response checks for the Georgia and Arizona WARN collectors."""

import email.utils
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests

try:
    from robots_gate import ALLOW, DISALLOW, PUBLISHER_UA, RobotsGate
except ModuleNotFoundError:
    from railway.robots_gate import ALLOW, DISALLOW, PUBLISHER_UA, RobotsGate


WARN_UA = f"{PUBLISHER_UA} Mozilla/5.0"

#: Gap between two requests to one host when its robots.txt declares no
#: Crawl-delay. Arizona answered HTTP 429 on every daily run (2026-12-24 to
#: 2026-12-27) with no declared delay, so nothing slowed the scraper down.
MIN_REQUEST_GAP_SECONDS = 1.0
#: A 429 or 503 that carries Retry-After is waited out, not treated as a block.
#: Without the header the wait starts at 5 s and doubles. The cap keeps one
#: state from holding the job past its per-state timeout.
MAX_RETRY_AFTER_SECONDS = 60.0
RETRY_ATTEMPTS = 3
DEFAULT_RETRY_SECONDS = 5.0


def retry_after_seconds(value, now=None):
    """Seconds named by a Retry-After header (delta or HTTP date), or None."""
    if not value:
        return None
    value = str(value).strip()
    if value.isdigit():
        return min(float(value), MAX_RETRY_AFTER_SECONDS)
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    seconds = when.timestamp() - (time.time() if now is None else now)
    return min(max(seconds, 0.0), MAX_RETRY_AFTER_SECONDS)


class _WarnRobotsParser(RobotFileParser):
    def _add_entry(self, entry):
        # Python 3.12 takes the first path match and drops later wildcard
        # groups. TCSG puts the longer admin-ajax Allow after the broad
        # Disallow and publishes Crawl-delay in a separate wildcard group.
        if "*" in entry.useragents and self.default_entry is not None:
            self.default_entry.rulelines.extend(entry.rulelines)
            delays = (self.default_entry.delay or 0, entry.delay or 0)
            self.default_entry.delay = max(delays) or None
            entry = self.default_entry
        else:
            super()._add_entry(entry)
        entry.rulelines.sort(key=lambda rule: (len(rule.path), rule.allowance), reverse=True)


class WarnAccessError(RuntimeError):
    pass


class WarnSession(requests.Session):
    def __init__(self, sleep=None, clock=None, gap=None, stop_at_first_429=False):
        super().__init__()
        self.gap = MIN_REQUEST_GAP_SECONDS if gap is None else gap
        self.stop_at_first_429 = stop_at_first_429
        self.robots = RobotsGate(user_agent=WARN_UA, parser_factory=_WarnRobotsParser)
        self._sleep = sleep or time.sleep
        self._clock = clock or time.monotonic
        self._last_request = {}

    def _space_requests(self, url):
        """Keep MIN_REQUEST_GAP_SECONDS between hits on one host."""
        host = urlsplit(url).netloc
        now = self._clock()
        wait = self._last_request.get(host, -1e9) + self.gap - now
        if wait > 0:
            self._sleep(wait)
            now = self._clock()
        self._last_request[host] = now

    def check_robots(self, url):
        verdict, note = self.robots.verdict(url)
        if verdict != ALLOW:
            label = "REFUSED" if verdict == DISALLOW else "ACCESS UNKNOWN"
            raise WarnAccessError(f"{label}: {note}")

    def send(self, request, **kwargs):
        # Session.send also handles each redirect via this method, so the
        # upstream scrapers cannot follow an unchecked result or detail link.
        self.check_robots(request.url)
        request.headers["User-Agent"] = WARN_UA
        kwargs["timeout"] = kwargs.get("timeout") or 40
        for attempt in range(RETRY_ATTEMPTS + 1):
            self.robots.pace(request.url)
            self._space_requests(request.url)
            response = super().send(request, **kwargs)
            if response.status_code not in (429, 503) or attempt == RETRY_ATTEMPTS:
                break
            if self.stop_at_first_429 and response.status_code == 429:
                asked = response.headers.get("Retry-After")
                response.close()
                raise WarnAccessError(
                    f"{request.method} returned HTTP 429 (rate limited, "
                    f"Retry-After {asked or 'not given'}); stopped without retrying")
            if response.status_code == 503 and "Wordfence" in response.text:
                break
            wait = retry_after_seconds(response.headers.get("Retry-After"))
            if wait is None:
                wait = min(DEFAULT_RETRY_SECONDS * 2 ** attempt, MAX_RETRY_AFTER_SECONDS)
            response.close()
            print(f"WARN {urlsplit(request.url).netloc} answered HTTP {response.status_code}; "
                  f"waiting {wait:.0f}s before attempt {attempt + 2} of {RETRY_ATTEMPTS + 1}")
            self._sleep(wait)
        # requests calls send() once per redirect hop with allow_redirects=False,
        # and each next hop passes through the robots check above, so a 3xx is
        # returned to it. Anything else at 300 or above is a failure.
        hop = 300 <= response.status_code < 400 and kwargs.get("allow_redirects") is False
        if response.status_code >= 300 and not hop:
            detail = " (Wordfence access block)" if (
                response.status_code == 503 and "Wordfence" in response.text
                and "access to this service has been limited" in response.text.lower()
            ) else ""
            response.close()
            raise WarnAccessError(f"{request.method} returned HTTP {response.status_code}{detail}")
        return response
