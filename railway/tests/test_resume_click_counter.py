"""The layoff-to-resume click counter (dk-forge/todo#2983, follow-up).

The resume line went live on 2026-11-25 and PostHog could not say whether
anyone used it: it recorded no session on /blog at all and 56 site-wide in 24
days, so its "0 clicks" was UNKNOWN, not zero. The counter makes the number
ours, counted on our own server, and keeps the promise the digest footer
already makes: "Links in it pass through a counter on our own site, which adds
1 to a total for that link. It stores no identifier."

Every guard below drives the REAL PHP through
tests/fixtures/resume_click_harness.php (WordPress stubs plus a SQLite wpdb):

  * the reader ALWAYS lands on /resume-score with the full UTM set, whether
    the hit was counted, throttled, a bot, a HEAD or junk parameters;
  * a human GET adds 1, a bot user agent adds to `bot` instead, a HEAD adds
    nothing, and one address past the ceiling stops adding;
  * NO IDENTITY IS STORED: the schema is five columns and the whole database
    is dumped after requests carrying a known address and user agent;
  * the line on company pages and in the daily and weekly digest links
    through the counter, and falls back to the direct link when the counter
    file has not landed yet (FTPS race);
  * the keyed report sums what was counted, and the report script prints it.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import digest_utm  # noqa: E402
import test_digest_briefing as brief_t  # noqa: E402

ROOT = HERE.parents[1]
PLUGIN = ROOT / "wordpress-plugin" / "ai-layoff-tracker"
INC = PLUGIN / "includes"
MAIN = PLUGIN / "ai-layoff-tracker.php"
HARNESS = HERE / "fixtures" / "resume_click_harness.php"
PHP = shutil.which("php")

GO = "https://asktherecruiter.com/blog/wp-json/layoffs/v1/resume-go"
TARGET = "https://asktherecruiter.com/resume-score"
HUMAN_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Safari/604.1"
BOT_UA = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"


def assert_target(tc, url, medium, slug):
    parts = urllib.parse.urlsplit(url)
    tc.assertEqual(f"{parts.scheme}://{parts.netloc}{parts.path}", TARGET, url)
    tc.assertEqual(urllib.parse.parse_qs(parts.query, keep_blank_values=True),
                   {"utm_source": ["ai-layoff-tracker"], "utm_medium": [medium],
                    "utm_campaign": ["layoff-resume-loop"], "utm_content": [slug]}, url)


def assert_counter(tc, url, medium, slug):
    parts = urllib.parse.urlsplit(url)
    tc.assertEqual(f"{parts.scheme}://{parts.netloc}{parts.path}", GO, url)
    tc.assertEqual(urllib.parse.parse_qs(parts.query, keep_blank_values=True),
                   {"m": [medium], "c": [slug]}, url)


@unittest.skipUnless(PHP, "UNKNOWN, NOT RUN: php not installed")
class Harness(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="alt-rc-")
        self.db = os.path.join(self.dir, "rc.sqlite")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def php(self, mode, **args):
        p = subprocess.run([PHP, str(HARNESS), str(INC), self.db, mode, json.dumps(args)],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        return json.loads(p.stdout.strip().splitlines()[-1])

    def go(self, *requests):
        return self.php("go", requests=list(requests))

    def rows(self):
        dump = self.php("dump")
        return dump.get("wp_alt_resume_clicks", {"rows": []})["rows"]


class Redirect(Harness):

    def test_human_get_lands_on_tagged_target_and_counts_one(self):
        r = self.go({"params": {"m": "company-page", "c": "amazon"}, "ua": HUMAN_UA})["results"][0]
        self.assertEqual(r["status"], 302)
        assert_target(self, r["headers"]["Location"], "company-page", "amazon")
        self.assertIn("no-store", r["headers"]["Cache-Control"])
        self.assertEqual(r["headers"]["X-Robots-Tag"], "noindex, nofollow")
        self.assertEqual(self.rows(), [{"day": "2026-12-18", "medium": "company-page",
                                        "slug": "amazon", "human": 1, "bot": 0}])

    def test_digest_medium_is_kept(self):
        r = self.go({"params": {"m": "digest-email", "c": "crothall-healthcare"}})["results"][0]
        assert_target(self, r["headers"]["Location"], "digest-email", "crothall-healthcare")
        self.assertEqual(self.rows()[0]["medium"], "digest-email")

    def test_junk_parameters_still_land_and_are_normalised(self):
        res = self.go({"params": {"m": "evil", "c": "../../<script>Acme Co"}},
                      {"params": {}},
                      {"params": {"m": "digest-email", "c": "x" * 300}})["results"]
        assert_target(self, res[0]["headers"]["Location"], "company-page", "script-acme-co")
        assert_target(self, res[1]["headers"]["Location"], "company-page", "unknown")
        assert_target(self, res[2]["headers"]["Location"], "digest-email", "x" * 64)
        self.assertTrue(all(r["status"] == 302 for r in res))
        self.assertEqual(sorted(r["slug"] for r in self.rows()), ["script-acme-co", "unknown", "x" * 64])

    def test_location_never_leaves_our_target(self):
        r = self.go({"params": {"m": "company-page", "c": "https://evil.example/x"}})["results"][0]
        self.assertTrue(r["headers"]["Location"].startswith(TARGET + "?"), r)

    def test_bot_counts_as_bot_not_human(self):
        self.go({"params": {"m": "company-page", "c": "intel"}, "ua": BOT_UA},
                {"params": {"m": "company-page", "c": "intel"}, "ua": ""})
        row = self.rows()[0]
        self.assertEqual((row["human"], row["bot"]), (0, 2))

    def test_head_redirects_but_does_not_count(self):
        r = self.go({"params": {"m": "company-page", "c": "intel"}, "method": "HEAD"})["results"][0]
        self.assertEqual(r["status"], 302)
        self.assertEqual(self.rows(), [])

    def test_one_address_past_the_ceiling_stops_counting_but_still_lands(self):
        reqs = [{"params": {"m": "company-page", "c": "intel"}, "ip": "198.51.100.9"}] * 25
        reqs.append({"params": {"m": "company-page", "c": "intel"}, "ip": "198.51.100.10"})
        res = self.go(*reqs)
        self.assertTrue(all(r["status"] == 302 for r in res["results"]))
        ceiling = int(re.search(r"ALT_RESUME_CLICK_CEILING',\s*(\d+)",
                                (INC / "resume-click.php").read_text()).group(1))
        self.assertLess(ceiling, 25)
        self.assertEqual(self.rows()[0]["human"], ceiling + 1)
        # The throttle key expires and is a hash, never the address.
        for key, val in res["transients"].items():
            self.assertNotIn("198.51.100", key)
            self.assertGreater(val["ttl"], 0)

    def test_days_are_separate_rows(self):
        self.go({"params": {"m": "company-page", "c": "intel"}, "day": "2026-12-17"},
                {"params": {"m": "company-page", "c": "intel"}, "day": "2026-12-18"})
        self.assertEqual(sorted(r["day"] for r in self.rows()), ["2026-12-17", "2026-12-18"])


class NoIdentity(Harness):

    def test_schema_is_five_columns(self):
        self.php("install")
        cols = self.php("dump")["wp_alt_resume_clicks"]["columns"]
        self.assertEqual(sorted(cols), ["bot", "day", "human", "medium", "slug"])

    def test_no_address_or_user_agent_reaches_any_table(self):
        ua = "Mozilla/5.0 UNIQUE-UA-MARKER-7731"
        self.go({"params": {"m": "company-page", "c": "intel"}, "ua": ua,
                 "ip": "192.0.2.201", "remote": "192.0.2.202"})
        blob = json.dumps(self.php("dump"))
        for needle in ("UNIQUE-UA-MARKER", "192.0.2.201", "192.0.2.202"):
            self.assertNotIn(needle, blob)


class Report(Harness):

    def test_keyed_report_sums_by_medium_and_slug(self):
        self.go({"params": {"m": "company-page", "c": "amazon"}, "day": "2026-12-10"},
                {"params": {"m": "company-page", "c": "amazon"}, "day": "2026-12-11", "ip": "203.0.113.8"},
                {"params": {"m": "company-page", "c": "intel"}, "ua": BOT_UA},
                {"params": {"m": "digest-email", "c": "crothall-healthcare"}},
                {"params": {"m": "company-page", "c": "old"}, "day": "2026-10-01"})
        out = self.php("report", params={"days": 30})
        self.assertEqual(out["status"], 200)
        d = out["data"]
        self.assertEqual((d["from"], d["to"]), ("2026-11-19", "2026-12-18"))
        self.assertEqual(d["totals"], {"company-page": {"human": 2, "bot": 1},
                                       "digest-email": {"human": 1, "bot": 0}})
        self.assertEqual(d["by_slug"][0], {"medium": "company-page", "slug": "amazon", "human": 2, "bot": 0})
        self.assertNotIn("old", json.dumps(d["by_slug"]))
        self.assertIn("no-store", out["headers"]["Cache-Control"])

    def test_report_with_no_table_is_a_503_not_a_zero(self):
        # A missing table and a failed SHOW TABLES look the same: both UNKNOWN.
        out = self.php("report", params={"days": 7})
        self.assertEqual(out["status"], 503)
        self.assertNotIn("totals", out["data"])

    def test_an_empty_table_is_an_observed_zero(self):
        self.php("install")
        out = self.php("report", params={"days": 7})
        self.assertEqual(out["status"], 200)
        self.assertEqual(out["data"]["totals"], {"company-page": {"human": 0, "bot": 0},
                                                 "digest-email": {"human": 0, "bot": 0}})

    def test_a_failed_read_is_a_503_not_a_zero(self):
        # Codex P2 on #878: a query error must reach the report script as UNKNOWN.
        self.go({"params": {"m": "company-page", "c": "amazon"}})
        out = self.php("report", params={"days": 7}, fail_reads=True)
        self.assertEqual(out["status"], 503)
        self.assertNotIn("totals", out["data"])
        self.assertEqual(self.php("report", params={"days": 7})["status"], 200)

    def test_days_is_clamped(self):
        self.php("install")
        d = self.php("report", params={"days": 99999}, today="2026-12-18")["data"]
        self.assertEqual(d["from"], "2025-11-14")   # 400 days back, inclusive

    def test_routes_public_redirect_keyed_report(self):
        routes = self.php("routes")
        self.assertEqual(routes["/resume-go"], {"methods": "GET", "permission": "__return_true"})
        self.assertEqual(routes["/resume-clicks"], {"methods": "GET", "permission": "alt_api_permission"})


class Links(Harness):

    def test_company_page_and_email_link_through_the_counter(self):
        out = self.php("line", company="Acme Co", slug="acme-co")
        hrefs = [urllib.parse.unquote(h.replace("&amp;", "&"))
                 for h in re.findall(r'href="([^"]+)"', out["html"])]
        self.assertEqual(len(hrefs), 1)
        assert_counter(self, hrefs[0], "company-page", "acme-co")
        email_html, email_text = out["email"]
        href = urllib.parse.unquote(re.search(r'href="([^"]+)"', email_html).group(1).replace("&amp;", "&"))
        assert_counter(self, href, "digest-email", "acme-co")
        self.assertIn(href, email_text)
        # The link text and copy are unchanged.
        self.assertIn(">Check your resume against open jobs, free.</a>", out["html"])

    def test_without_the_counter_file_the_line_links_direct(self):
        out = self.php("line", company="Acme Co", slug="acme-co", without_counter=True)
        href = urllib.parse.unquote(re.search(r'href="([^"]+)"', out["html"]).group(1).replace("&amp;", "&"))
        assert_target(self, href, "company-page", "acme-co")

    def test_main_file_loads_it_guarded(self):
        src = MAIN.read_text(encoding="utf-8")
        self.assertRegex(src, r"\$alt_resume_click = ALT_PLUGIN_DIR \. 'includes/resume-click\.php';\s*"
                              r"if \(is_readable\(\$alt_resume_click\)\)")


@unittest.skipUnless(PHP, "UNKNOWN, NOT RUN: php not installed")
class Digest(unittest.TestCase):

    def _links(self, html):
        return [urllib.parse.unquote(u.replace("&amp;", "&"))
                for u in re.findall(r'href="([^"]+)"', html) if "resume-go" in u]

    def test_daily_and_weekly_link_through_the_counter(self):
        for freq in ("daily", "weekly"):
            with self.subTest(freq=freq):
                fx = brief_t.base_fixture()
                fx["freq"] = freq
                out = brief_t.compose(fx)
                links = self._links(out["html"])
                self.assertEqual(len(links), 1)
                assert_counter(self, links[0], "digest-email", "crothall-healthcare")
                self.assertIn(links[0], out["text"])

    def test_relay_tagger_and_briefing_link_check_leave_it_alone(self):
        fx = brief_t.base_fixture()
        out = brief_t.compose(fx)
        self.assertEqual(out["held"], [])
        hosts = digest_utm.own_hosts("https://asktherecruiter.com/blog/unsub")
        html = digest_utm.tag_html(out["html"], "weekly", hosts)
        assert_counter(self, self._links(html)[0], "digest-email", "crothall-healthcare")


class ReportScript(unittest.TestCase):

    PAYLOAD = {"from": "2026-11-19", "to": "2026-12-18",
               "totals": {"company-page": {"human": 12, "bot": 40},
                          "digest-email": {"human": 3, "bot": 1}},
               "by_slug": [{"medium": "company-page", "slug": "amazon", "human": 7, "bot": 9},
                           {"medium": "digest-email", "slug": "intel", "human": 3, "bot": 1}]}

    def test_summary_prints_totals_and_top_slugs(self):
        import resume_loop_report as r
        text = r.summarize(self.PAYLOAD)
        self.assertIn("2026-11-19 to 2026-12-18", text)
        self.assertRegex(text, r"company-page\s+12 human\s+40 bot")
        self.assertRegex(text, r"digest-email\s+3 human\s+1 bot")
        self.assertIn("amazon", text)

    def test_main_uses_the_key_and_a_browser_ish_user_agent(self):
        import resume_loop_report as r
        seen = {}

        def fake_fetch(url, headers, timeout):
            seen.update(url=url, headers=headers)
            return self.PAYLOAD

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = r.main(["--days", "30"], env={"WP_SITE_URL": "https://asktherecruiter.com/blog",
                                                  "WP_API_KEY": "k"}, fetch=fake_fetch)
        self.assertEqual(code, 0)
        self.assertEqual(seen["url"], "https://asktherecruiter.com/blog/wp-json/layoffs/v1/resume-clicks?days=30")
        self.assertEqual(seen["headers"]["X-Layoff-API-Key"], "k")
        self.assertIn("AiLayoffTracker/1.0", seen["headers"]["User-Agent"])
        self.assertIn("12 human", buf.getvalue())

    def _run(self, payload):
        import resume_loop_report as r
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = r.main([], env={"WP_API_KEY": "secret-k"}, fetch=lambda *a: payload)
        return code, buf.getvalue()

    def test_a_malformed_reading_is_unknown_not_zero(self):
        zero = {"human": 0, "bot": 0}
        good = {"from": "2026-12-01", "to": "2026-12-07",
                "totals": {"company-page": zero, "digest-email": zero}, "by_slug": []}
        bad = [None, [], {}, {"error": "x"},
               {**good, "totals": None}, {**good, "totals": {"company-page": zero}},
               {**good, "totals": {"company-page": {"human": 0}, "digest-email": zero}},
               {**good, "totals": {"company-page": {"human": "0", "bot": 0}, "digest-email": zero}},
               {**good, "by_slug": None}, {**good, "by_slug": [{"slug": "x"}]}, {**good, "from": None}]
        for payload in bad:
            with self.subTest(payload=payload):
                code, text = self._run(payload)
                self.assertEqual(code, 3)
                self.assertIn("UNKNOWN", text)
                self.assertNotIn("0 human", text)
                self.assertNotIn("secret-k", text)

    def test_a_valid_empty_reading_prints_zero(self):
        zero = {"human": 0, "bot": 0}
        code, text = self._run({"from": "2026-12-01", "to": "2026-12-07",
                                "totals": {"company-page": zero, "digest-email": zero}, "by_slug": []})
        self.assertEqual(code, 0)
        self.assertRegex(text, r"company-page\s+0 human\s+0 bot")
        self.assertIn("No human click counted", text)

    def test_missing_key_is_unknown_not_zero(self):
        import resume_loop_report as r
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = r.main([], env={}, fetch=lambda *a, **k: self.fail("must not fetch"))
        self.assertEqual(code, 3)
        self.assertIn("UNKNOWN", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
