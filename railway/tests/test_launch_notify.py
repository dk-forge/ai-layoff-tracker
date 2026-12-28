"""The "tell me when you open" block: one email, one unticked consent, posts to the app waitlist."""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
PHP = (PLUGIN / "includes" / "launch-notify.php").read_text()
JS = (PLUGIN / "assets" / "launch-notify.js").read_text()
TEMPLATE = (PLUGIN / "templates" / "page-tracker.php").read_text()


class LaunchNotifyTests(unittest.TestCase):
    def test_uses_the_approved_words(self):
        for words in (
            "Want to know when Ask The Recruiter opens?",
            "Leave your email and we write once, the day we open to everyone.",
            "Email me once when Ask The Recruiter opens to everyone. We send a link first to confirm. I can unsubscribe anytime.",
            "Check your inbox for a confirmation link.",
        ):
            self.assertIn(words, PHP)

    def test_consent_box_is_never_pre_ticked(self):
        box = re.search(r'<input type="checkbox"[^>]*>', PHP).group(0)
        self.assertNotIn("checked", box)

    def test_posts_to_the_app_waitlist_with_the_launch_consent_version(self):
        self.assertIn("/api/beta/waitlist", PHP)
        self.assertIn("launch-2026-12", PHP)
        for field in ("turnstile_token", "consent_version", "landing_path", "utm", "referrer", "website"):
            self.assertIn(field, JS)

    def test_submit_is_refused_in_the_browser_until_the_box_is_ticked(self):
        self.assertRegex(JS, r"if \(!consent\.checked\) \{[^}]*return;")

    def test_it_never_touches_the_digest_store_or_the_mailing_list(self):
        for name in ("alt_digest_signup", "alt_subscribers_table", "listmonk", "consent_layoff", "consent_articles"):
            self.assertNotIn(name, PHP.lower() if name.islower() else PHP)

    def test_config_rides_a_data_attribute_not_an_inline_script(self):
        self.assertIn("data-alt-launch", PHP)
        self.assertNotIn("<script", PHP)

    def test_block_is_hidden_until_the_app_says_the_launch_list_is_open(self):
        self.assertRegex(PHP, r'<section class="alt-launch" hidden')
        self.assertIn("/api/beta/status", PHP)
        self.assertNotIn("<noscript", PHP)
        # shown only on an explicit true; init (the submit handler) is wired only then
        self.assertRegex(JS, r"if \(ok\) \{ box\.hidden = false; init\(box\)")
        self.assertNotRegex(JS, r"forEach\.call\([^)]*\), init\)")

    def test_every_failure_to_read_the_status_keeps_the_block_hidden(self):
        # non-200, missing field, timeout and network error never reveal it
        self.assertIn("r.ok ? r.json() : null", JS)
        self.assertIn("setTimeout(function () { if (ctl) ctl.abort(); }, 4000)", JS)
        self.assertRegex(JS, r"\.catch\(function \(\) \{ return false; \}\)")
        self.assertEqual(JS.count("box.hidden = false"), 1)

    def test_check_your_inbox_only_on_an_explicit_confirmation_sent_true(self):
        self.assertIn("j.confirmation_sent === true", JS)
        self.assertIn("That didn't work, please try again.", JS)
        # the success message is reached from exactly one place
        self.assertEqual(JS.count("say(cfg.done, false)"), 1)

    def test_status_is_checked_again_right_before_the_post(self):
        post = JS.index("fetch(cfg.endpoint")
        self.assertLess(JS.index("launchIsOpen(cfg).then(function (open)"), post)
        self.assertIn("if (!open) { box.hidden = true; return null; }", JS)

    def test_hub_renders_the_block_before_the_digest_form(self):
        self.assertLess(TEMPLATE.index("alt_launch_notify_block('tracker')"),
                        TEMPLATE.index("alt_digest_subscribe_form('layoff')"))


if __name__ == "__main__":
    unittest.main()
