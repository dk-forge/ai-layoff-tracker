"""Robots and response checks for the Georgia and Arizona WARN collectors."""

from urllib.robotparser import RobotFileParser

import requests

try:
    from robots_gate import ALLOW, DISALLOW, PUBLISHER_UA, RobotsGate
except ModuleNotFoundError:
    from railway.robots_gate import ALLOW, DISALLOW, PUBLISHER_UA, RobotsGate


WARN_UA = f"{PUBLISHER_UA} Mozilla/5.0"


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
    def __init__(self):
        super().__init__()
        self.robots = RobotsGate(user_agent=WARN_UA, parser_factory=_WarnRobotsParser)

    def check_robots(self, url):
        verdict, note = self.robots.verdict(url)
        if verdict != ALLOW:
            label = "REFUSED" if verdict == DISALLOW else "ACCESS UNKNOWN"
            raise WarnAccessError(f"{label}: {note}")

    def send(self, request, **kwargs):
        # Session.send also handles each redirect via this method, so the
        # upstream scrapers cannot follow an unchecked result or detail link.
        self.check_robots(request.url)
        self.robots.pace(request.url)
        request.headers["User-Agent"] = WARN_UA
        kwargs["timeout"] = kwargs.get("timeout") or 40
        response = super().send(request, **kwargs)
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
