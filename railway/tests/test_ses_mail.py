"""Plugin mail through SES SMTP (includes/ses-mail.php, 2026-12-08).

Held: dormant without credentials; with credentials only messages from the
verified sending domain are routed to the SES host; a non-SES host in the
config is refused; the config route never returns the password.
"""
import json
import os
import subprocess
import unittest
from pathlib import Path
from shutil import which

INC = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..",
                      "wordpress-plugin", "ai-layoff-tracker", "includes"))
PHP = which("php")

PRELUDE = r"""<?php
define('ABSPATH', '/');
$GLOBALS['opts'] = array();
function add_action($a, $b, $c = 10) {}
function get_option($k, $d = false) { return $GLOBALS['opts'][$k] ?? $d; }
function update_option($k, $v, $a = null) { $GLOBALS['opts'][$k] = $v; }
function register_rest_route() {}
class WP_REST_Response { public $data; function __construct($d, $s = 200) { $this->data = $d; } }
class Req { function __construct($m, $b = '') { $this->m = $m; $this->b = $b; }
  function get_method() { return $this->m; } function get_body() { return $this->b; } }
class Mailer { public $From = ''; public $smtp = false; public $Host = ''; public $Password = '';
  function isSMTP() { $this->smtp = true; } }
require %s;
"""


def _run(body):
    code = PRELUDE % json.dumps(os.path.join(INC, "ses-mail.php")) + body
    p = subprocess.run([PHP], input=code, capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr or p.stdout
    return json.loads(p.stdout)


@unittest.skipUnless(PHP, "php not installed")
class SesMail(unittest.TestCase):
    def test_dormant_without_credentials(self):
        out = _run(r"""$m = new Mailer(); $m->From = 'newsletter@asktherecruiter.com';
alt_ses_phpmailer_init($m); echo json_encode(array('smtp' => $m->smtp, 'on' => alt_ses_configured()));""")
        self.assertEqual(out, {"smtp": False, "on": False})

    def test_only_the_sending_domain_is_routed(self):
        out = _run(r"""$GLOBALS['opts']['alt_ses_smtp_credentials'] = array('user' => 'u', 'pass' => 'p');
$a = new Mailer(); $a->From = 'newsletter@asktherecruiter.com'; alt_ses_phpmailer_init($a);
$b = new Mailer(); $b->From = 'wordpress@other.example'; alt_ses_phpmailer_init($b);
echo json_encode(array('a' => $a->smtp, 'host' => $a->Host, 'b' => $b->smtp));""")
        self.assertTrue(out["a"])
        self.assertEqual(out["host"], "email-smtp.eu-west-1.amazonaws.com")
        self.assertFalse(out["b"])

    def test_a_non_ses_host_is_refused(self):
        out = _run(r"""$GLOBALS['opts']['alt_ses_smtp_credentials'] = array('host' => 'smtp.evil.example', 'user' => 'u', 'pass' => 'p');
echo json_encode(array('on' => alt_ses_configured()));""")
        self.assertFalse(out["on"])

    def test_config_route_never_returns_the_password(self):
        out = _run(r"""$r = alt_api_ses_config(new Req('POST', json_encode(array('user' => 'u1', 'pass' => 'SECRETPW'))));
$bad = alt_api_ses_config(new Req('POST', '{}'));
echo json_encode(array('ok' => $r->data, 'bad' => $bad->data));""")
        self.assertTrue(out["ok"]["configured"])
        self.assertNotIn("SECRETPW", json.dumps(out))
        self.assertFalse(out["bad"]["ok"])


if __name__ == "__main__":
    unittest.main()


class EveryPluginSubscriberMailIsTagged(unittest.TestCase):
    """Owner rule 2026-12-08: no purpose and audience tag, no send."""

    def test_the_helper_and_the_callers_exist(self):
        root = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker" / "includes"
        ses = (root / "mail-tags.php").read_text()
        prefs = (root / "subscriber-prefs.php").read_text()
        sub = (root / "subscribe.php").read_text()
        self.assertIn("function alt_mail_tag_headers", ses)
        self.assertIn("if (!$tags) return false;", prefs)
        self.assertIn("alt_mail_tag_headers('confirmation'", sub)
        self.assertIn("'digest', 'digest-subscribers'", sub)
        self.assertIn("'welcome', 'new-subscribers'", prefs)

    def test_every_wp_mail_call_site_carries_tags(self):
        root = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker" / "includes"
        for name in ("api.php", "contact.php", "press-list.php", "subscribe.php", "subscriber-prefs.php"):
            src = (root / name).read_text()
            calls = src.count("wp_mail(") - src.count("function_exists('wp_mail')") - src.count("wp_mail() wholesale")
            self.assertLessEqual(src.count("wp_mail(") - src.count("wp_mail() wholesale"),
                                 src.count("alt_mail_tag_headers(") + src.count("$tags"), name)

    def test_ses_mail_bypasses_wp_mail(self):
        root = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker" / "includes"
        ses = (root / "ses-mail.php").read_text()
        body = ses[ses.index("function alt_ses_send"):ses.index("function alt_api_ses_config")]
        self.assertNotIn("wp_mail(", body)
        self.assertIn("isSMTP()", body)
        self.assertIn("alt_ses_send(", (root / "subscriber-prefs.php").read_text())
        self.assertIn("alt_ses_send(", (root / "subscribe.php").read_text())
