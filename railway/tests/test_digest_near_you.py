"""Near you (todo#3738): a reader's own place first, a prompt when none is saved.

Runs the PURE functions of includes/digest-near-you.php under the php CLI with a
tiny location stub. Rows are only ever stored rows; the fallback chain is
state (US) -> country -> nothing.
"""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "wordpress-plugin" / "ai-layoff-tracker"
MOD = PLUGIN / "includes" / "digest-near-you.php"
sys.path.insert(0, str(ROOT / "railway"))
import digest_send  # noqa: E402
import digest_layout  # noqa: E402

PHP = shutil.which("php")

HARNESS = r"""<?php
define('ABSPATH', '/');
function esc_html($s) { return htmlspecialchars((string) $s, ENT_QUOTES); }
function esc_url($s) { return htmlspecialchars((string) $s, ENT_QUOTES); }
function alt_locations_resolve($p) {
    $m = array(
        'gn:nyc' => array('place' => 'gn:nyc', 'city' => 'New York', 'metro' => '', 'state' => 'US-NY', 'country' => 'US', 'region' => 'north_america'),
        'gn:sf'  => array('place' => 'gn:sf', 'city' => 'San Francisco', 'metro' => '', 'state' => 'US-CA', 'country' => 'US', 'region' => 'north_america'),
        'DE'     => array('place' => 'DE', 'city' => '', 'metro' => '', 'state' => '', 'country' => 'DE', 'region' => 'europe'),
    );
    return $m[$p] ?? null;
}
function alt_locations_name($id) { return array('gn:nyc' => 'New York City', 'gn:sf' => 'San Francisco', 'DE' => 'Germany')[$id] ?? ''; }
require %s;
$loc = array('countries' => array('US' => array('n' => 'United States'), 'DE' => array('n' => 'Germany')),
             'admin' => array('US-NY' => array('n' => 'New York'), 'US-CA' => array('n' => 'California')));
$out = array();
$ny = alt_near_you_scopes(json_encode(array('place' => array('value' => 'gn:nyc'))), $loc);
$out['ny_scopes'] = $ny;
$out['de_scopes'] = alt_near_you_scopes(json_encode(array('place' => array('value' => 'DE'))), $loc);
$out['none'] = alt_near_you_scopes('', $loc);
// state has rows -> state wins
$p1 = alt_near_you_pick($ny, function ($s) { return $s['level'] === 'state' ? array(array('company' => 'Acme', 'job_count' => 120, 'd' => '2026-12-23', 'url' => 'https://x.test/a')) : array(array('company' => 'Wide', 'job_count' => 5, 'd' => '2026-12-23')); });
$out['state_pick'] = $p1['scope']['level'];
// state empty -> country
$p2 = alt_near_you_pick($ny, function ($s) { return $s['level'] === 'country' ? array(array('company' => 'Wide', 'job_count' => 5, 'd' => '2026-12-23')) : array(); });
$out['country_pick'] = $p2['scope']['level'];
// nothing anywhere -> null section
$out['nothing'] = alt_near_you_section(alt_near_you_pick($ny, function ($s) { return array(); }));
$sec = alt_near_you_section($p1);
$out['html'] = $sec['html']; $out['text'] = $sec['text'];
$two = alt_near_you_scopes(json_encode(array('place' => array('value' => 'gn:nyc'), 'other' => array(array('value' => 'DE')))), $loc);
$mp = alt_near_you_sections(alt_near_you_pick_each($two, function ($s) { return array(array('company' => $s['name'] . ' Co', 'job_count' => 7, 'd' => '2026-12-23')); }));
$out['multi_text'] = $mp ? $mp['text'] : null;
$out['multi_none'] = alt_near_you_sections(alt_near_you_pick_each($two, function ($s) { return array(); }));
$ef = alt_near_you_section(array('scope' => array('name' => 'New York'), 'rows' => array(
    array('company' => 'Acme', 'job_count' => 40, 'st' => 'warn', 'eff' => '2027-01-05', 'ann' => '2026-09-24', 'd' => '2026-09-24'),
    array('company' => 'Beta', 'job_count' => 0, 'st' => 'warn', 'eff' => '2027-01-05', 'ann' => '', 'd' => '2027-01-05'),
    array('company' => 'Ford', 'job_count' => 2300, 'st' => 'news', 'eff' => '2026-12-26', 'ann' => '2026-12-26', 'd' => '2026-12-26'),
    array('company' => 'Zalando', 'job_count' => 500, 'st' => 'news', 'eff' => '2026-12-23', 'ann' => '', 'd' => '2026-12-23'),
    array('company' => 'Gamma', 'job_count' => 9, 'st' => 'sec', 'eff' => '2026-12-20', 'ann' => '', 'd' => '2026-12-20'))));
$out['eff_text'] = $ef['text'];
$us2 = alt_near_you_scopes(json_encode(array('place' => array('value' => 'gn:nyc'), 'other' => array(array('value' => 'gn:sf')))), $loc);
$out['us2_levels'] = array_map(function ($s) { return $s['level'] . ':' . $s['place']; }, $us2);
$only_country = function ($s) { return $s['level'] === 'country' ? array(array('company' => 'USCo', 'job_count' => 5, 'st' => 'sec', 'eff' => '2026-12-20', 'ann' => '', 'd' => '2026-12-20')) : array(); };
$out['us2_picks'] = count(alt_near_you_pick_each($us2, $only_country));
$ny_has = function ($s) { return $s['level'] === 'state' && $s['state'] === 'NY' ? array(array('company' => 'NYCo', 'job_count' => 5, 'st' => 'sec', 'eff' => '2026-12-20', 'ann' => '', 'd' => '2026-12-20')) : ($s['level'] === 'country' ? array(array('company' => 'USCo', 'job_count' => 5, 'st' => 'sec', 'eff' => '2026-12-20', 'ann' => '', 'd' => '2026-12-20')) : array()); };
$out['us2_text'] = alt_near_you_sections(alt_near_you_pick_each($us2, $ny_has))['text'];
$fb = alt_near_you_sections(alt_near_you_pick_each($ny, $only_country));
$out['fallback_text'] = $fb['text']; $out['fallback_html'] = $fb['html'];
$pr = alt_near_you_prompt('https://x.test/prefs/abc');
$out['prompt'] = $pr; $out['prompt_none'] = alt_near_you_prompt('');
echo json_encode($out);
"""


def run():
    code = HARNESS % json.dumps(str(MOD))
    p = subprocess.run([PHP], input=code, capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr + p.stdout
    return json.loads(p.stdout)


@unittest.skipUnless(PHP, "php CLI not installed")
class NearYou(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = run()

    def test_new_york_city_scopes_state_then_country(self):
        s = self.r["ny_scopes"]
        self.assertEqual([x["level"] for x in s], ["state", "country"])
        self.assertEqual((s[0]["state"], s[0]["name"], s[1]["country"]), ("NY", "New York", "United States"))

    def test_non_us_place_scopes_country_only(self):
        s = self.r["de_scopes"]
        self.assertEqual([(x["level"], x["country"]) for x in s], [("country", "Germany")])

    def test_no_saved_place_has_no_scopes(self):
        self.assertEqual(self.r["none"], [])

    def test_narrowest_scope_with_rows_wins(self):
        self.assertEqual(self.r["state_pick"], "state")
        self.assertEqual(self.r["country_pick"], "country")

    def test_no_local_rows_means_no_section(self):
        self.assertIsNone(self.r["nothing"])

    def test_section_says_why_and_shows_stored_figures_only(self):
        self.assertIn("Near you: New York", self.r["html"])
        self.assertIn("Acme, 120 jobs, 23 Dec 2026", self.r["text"])
        self.assertIn("you chose New York", self.r["text"])

    def test_footer_names_what_the_reader_chose_not_the_wider_list_a_fallback_landed_on(self):
        # todo#3738 live check 30 Dec: a New York reader with no local rows was told "you chose United States".
        t = self.r["fallback_text"]
        self.assertIn("Near you: United States", t)
        self.assertIn("you chose New York City when you subscribed", t)
        self.assertNotIn("you chose United States", t)
        self.assertIn("This is the United States list for that place.", t)
        self.assertNotIn("you chose United States", self.r["fallback_html"])

    def test_reader_with_two_places_gets_a_section_for_each(self):
        t = self.r["multi_text"]
        self.assertIn("Near you: New York", t)
        self.assertIn("Near you: Germany", t)
        self.assertLess(t.index("Near you: New York"), t.index("Near you: Germany"))

    def test_effective_date_leads_with_a_label_and_announcement_is_extra(self):
        t = self.r["eff_text"]
        self.assertIn("- Acme, 40 jobs, takes effect 5 Jan 2027, announced 24 Sep 2026", t)
        self.assertNotIn("Beta, takes effect", t)

    def test_a_single_warn_date_may_be_a_notice_date_so_it_is_not_called_an_effective_date(self):
        # Texas and DC store the notice date in layoff_date when no effective date is filed.
        self.assertIn("- Beta, dated 5 Jan 2027", self.r["eff_text"])

    def test_news_rows_say_reported_never_takes_effect(self):
        t = self.r["eff_text"]
        self.assertIn("- Ford, 2,300 jobs, reported 26 Dec 2026", t)
        self.assertIn("- Zalando, 500 jobs, reported 23 Dec 2026", t)
        self.assertNotIn("Ford, 2,300 jobs, takes effect", t)
        self.assertNotIn("Zalando, 500 jobs, takes effect", t)

    def test_other_source_types_get_the_neutral_word_dated(self):
        self.assertIn("- Gamma, 9 jobs, dated 20 Dec 2026", self.r["eff_text"])

    def test_each_us_place_keeps_its_own_country_fallback(self):
        self.assertEqual(self.r["us2_levels"], ["state:0", "country:0", "state:1", "country:1"])
        self.assertEqual(self.r["us2_picks"], 1)  # both places fall back to the same country: shown once
        t = self.r["us2_text"]
        self.assertIn("Near you: New York", t)
        self.assertIn("Near you: United States", t)  # California has no rows, its country fallback still shows
        self.assertEqual(t.count("USCo"), 1)

    def test_two_places_without_rows_still_mean_no_section(self):
        self.assertIsNone(self.r["multi_none"])

    def test_prompt_links_to_the_readers_own_page_or_is_absent(self):
        self.assertIn("https://x.test/prefs/abc", self.r["prompt"]["text"])
        self.assertIsNone(self.r["prompt_none"])


class Wiring(unittest.TestCase):
    def test_relay_puts_near_you_first_for_layoff_readers_only(self):
        src = (ROOT / "railway" / "digest_send.py").read_text(encoding="utf-8")
        self.assertIn('parts.insert(0, ("near_you"', src)
        self.assertIn('"layoff" in (recipient.get("lists") or [])', src.split('near = recipient.get("near_you_section")')[1][:300])

    def test_near_you_never_changes_the_product_name(self):
        parts = [("near_you", "<p>x</p>", "x", "", ("", True)), ("articles", "<p>a</p>", "a", "", ("", True))]
        self.assertEqual(digest_layout.product_name(parts), digest_layout.CAREER_INSIGHTS)

    def test_module_loaded_guarded_and_both_senders_call_it(self):
        self.assertIn("'digest-near-you.php'", (PLUGIN / "ai-layoff-tracker.php").read_text(encoding="utf-8"))
        for f in ("digest-api.php", "subscribe.php"):
            self.assertIn("alt_near_you_section_for", (PLUGIN / "includes" / f).read_text(encoding="utf-8"))


class FallbackSenderKeepsSubjectApart(unittest.TestCase):
    """alt_digest_send builds subject and preview from its own lists, not from the body parts."""

    def test_subject_and_preheader_do_not_read_the_body_parts(self):
        src = (PLUGIN / "includes" / "subscribe.php").read_text(encoding="utf-8")
        start = src.index("if (!$parts_html) continue;")
        end = src.index("implode('', $parts_html)", start)
        block = src[start:end]
        self.assertIn("alt_digest_subject_line($freq, $from_date, $to_date, $headings,", block)
        self.assertIn("$subject_parts", block)
        self.assertIn("$sections[$list]['preheader']", block)
        # the only place the near-you block touches the parts is a body unshift, after the empty check
        self.assertEqual(block.count("array_unshift($parts_html"), 1)
        self.assertNotIn("$parts_html[0]", block)
        self.assertNotIn("reset($parts_html)", block)


class NearYouIsBodyOnly(unittest.TestCase):
    """It must not lead the subject, the preview line or the CTA campaign."""

    @staticmethod
    def _build(with_near):
        payload = {"freq": "daily", "from": "2026-12-23", "to": "2026-12-24",
                   "sections": {"layoff": {
                       "html": "<h2>Layoffs today</h2><p>Big cuts at Acme.</p>",
                       "text": "Layoffs today\nBig cuts at Acme.",
                       "preheader": "Acme cut 900 jobs", "metric": "900 jobs"}}}
        rec = {"email": "r@example.test", "unsub_url": "https://asktherecruiter.com/blog/u/1",
               "manage_url": "https://asktherecruiter.com/blog/p/1", "lists": ["layoff"]}
        if with_near:
            rec["near_you_section"] = {"html": "<h2>Near you: New York</h2><ul><li>Local Co</li></ul>",
                                       "text": "Near you: New York\n- Local Co"}
        return digest_send.build_message(payload, rec, "A <n@example.test>", "r@example.test")

    def test_subject_preheader_and_cta_campaign_are_unchanged(self):
        import re
        a, b = self._build(False), self._build(True)
        self.assertEqual(a.subject, b.subject)
        pre = lambda h: re.findall(r'display:none[^>]*>([^<]*)<', h)[:1]
        self.assertEqual(pre(a.html), pre(b.html))
        self.assertEqual(a.text.count("Affected by a layoff?"), b.text.count("Affected by a layoff?"))
        self.assertGreaterEqual(b.text.count("Affected by a layoff?"), 1)
        self.assertEqual(a.html.count("Affected by a layoff?"), b.html.count("Affected by a layoff?"))
        self.assertGreaterEqual(b.html.count("Affected by a layoff?"), 1)
        camp = lambda h: sorted(set(re.findall(r"utm_campaign=([A-Za-z0-9_-]+)", h)))
        self.assertEqual(camp(a.html), camp(b.html))

    def test_the_block_is_in_the_body_before_the_news(self):
        b = self._build(True)
        self.assertIn("Near you: New York", b.html)
        self.assertLess(b.text.index("Near you: New York"), b.text.index("Big cuts at Acme"))


if __name__ == "__main__":
    unittest.main()
