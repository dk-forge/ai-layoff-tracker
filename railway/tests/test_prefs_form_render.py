"""Manage subscriptions (todo#3906): the REAL form code, rendered for a synthetic subscriber, offline.

A live click-through needs a real subscriber token (a row plus a confirmation email), so this
renders alt_prefs_form() from the plugin source with WordPress stubbed and checks the controls a
reader needs, and that alt_prefs_split() only applies reductions at once. No network, no data.
"""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

INC = Path(__file__).resolve().parents[2] / 'wordpress-plugin' / 'ai-layoff-tracker' / 'includes'
FUNCS = {
    'subscriber-prefs.php': ['alt_prefs_sign', 'alt_prefs_token', 'alt_prefs_url', 'alt_prefs_freq_rank',
                             'alt_prefs_split', 'alt_prefs_form'],
    'subscribe.php': ['alt_digest_lists', 'alt_digest_valid_freq', 'alt_digest_monthly_enabled',
                      'alt_digest_list_names'],
}
STUBS = r"""
function esc_url($v){return htmlspecialchars((string)$v);} function esc_attr($v){return htmlspecialchars((string)$v);}
function esc_html($v){return htmlspecialchars((string)$v);} function home_url($p=''){return 'https://example.test'.$p;}
function wp_salt($k=''){return 'salt';} function apply_filters($t,$v){return $v;}
function alt_digest_link_base(){return 'digest';} function alt_digest_unsub_url($t){return 'https://example.test/digest/unsubscribe/'.$t.'/';}
function alt_prefs_follows_of($id){return array();}
"""


def _fn(file, name):
    src = (INC / file).read_text()
    m = re.search(r'^function %s\(.*?^}\n' % name, src, re.S | re.M)
    assert m, name
    return m.group(0)


def php(body):
    code = STUBS + ''.join(_fn(f, n) for f, ns in FUNCS.items() for n in ns) + body
    return subprocess.run(['php', '-r', code], capture_output=True, text=True, check=True).stdout


ROW = ("array('id'=>7,'unsub_token'=>str_repeat('a',64),'signup_places'=>'',"
       "'consent_layoff'=>1,'freq_layoff'=>'weekly','consent_talent'=>0,'freq_talent'=>'weekly',"
       "'consent_articles'=>1,'freq_articles'=>'daily')")


@unittest.skipUnless(shutil.which('php'), 'php not installed')
class PrefsFormRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = php('$row=%s; echo alt_prefs_form($row);' % ROW)

    def test_save_posts_to_the_signed_preferences_url(self):
        self.assertRegex(self.html, r'<form[^>]+method="post"[^>]+action="https://example\.test/digest/preferences/7-[0-9a-f]{64}/"')
        self.assertIn('name="alt_prefs_save" value="1"', self.html)
        self.assertRegex(self.html, r'<button type="submit">Save</button>')

    def test_every_list_has_a_tick_and_a_frequency_and_reflects_the_saved_state(self):
        for key, checked, freq in (('layoff', True, 'weekly'), ('talent', False, 'weekly'), ('articles', True, 'daily')):
            tick = re.search(r'<input type="checkbox" name="alt_list_%s" value="1"([^>]*)>' % key, self.html)
            self.assertIsNotNone(tick, key)
            self.assertEqual(checked, 'checked' in tick.group(1), key)
            sel = re.search(r'<select aria-label="[^"]+" name="alt_freq_%s">(.*?)</select>' % key, self.html, re.S)
            self.assertIsNotNone(sel, key)
            self.assertIn('<option value="%s" selected>' % freq, sel.group(1))
            self.assertGreaterEqual(sel.group(1).count('<option'), 2)

    def test_at_least_one_list_error_and_an_unsubscribe_link_exist(self):
        self.assertIn('data-alt-list-error role="alert" hidden', self.html)
        self.assertIn('data-alt-list-choices', self.html)
        self.assertRegex(self.html, r'<a href="https://example\.test/digest/unsubscribe/a{64}/">unsubscribe</a>')

    def test_only_reductions_apply_at_once(self):
        out = php('$row=%s; $w=array("consent_layoff"=>0,"freq_layoff"=>"weekly","consent_talent"=>1,'
                  '"freq_talent"=>"weekly","consent_articles"=>1,"freq_articles"=>"weekly");'
                  '$r=alt_prefs_split($row,$w); echo json_encode($r);' % ROW)
        import json
        r = json.loads(out)
        self.assertEqual(['layoff'], r['stopped'])
        self.assertTrue(r['adds'])                              # ticking talent adds mail: parked
        self.assertEqual(0, r['now']['consent_talent'])         # not applied until confirmed
        self.assertEqual(0, r['now']['consent_layoff'])         # stopping applies at once
        self.assertEqual('weekly', r['now']['freq_articles'])   # slower applies at once


if __name__ == '__main__':
    unittest.main()
