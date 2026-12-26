"""The welcome mail links the app beta sign-in page below Manage subscriptions, with no invite code
in the link (Dk 2026-12-26: only ATRBETA works, and he hands it out himself). The digest footer stays
condensed (36-word cap, test_digest_edition_feedback_1104)."""
import pathlib
import unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker" / "includes"
URL = "https://asktherecruiter.com/signin"


class AccountInvite(unittest.TestCase):
    def test_welcome_mail_footer_links_the_signin_page_below_manage(self):
        src = (PLUGIN / "account-mail.php").read_text(encoding="utf-8")
        manage = src.index("array('Manage subscriptions', $prefs_url)")
        link = src.index("array('Join the free app beta', '" + URL + "')")
        unsub = src.index("array('Unsubscribe', $unsub_url)")
        self.assertLess(manage, link)
        self.assertLess(link, unsub)

    def test_no_plugin_file_hands_out_an_invite_code(self):
        for path in PLUGIN.rglob("*.php"):
            self.assertNotIn("signin?invite=", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
