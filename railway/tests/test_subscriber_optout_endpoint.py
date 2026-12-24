"""POST /layoffs/v1/subscriber-optout: the app's opt-outs stop tracker mail.

Pinned: key gated and fails closed, POST only (address never in a URL), acts only
on a CONFIRMED row, can only stop mail (never subscribes or creates), and the last
list turned off goes through the same unsubscribe the email link uses.
"""
import os
import re
import unittest

SRC = open(os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin",
                        "ai-layoff-tracker", "includes", "subscribe.php"), encoding="utf-8").read()
ROUTE = re.search(r"register_rest_route\('layoffs/v1', '/subscriber-optout', array\((.*?)\)\);", SRC, re.S).group(1)
FUNC = re.search(r"function alt_api_subscriber_optout\(\$request\) \{(.*?)\n\}\n", SRC, re.S).group(1)


class SubscriberOptout(unittest.TestCase):
    def test_route_is_post_and_key_gated_and_fails_closed(self):
        self.assertIn("'methods'             => 'POST'", ROUTE)
        self.assertIn("alt_api_permission", ROUTE)
        self.assertIn("__return_false", ROUTE)

    def test_only_a_confirmed_row_is_touched(self):
        self.assertIn("=== 'confirmed'", FUNC)

    def test_it_can_only_stop_mail(self):
        for forbidden in ("insert(", "'consent_' . $k] = 1", "=> 1", "alt_digest_signup", "wp_mail"):
            self.assertNotIn(forbidden, FUNC)
        self.assertIn("alt_digest_stop_sending($email, 'unsubscribed')", FUNC)

    def test_answer_is_never_cached_and_carries_no_row_data(self):
        self.assertIn("no-store", FUNC)
        for forbidden in ("confirm_token", "unsub_token", "$row['id']"):
            self.assertNotIn(forbidden, FUNC.split("$res =")[1])


if __name__ == "__main__":
    unittest.main()
