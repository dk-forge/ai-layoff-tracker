"""POST /layoffs/v1/subscriber-lists: the app asks which lists a verified email has.

Pinned because each failure is silent: the route must be key gated (it answers
for any address), must be POST (the address is never in a URL), must answer
only for a CONFIRMED row, and must never return a token, id or timestamp.
"""
import os
import re
import unittest

SRC = open(os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin",
                        "ai-layoff-tracker", "includes", "subscribe.php"), encoding="utf-8").read()
ROUTE = re.search(r"register_rest_route\('layoffs/v1', '/subscriber-lists', array\((.*?)\)\);", SRC, re.S).group(1)
FUNC = re.search(r"function alt_api_subscriber_lists\(\$request\) \{(.*?)\n\}\n", SRC, re.S).group(1)


class SubscriberListsEndpoint(unittest.TestCase):
    def test_route_is_post_and_key_gated_and_fails_closed(self):
        self.assertIn("'methods'             => 'POST'", ROUTE)
        self.assertIn("alt_api_permission", ROUTE)
        self.assertIn("__return_false", ROUTE)

    def test_only_a_confirmed_row_answers(self):
        self.assertIn("=== 'confirmed'", FUNC)

    def test_answer_carries_lists_and_frequency_only_and_is_never_cached(self):
        for forbidden in ("confirm_token", "unsub_token", "$row['id']", "created_at"):
            self.assertNotIn(forbidden, FUNC)
        self.assertIn("no-store", FUNC)
        self.assertIn("array('lists' => $lists, 'stopped' => $stopped, 'stopped_at' => $stopped_at)", FUNC)

    def test_stopped_is_true_only_for_an_unsubscribed_row(self):
        self.assertIn("=== 'unsubscribed'", FUNC)
        self.assertIn("unsubscribed_at", FUNC)


if __name__ == "__main__":
    unittest.main()
