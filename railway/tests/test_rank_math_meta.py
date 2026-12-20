"""Rank Math fields are registered for REST read-back and hidden from non-editors.

Drives the REAL include with WordPress stubs. Nothing may write a value."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
PHP = shutil.which("php")

HARNESS = r"""<?php
define('ABSPATH', '/tmp/');
$GLOBALS['reg'] = array(); $GLOBALS['hooks'] = array(); $GLOBALS['can'] = array();
function add_action($t, $f, $p = 10, $a = 1) { $GLOBALS['hooks'][$t][] = $f; }
function add_filter($t, $f, $p = 10, $a = 1) { $GLOBALS['hooks'][$t][] = $f; }
function register_post_meta($type, $key, $args) { $GLOBALS['reg'][$key] = array($type, $args); return true; }
function sanitize_text_field($v) { return trim(strip_tags((string) $v)); }
function current_user_can($cap, $id = null) { return !empty($GLOBALS['can'][$cap]); }
require $argv[1];
$out = array();
alt_register_rank_math_meta();
foreach ($GLOBALS['reg'] as $k => $v) {
    $GLOBALS['can'] = array('edit_posts' => true);
    $allowed = call_user_func($v[1]['auth_callback']);
    $GLOBALS['can'] = array();
    $denied = call_user_func($v[1]['auth_callback']);
    $out['san'][$k] = call_user_func($v[1]['sanitize_callback'], '<script>x</script> 87a');
    if ($k === 'rank_math_seo_score') { foreach (array('79','80','100','0','101','-90','8.5','087','87a','','x',' 87',"87\n") as $c) { $out['score'][$c] = call_user_func($v[1]['sanitize_callback'], $c); } }
    $out['reg'][$k] = array('type' => $v[0], 'single' => $v[1]['single'], 'rest' => $v[1]['show_in_rest'], 'allowed' => $allowed, 'denied' => $denied);
}
$meta = array('rank_math_focus_keyword' => 'k', 'rank_math_title' => 't', 'rank_math_description' => 'd', 'rank_math_seo_score' => '', 'footnotes' => '');
$post = (object) array('ID' => 7);
$r = (object) array('data' => array('meta' => $meta));
$GLOBALS['can'] = array();
$out['reader'] = array_keys(alt_hide_rank_math_meta_from_readers($r, $post)->data['meta']);
$r = (object) array('data' => array('meta' => $meta));
$GLOBALS['can'] = array('edit_post' => true);
$out['editor'] = array_keys(alt_hide_rank_math_meta_from_readers($r, $post)->data['meta']);
echo json_encode($out);
"""


@unittest.skipUnless(PHP, "php not installed")
class RankMathMeta(unittest.TestCase):
    def run_harness(self):
        with tempfile.NamedTemporaryFile("w", suffix=".php", delete=False) as f:
            f.write(HARNESS)
        res = subprocess.run([PHP, f.name, str(PLUGIN / "includes" / "rank-math-meta.php")],
                             capture_output=True, text=True, check=True)
        return json.loads(res.stdout)

    def test_four_fields_are_registered_single_and_rest_visible_to_editors_only(self):
        out = self.run_harness()
        self.assertEqual(sorted(out["reg"]), ["rank_math_description", "rank_math_focus_keyword",
                                              "rank_math_seo_score", "rank_math_title"])
        for key, spec in out["reg"].items():
            with self.subTest(key=key):
                self.assertTrue(spec["single"] and spec["rest"])
                self.assertFalse(spec["denied"])
                self.assertEqual(spec["allowed"], key != "rank_math_seo_score")

    def test_text_is_stripped_and_the_score_is_digits_only_and_not_writable(self):
        out = self.run_harness()
        self.assertEqual(out["san"]["rank_math_title"], "x 87a")
        self.assertEqual(out["san"]["rank_math_seo_score"], "")
        for ok in ("79", "80", "100", "0"):
            self.assertEqual(out["score"][ok], ok)
        for bad in ("101", "-90", "8.5", "087", "87a", "", "x", " 87", "87\n"):
            with self.subTest(bad=bad):
                self.assertEqual(out["score"][bad], "")

    def test_a_reader_never_sees_the_fields_but_an_editor_does(self):
        out = self.run_harness()
        self.assertEqual(out["reader"], ["footnotes"])
        self.assertIn("rank_math_seo_score", out["editor"])

    def test_nothing_writes_a_value(self):
        src = (PLUGIN / "includes" / "rank-math-meta.php").read_text()
        for banned in ("update_post_meta", "add_post_meta", "updateSeoScore"):
            self.assertNotIn(banned, src)

    def test_the_entrypoint_includes_it_behind_is_readable(self):
        main = (PLUGIN / "ai-layoff-tracker.php").read_text()
        self.assertIn("is_readable($alt_rank_math_meta)", main)


if __name__ == "__main__":
    unittest.main()
