"""Job topic at sign-up (todo#3738): validated against the talent plugin's list, used as the open-roles default."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INC = ROOT / "wordpress-plugin" / "ai-layoff-tracker" / "includes"
PHP = shutil.which("php")

HARNESS = r"""<?php
define('ABSPATH', '/');
function sanitize_text_field($s) { return trim((string) $s); }
function wp_html_excerpt($s, $n, $m) { return substr($s, 0, $n); }
function wp_json_encode($v, $f = 0) { return json_encode($v, $f); }
function alt_locations_resolve($p) { return $p === 'gn:x' ? array('place' => 'gn:x', 'city' => '', 'metro' => '', 'state' => '', 'country' => 'US', 'region' => '') : null; }
function alt_near_you_country($row) { return 'US'; }
function add_action() {}
function tit_open_roles_choices() { return array('countries' => array('US' => 'United States'), 'families' => array('engineering' => 'Engineering', 'sales' => 'Sales')); }
require %s; require %s;
$out = array();
$ok = alt_signup_places_from_post(array('alt_other_places' => '[]', 'alt_signup_topic' => 'sales'));
$out['topic'] = $ok['topic'] ?? null;
$bad = alt_signup_places_from_post(array('alt_other_places' => '[]', 'alt_signup_topic' => 'not_a_topic'));
$out['bad_has_topic'] = isset($bad['topic']);
$out['family_from_json'] = alt_open_roles_family(array('signup_places' => json_encode(array('topic' => array('value' => 'sales')))));
$out['explicit_wins'] = alt_open_roles_family(array('talent_family' => 'engineering', 'signup_places' => json_encode(array('topic' => array('value' => 'sales')))));
$out['none'] = alt_open_roles_family(array());
$out['all_topics_wins'] = alt_open_roles_family(array('talent_family' => '', 'signup_places' => json_encode(array('topic' => array('value' => 'sales')))));
$out['null_falls_back'] = alt_open_roles_family(array('talent_family' => null, 'signup_places' => json_encode(array('topic' => array('value' => 'sales')))));
$out['all_countries_wins'] = alt_open_roles_country(array('talent_country' => '', 'signup_places' => json_encode(array('place' => array('value' => 'gn:x')))));
$out['saved_all'] = alt_open_roles_prefs_from_post(array('alt_talent_country' => '', 'alt_talent_family' => ''));
echo json_encode($out);
"""


@unittest.skipUnless(PHP, "php CLI not installed")
class JobTopic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        code = HARNESS % (json.dumps(str(INC / "signup-places.php")), json.dumps(str(INC / "digest-open-roles.php")))
        p = subprocess.run([PHP], input=code, capture_output=True, text=True, timeout=30)
        assert p.returncode == 0, p.stderr + p.stdout
        cls.r = json.loads(p.stdout)

    def test_a_listed_topic_is_saved(self):
        self.assertEqual(self.r["topic"], {"value": "sales", "suggestion": ""})

    def test_an_unlisted_topic_is_dropped(self):
        self.assertFalse(self.r["bad_has_topic"])

    def test_choosing_all_on_the_prefs_page_beats_the_signup_default(self):
        self.assertEqual(self.r["saved_all"], {"talent_country": "", "talent_family": ""})
        self.assertEqual(self.r["all_topics_wins"], "")
        self.assertEqual(self.r["all_countries_wins"], "")
        self.assertEqual(self.r["null_falls_back"], "sales")

    def test_signup_topic_is_the_open_roles_default_and_explicit_choice_wins(self):
        self.assertEqual(self.r["family_from_json"], "sales")
        self.assertEqual(self.r["explicit_wins"], "engineering")
        self.assertEqual(self.r["none"], "")


if __name__ == "__main__":
    unittest.main()
