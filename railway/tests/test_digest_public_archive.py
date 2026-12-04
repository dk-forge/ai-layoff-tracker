"""The public digest archive: /ai-layoff-tracker/digest/ and /<date>/.

Owner decision 2026-10-15. The archive copy must carry NO subscriber data, no
personal unsubscribe or preferences link and no tracking pixel. Two gates hold
that, and both are tested here: the Python cleaner and record check
(digest_archive.public_record / assert_public) and the plugin's own refusal
(alt_digest_pub_is_public), run as REAL PHP against the real record.
Offline: PHP runs locally with WordPress stubbed; nothing touches the site.
"""
import json
import html
import os
import re
import shutil
import subprocess
import sys
import unittest
import urllib.parse
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import digest_archive  # noqa: E402
import digest_preview  # noqa: E402

PHP_FILE = (Path(__file__).resolve().parents[2]
            / "wordpress-plugin/ai-layoff-tracker/includes/digest-public-archive.php")
STUBS = ("define('ABSPATH','/');define('ALT_VERSION','t');"
         "function add_action(){}function add_filter(){}"
         "function home_url($p=''){return 'https://asktherecruiter.com/blog'.$p;}"
         "function wp_json_encode($v,$f=0){return json_encode($v,$f);}")


def php(expr, data=None):
    code = (STUBS + f"require {json.dumps(str(PHP_FILE))};"
            "$in=json_decode(stream_get_contents(STDIN),true);"
            f"echo json_encode({expr});")
    out = subprocess.run(["php", "-r", code], input=json.dumps(data),
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


class PythonRecord(unittest.TestCase):
    def setUp(self):
        self.payload = digest_preview.sample_payload()
        self.record = digest_archive.public_record(self.payload, "weekly")
        self.recipient = self.payload["recipients"][0]

    def test_no_subscriber_data_survives(self):
        blob = self.record["html"] + self.record["text"] + self.record["subject"]
        for secret in (self.recipient["email"], self.recipient["unsub_url"],
                       self.recipient["manage_url"], "a" * 64, "b" * 64):
            self.assertNotIn(secret, blob)
        low = blob.lower()
        for marker in ("unsub", "preferences/", "alt_digest_", "mailto:", "@"):
            self.assertNotIn(marker, low)
        digest_archive.assert_public(self.record)

    def test_no_tracking_pixel_and_only_our_own_charts(self):
        import re
        imgs = re.findall(r"<img\b[^>]*>", self.record["html"])
        self.assertEqual(len(imgs), len(self.record["charts"]))
        for img in imgs:
            self.assertRegex(img, r'^<img src="cid:chart-[1-3]"')

    def test_a_relay_pixel_is_stripped_even_if_injected(self):
        html = '<p>x</p><img src="https://pixel.example/o.gif" width="1">'
        self.assertNotIn("<img", digest_archive.sanitize_html(html, keep_charts=True))

    def test_assert_public_refuses_a_leak(self):
        for leak in ("reader@example.com", "https://x/?t=abc",
                     '<img src="https://p.example/o.gif">', "unsubscribe here"):
            bad = dict(self.record, html=self.record["html"] + leak)
            with self.assertRaises(ValueError, msg=leak):
                digest_archive.assert_public(bad)

    def test_posting_is_through_the_keyed_call_and_never_raises(self):
        seen = {}

        def call(path, payload=None):
            seen["path"], seen["payload"] = path, payload
            return {"ok": True}

        digest_archive.post_public_record(self.payload, "weekly", call=call)
        self.assertEqual(seen["path"], "digest-archive")
        self.assertEqual(seen["payload"]["date"], "2026-10-12")

        def boom(path, payload=None):
            raise OSError("host down")
        self.assertIsNone(digest_archive.post_public_record(self.payload, "weekly", call=boom))

    def test_monthly_and_unknown_kinds_are_not_archived(self):
        self.assertIsNone(digest_archive.public_record(self.payload, "monthly"))


@unittest.skipUnless(shutil.which("php"), "no php binary: UNKNOWN, NOT RUN")
class PluginGate(unittest.TestCase):
    def setUp(self):
        self.record = digest_archive.public_record(digest_preview.sample_payload(), "weekly")

    def test_the_real_record_is_accepted(self):
        self.assertTrue(php("alt_digest_pub_is_public($in['html'],$in['text'])", self.record))

    def test_every_leak_is_refused_server_side(self):
        for leak in ("reader@example.com",
                     '<a href="https://asktherecruiter.com/blog/wp-admin/admin-post.php?action=alt_digest_unsub&t=aa">x</a>',
                     '<a href="https://asktherecruiter.com/blog/ai-layoff-tracker/preferences/1-bb/">x</a>',
                     '<img src="https://pixel.example/o.gif" alt="x">',
                     '<img src="cid:chart-1">',
                     "<script>1</script>",
                     '<p style="background:url(https://x.example/a)">x</p>'):
            with self.subTest(leak=leak):
                self.assertFalse(php("alt_digest_pub_is_public($in['h'],'')",
                                     {"h": self.record["html"] + leak}))

    def test_dates_ranges_and_precedence(self):
        self.assertEqual(php("alt_digest_pub_valid_date($in)", "2026-02-30"), "")
        self.assertEqual(php("alt_digest_pub_valid_date($in)", "2026-10-12"), "2026-10-12")
        rows = [{"edition_date": d} for d in ("2026-10-01", "2026-10-12", "2026-09-20")]
        got = php("alt_digest_pub_filter_range($in,'2026-09-25','')", rows)
        self.assertEqual([r["edition_date"] for r in got], ["2026-10-12", "2026-10-01"])
        got = php("alt_digest_pub_filter_range($in,'bogus','2026-10-01')", rows)
        self.assertEqual([r["edition_date"] for r in got], ["2026-10-01", "2026-09-20"])
        self.assertFalse(php("alt_digest_pub_should_replace('weekly','daily')"))
        self.assertTrue(php("alt_digest_pub_should_replace('daily','weekly')"))

    def test_charts_point_at_our_own_url(self):
        # The PNG path is off by default since the 2026-10-28 redesign; the
        # archive must still rewrite a chart correctly if it is turned back on.
        from unittest import mock
        import digest_send
        with mock.patch.object(digest_send, "IMAGE_CHARTS", True):
            record = digest_archive.public_record(digest_preview.sample_payload(), "weekly")
        body = php("alt_digest_pub_body($in,'https://asktherecruiter.com/blog/ai-layoff-tracker/digest/2026-10-12/')",
                   record["html"])
        self.assertIn('src="https://asktherecruiter.com/blog/ai-layoff-tracker/digest/2026-10-12/chart-1.png"', body)
        self.assertNotIn("cid:", body)

    def test_jsonld_is_newsarticle_and_dataset(self):
        row = {"subject": self.record["subject"], "edition_date": "2026-10-12",
               "period_from": "2026-10-06", "kind": "weekly"}
        nodes = php("alt_digest_pub_jsonld($in,'https://u/','',"
                    "'2026-10-13T11:30:00+00:00')", row)
        self.assertEqual([n["@type"] for n in nodes], ["NewsArticle", "Dataset"])
        self.assertEqual(nodes[1]["temporalCoverage"], "2026-10-06/2026-10-12")

    def test_charts_decode_only_small_pngs(self):
        charts = self.record["charts"] + [{"n": 3, "alt": "x", "png": "R0lGODlh"}]
        got = php("array_keys(alt_digest_pub_decode_charts($in))", charts)
        self.assertEqual(got, [c["n"] for c in self.record["charts"]])


@unittest.skipUnless(shutil.which("php"), "no php binary: UNKNOWN, NOT RUN")
class ArchiveMatchCheck(unittest.TestCase):
    def cta_html(self, campaign):
        cta_file = PHP_FILE.with_name("atr-signup-cta.php")
        stubs = (
            "function esc_url($s){return htmlspecialchars($s,ENT_QUOTES); }"
            "function esc_html($s){return htmlspecialchars($s,ENT_QUOTES); }"
            "function esc_attr($s){return htmlspecialchars($s,ENT_QUOTES); }"
            "function add_query_arg($a,$u){return $u.(strpos($u,'?')===false?'?':'&').http_build_query($a); }"
            "function alt_resume_cta_base(){return 'https://asktherecruiter.com'; }"
        )
        code = (STUBS + stubs + f"require {json.dumps(str(cta_file))};"
                + f"require {json.dumps(str(PHP_FILE))};"
                + f"echo alt_digest_pub_cta_html({json.dumps(campaign)});")
        return subprocess.run(["php", "-r", code], capture_output=True,
                              text=True, check=True, timeout=60).stdout

    def test_hub_and_edition_have_one_tracked_match_check(self):
        for campaign in ("digest_hub", "digest_edition"):
            with self.subTest(campaign=campaign):
                markup = self.cta_html(campaign)
                hrefs = re.findall(r'href="([^"]+)"', markup)
                self.assertEqual(len(hrefs), 1)
                url = urllib.parse.urlsplit(html.unescape(hrefs[0]))
                self.assertEqual(url.netloc, "asktherecruiter.com")
                self.assertEqual(url.path, "/resume-score")
                self.assertEqual(dict(urllib.parse.parse_qsl(url.query)), {
                    "utm_source": "ai-layoff-tracker", "utm_medium": "referral",
                    "utm_campaign": campaign, "utm_content": "inline",
                })
                rel = re.search(r'<a\b[^>]*\brel="([^"]+)"', markup).group(1)
                self.assertIn("nofollow", rel.split())
                self.assertIn("Check my resume", html.unescape(re.sub(r"<[^>]+>", "", markup)))

    def test_helper_is_optional_during_partial_upload(self):
        self.assertEqual(php("alt_digest_pub_cta_html('x')"), "")

    def test_call_sites_precede_filters_and_edition_body(self):
        source = PHP_FILE.read_text(encoding="utf-8")
        hub = source.split("function alt_digest_pub_render_hub()", 1)[1].split("\n}", 1)[0]
        page = source.split("function alt_digest_pub_render_page($row)", 1)[1].split("\n}", 1)[0]
        hub_call = "alt_digest_pub_cta_html('digest_hub')"
        page_call = "alt_digest_pub_cta_html('digest_edition')"
        self.assertEqual(hub.count(hub_call), 1)
        self.assertLess(hub.index("newest first.</p>"), hub.index(hub_call))
        self.assertLess(hub.index(hub_call), hub.index('<form class="f"'))
        self.assertEqual(page.count(page_call), 1)
        self.assertLess(page.index("This is the public copy of the email.</p>"), page.index(page_call))
        self.assertLess(page.index(page_call), page.index("alt_digest_pub_edition_ref("))
        self.assertLess(page.index(page_call), page.index("alt_digest_pub_body("))
        self.assertEqual(hub.count("alt_digest_pub_signup_line('digest_hub')"), 1)
        self.assertEqual(page.count("alt_digest_pub_signup_line('digest_edition')"), 1)

    def test_standalone_styles_keep_the_line_visible_and_link_sized(self):
        css = php("alt_digest_pub_css()")
        self.assertIn(".alt-atr-cta{margin:1rem 0;padding:.7rem .9rem;", css)
        self.assertIn("border:1px solid rgba(127,127,127,.4);border-radius:8px;line-height:1.5", css)
        self.assertIn(".alt-atr-cta a{font-weight:600;text-decoration:underline;display:inline-block;min-height:24px}", css)

    def test_match_check_copy_guard(self):
        for campaign in ("digest_hub", "digest_edition"):
            text = html.unescape(re.sub(r"<[^>]+>", "", self.cta_html(campaign))).lower()
            for forbidden in ("\u2014", "honest", "blind", "!", "r\u00e9sum\u00e9"):
                self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()


class CorrectionReachesThePublicCopy(unittest.TestCase):
    """Audit 2026-11-12: /digest/2026-11-08/ kept "134,595 verified job cuts"
    with no note, while the same W45 edition under /editions/weekly/2026-W45/
    carried its 2026-11-09 correction to 30,595. A reader who follows the
    email's own archive links must see the correction too."""

    def test_weekly_copy_maps_to_its_iso_week_edition(self):
        self.assertEqual(php("alt_digest_pub_edition_ref($in)",
                             {"edition_date": "2026-11-08", "kind": "weekly",
                              "html": "<p>AI Layoff Tracker</p>"}),
                         ["weekly", "2026-W45"])

    def test_daily_copy_maps_only_when_it_carries_the_layoff_section(self):
        self.assertEqual(php("alt_digest_pub_edition_ref($in)",
                             {"edition_date": "2026-11-12", "kind": "daily",
                              "html": "<p>AI Layoff Tracker</p><p>Talent</p>"}),
                         ["daily", "2026-11-12"])
        self.assertIsNone(php("alt_digest_pub_edition_ref($in)",
                              {"edition_date": "2026-11-12", "kind": "daily",
                               "html": "<p>Talent Intelligence Tracker</p>"}))

    def test_notes_render_above_the_copy_and_are_escaped(self):
        out = php("alt_digest_pub_corrections_html($in)",
                  [{"at": "2026-11-09", "note": "W45 revised to 30,595 <b>x</b>."}])
        self.assertIn("Correction to this edition", out)
        self.assertIn("2026-11-09: W45 revised to 30,595 &lt;b&gt;x&lt;/b&gt;.", out)
        self.assertEqual(php("alt_digest_pub_corrections_html($in)", []), "")
