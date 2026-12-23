"""The welcome mail invites a free account with the NEWSLETTER code
(Dk 2026-12-23). The digest footer stays condensed (36-word cap, test_digest_edition_feedback_1104)."""
import pathlib
import unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker" / "includes"
URL = "https://asktherecruiter.com/signin?invite=NEWSLETTER"


class AccountInvite(unittest.TestCase):
    def test_welcome_mail_footer_links_the_newsletter_invite_below_manage(self):
        src = (PLUGIN / "account-mail.php").read_text(encoding="utf-8")
        manage = src.index("array('Manage subscriptions', $prefs_url)")
        invite = src.index(URL)
        unsub = src.index("array('Unsubscribe', $unsub_url)")
        self.assertLess(manage, invite)
        self.assertLess(invite, unsub)


if __name__ == "__main__":
    unittest.main()
