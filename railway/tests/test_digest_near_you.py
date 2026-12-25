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
        'DE'     => array('place' => 'DE', 'city' => '', 'metro' => '', 'state' => '', 'country' => 'DE', 'region' => 'europe'),
    );
    return $m[$p] ?? null;
}
require %s;
$loc = array('countries' => array('US' => array('n' => 'United States'), 'DE' => array('n' => 'Germany')),
             'admin' => array('US-NY' => array('n' => 'New York')));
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


if __name__ == "__main__":
    unittest.main()
