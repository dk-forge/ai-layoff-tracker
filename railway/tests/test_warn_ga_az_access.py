"""Access failures reproduced from public state responses on 2026-12-14."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import requests

from sources import warn, warn_custom
from sources.warn_access import RobotsGate, WarnAccessError, WarnSession


FIXTURES = Path(__file__).parent / "fixtures"
GA = warn.STATE_WARN_URL["GA"]
AZ = warn.STATE_WARN_URL["AZ"]
GA_AJAX = "https://www.tcsg.edu/wp-admin/admin-ajax.php"
GA_ROBOTS = "https://www.tcsg.edu/robots.txt"
AZ_ROBOTS = "https://www.azjobconnection.gov/robots.txt"


class FixtureBody(io.BytesIO):
    def read(self, size=-1, *, decode_content=False):
        return super().read(size)


def response(request, status, filename=None, content_type="text/html", body=b""):
    result = requests.Response()
    result.request = request
    result.url = request.url
    result.status_code = status
    result.headers["Content-Type"] = content_type
    result.encoding = "utf-8"
    result._content = (FIXTURES / filename).read_bytes() if filename else body
    result.raw = FixtureBody(result.content)
    return result


class WarnAccessTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.transport = patch.object(requests.adapters.HTTPAdapter, "send",
                                      side_effect=self.send)
        self.transport.start()
        self.addCleanup(self.transport.stop)
        self.routes = {
            GA_ROBOTS: (200, "warn_ga_robots_2026-12-14.txt", "text/plain"),
            AZ_ROBOTS: (403, "warn_az_robots_403_2026-12-14.html"),
            GA: (503, "warn_ga_wordfence_503_2026-12-14.html"),
        }

    def send(self, request, **_kwargs):
        self.requests.append((request.method, request.url))
        self.assertIn("Mozilla/5.0", request.headers["User-Agent"])
        self.assertIn("AiLayoffTracker/", request.headers["User-Agent"])
        url = urlsplit(request.url)._replace(query="").geturl()
        self.assertIn(url, self.routes, "unexpected outbound request")
        route = self.routes[url]
        return route(request) if callable(route) else response(request, *route)

    def test_ga_records_block_page_as_source_unreachable(self):
        self.addCleanup(warn_custom.SOURCE_UNREACHABLE.clear)
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(warn_custom.pull_warn_custom(["GA"]), [])
        self.assertIn("HTTP 503", warn_custom.SOURCE_UNREACHABLE.get("GA", ""))
        self.assertIn("Wordfence", output.getvalue())
        self.assertEqual(self.requests, [("GET", GA_ROBOTS), ("GET", GA)])

    def test_ga_allowed_ajax_still_normalizes_rows(self):
        self.routes[GA] = (
            200, None, "text/html",
            b'<script>window.gvDTglobals.push({"data":{"action":"gv_datatables_data",'
            b'"nonce":"1234567890","configHash":"fixture"}});</script>',
        )
        self.routes[GA_AJAX] = (
            200, None, "application/json",
            b'{"data":[["","Fixture Employer","12/2/2026","124"]]}',
        )
        sleep = Mock()
        with patch("sources.warn_access.RobotsGate",
                   side_effect=lambda **kwargs: RobotsGate(sleep=sleep, **kwargs)):
            rows = warn_custom.fetch_ga()
        self.assertEqual([(r["company_name"], r["layoff_date"], r["job_count"])
                          for r in rows], [("Fixture Employer", "2026-12-02", 124)])
        self.assertEqual(self.requests, [("GET", GA_ROBOTS), ("GET", GA), ("POST", GA_AJAX)])
        sleep.assert_called_once()
        self.assertGreater(sleep.call_args.args[0], 0)

    def test_az_refusal_is_logged_before_the_register_is_read(self):
        from warn_guarded_scraper import main

        output = io.StringIO()
        with patch("warn_guarded_scraper.run_scraper") as scrape, redirect_stdout(output):
            self.assertEqual(main(["AZ"]), 2)
        scrape.assert_not_called()
        self.assertIn("AZ", output.getvalue())
        self.assertIn("robots.txt refused", output.getvalue())
        self.assertIn("HTTP 403", output.getvalue())
        self.assertEqual(self.requests, [("GET", AZ_ROBOTS)])

    def test_arizona_is_read_on_mondays_only(self):
        with patch.object(warn, "_weekly_state_due", return_value=False), \
                patch.object(warn.subprocess, "run") as run, redirect_stdout(io.StringIO()):
            run.return_value.returncode = 0
            warn._run_scraper(["AZ", "OH"], "/tmp/warn-fixture")
        self.assertEqual([c.args[0][-1] for c in run.call_args_list], ["OH"])

    def test_monitoring_does_not_expect_a_state_skipped_today(self):
        with patch.object(warn, "_weekly_state_due", return_value=False):
            self.assertEqual(warn.weekly_states_skipped_today(), frozenset({"AZ"}))
        with patch.object(warn, "_weekly_state_due", return_value=True):
            self.assertEqual(warn.weekly_states_skipped_today(), frozenset())

    def test_generic_ga_and_az_use_guarded_subprocess(self):
        with patch.object(warn, "_weekly_state_due", return_value=True), \
                patch.object(warn.subprocess, "run") as run:
            run.return_value.returncode = 0
            warn._run_scraper(["AZ", "GA", "OH"], "/tmp/warn-fixture")
        az_cmd, ga_cmd, oh_cmd = [call.args[0] for call in run.call_args_list]
        self.assertTrue(az_cmd[1].endswith("/warn_guarded_scraper.py"))
        self.assertTrue(ga_cmd[1].endswith("/warn_guarded_scraper.py"))
        self.assertEqual(oh_cmd[0], "warn-scraper")

    def test_generic_access_failure_reports_access_and_continues(self):
        output = io.StringIO()
        with patch.object(warn, "_weekly_state_due", return_value=True), \
                patch.object(warn.subprocess, "run") as run, redirect_stdout(output):
            run.side_effect = [Mock(returncode=2), Mock(returncode=0)]
            warn._run_scraper(["AZ", "OH"], "/tmp/warn-fixture")
        self.assertIn("WARN AZ access failed", output.getvalue())
        self.assertEqual(run.call_count, 2)

    def test_allowed_az_search_does_not_authorize_disallowed_details(self):
        self.routes[AZ_ROBOTS] = (
            200, None, "text/plain", b"User-agent: *\nDisallow: /search/warn_lookups/\n",
        )
        self.routes[AZ] = (200,)
        with WarnSession() as session:
            self.assertEqual(session.get(AZ).status_code, 200)
            with self.assertRaisesRegex(WarnAccessError, "REFUSED.*disallows this path"):
                session.get(f"{AZ}/123")
        self.assertEqual(self.requests, [("GET", AZ_ROBOTS), ("GET", AZ)])

    def test_allowed_az_upstream_reports_register_http_failure(self):
        from warn.platforms.job_center import site
        from warn_guarded_scraper import main

        self.routes[AZ_ROBOTS] = (404,)
        self.routes[AZ] = (503,)
        output = io.StringIO()
        # The child normally exits after the CLI. Restore its module binding
        # here because this test calls the child entry point in-process.
        with tempfile.TemporaryDirectory() as workdir, patch.object(site, "requests", requests), \
                patch("time.sleep") as slept:
            with redirect_stdout(output):
                result = main(["--data-dir", workdir, "--cache-dir", workdir, "AZ"])
            self.assertFalse((Path(workdir) / "az.csv").exists())
        self.assertEqual(result, 2)
        self.assertIn("GET returned HTTP 503", output.getvalue())
        # One robots fetch, then the register fetch and its three waited retries.
        self.assertEqual(len(self.requests), 5)
        self.assertEqual(self.requests[0], ("GET", AZ_ROBOTS))
        self.assertTrue(all(r[1].startswith(f"{AZ}?") for r in self.requests[1:]))
        self.assertTrue(slept.called)

    def test_redirect_destination_is_checked_before_request(self):
        destination = "https://redirect.example"

        def redirect(request):
            result = response(request, 302)
            result.headers["Location"] = f"{destination}/blocked"
            return result

        self.routes[AZ_ROBOTS] = (404,)
        self.routes[AZ] = redirect
        self.routes[f"{destination}/robots.txt"] = (403,)
        with WarnSession() as session:
            with self.assertRaisesRegex(WarnAccessError, "robots.txt refused"):
                session.get(AZ)
        self.assertEqual(self.requests, [
            ("GET", AZ_ROBOTS), ("GET", AZ), ("GET", f"{destination}/robots.txt"),
        ])


    def test_a_two_hop_redirect_chain_is_followed_and_each_hop_is_checked(self):
        first, second = "https://hop1.example/a", "https://hop2.example/b"

        def hop(target):
            def route(request):
                result = response(request, 301)
                result.headers["Location"] = target
                return result
            return route

        self.routes[AZ_ROBOTS] = (404,)
        self.routes[AZ] = hop(first)
        self.routes[first] = hop(second)
        self.routes[second] = (200, None, "text/html", b"ok")
        for host in ("hop1.example", "hop2.example"):
            self.routes[f"https://{host}/robots.txt"] = (404,)
        with WarnSession() as session:
            result = session.get(AZ)
        self.assertEqual(result.status_code, 200)
        urls = [u for _, u in self.requests]
        for expected in (first, second, "https://hop1.example/robots.txt", "https://hop2.example/robots.txt"):
            self.assertIn(expected, urls)
