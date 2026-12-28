"""A 429 from a state WARN site is waited out; requests to one host are spaced."""
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import requests

from sources import warn_access
from sources.warn_access import WarnAccessError, WarnSession, retry_after_seconds

URL = "https://example.test/warn"


def reply(request, status, headers=None):
    result = requests.Response()
    result.request = request
    result.url = request.url
    result.status_code = status
    result.headers.update(headers or {})
    result._content = b"ok" if status == 200 else b"slow down"
    result.raw = io.BytesIO(result._content)
    return result


class SessionWaits(unittest.TestCase):
    def session(self, statuses):
        self.sleeps = []
        self.now = [0.0]

        def sleep(seconds):
            self.sleeps.append(seconds)
            self.now[0] += seconds

        session = WarnSession(sleep=sleep, clock=lambda: self.now[0])
        session.check_robots = lambda url: None
        session.robots.pace = lambda url: None
        queue = list(statuses)
        patcher = patch.object(requests.Session, "send",
                               side_effect=lambda req, **kw: reply(req, *queue.pop(0)))
        patcher.start()
        self.addCleanup(patcher.stop)
        return session

    def test_waits_as_long_as_retry_after_asks_then_succeeds(self):
        session = self.session([(429, {"Retry-After": "7"}), (200,)])
        response = session.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertIn(7.0, self.sleeps)

    def test_strict_session_stops_at_the_first_429_without_retrying(self):
        self.sleeps = []
        queue = [(429, {"Retry-After": "30"}), (200,)]
        session = WarnSession(sleep=self.sleeps.append, gap=5.0, stop_at_first_429=True)
        session.check_robots = lambda url: None
        session.robots.pace = lambda url: None
        with patch.object(requests.Session, "send",
                          side_effect=lambda req, **kw: reply(req, *queue.pop(0))):
            with self.assertRaisesRegex(WarnAccessError, "HTTP 429.*Retry-After 30.*without retrying"):
                session.get(URL)
        self.assertEqual(len(queue), 1)
        self.assertEqual(self.sleeps, [])

    def test_gives_up_with_the_status_after_the_last_attempt(self):
        session = self.session([(429, {"Retry-After": "1"})] * (warn_access.RETRY_ATTEMPTS + 1))
        with self.assertRaisesRegex(WarnAccessError, "HTTP 429"):
            session.get(URL)

    def test_no_header_backs_off_from_five_seconds(self):
        session = self.session([(429,), (429,), (200,)])
        session.get(URL)
        self.assertEqual([s for s in self.sleeps if s >= 5], [5.0, 10.0])

    def test_two_requests_to_one_host_are_spaced(self):
        session = self.session([(200,), (200,)])
        session.get(URL)
        session.get(URL)
        self.assertAlmostEqual(sum(self.sleeps), warn_access.MIN_REQUEST_GAP_SECONDS)

    def test_a_long_retry_after_is_capped(self):
        self.assertEqual(retry_after_seconds("86400"), warn_access.MAX_RETRY_AFTER_SECONDS)
        self.assertIsNone(retry_after_seconds("not a date"))

    def test_a_404_is_not_retried(self):
        session = self.session([(404,)])
        with self.assertRaisesRegex(WarnAccessError, "HTTP 404"):
            session.get(URL)
        self.assertEqual(self.sleeps, [])


if __name__ == "__main__":
    unittest.main()


class ProbeStatePage(unittest.TestCase):
    def test_names_the_status_the_state_answered(self):
        from sources import warn
        with patch.object(WarnSession, "check_robots", lambda self, url: None), \
                patch.object(requests.Session, "send",
                             side_effect=lambda req, **kw: reply(req, 403)):
            line = warn._probe_state_page("MO")
        self.assertIn("MO diagnostic", line)
        self.assertIn("HTTP 403", line)

    def test_an_unknown_state_does_not_raise(self):
        from sources import warn
        self.assertIn("no page address", warn._probe_state_page("ZZ"))
