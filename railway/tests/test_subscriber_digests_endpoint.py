"""GET /layoffs/v1/subscriber-digests: keyed digests for the Mailjet batch job.

Pinned: key gated and fails closed, GET only, HMAC digests of EVERY row and never
an address in the answer, never cached, rate limited, a failed read is a 503 and
never an empty list, nothing logged.
"""
import os
import re
import unittest

SRC = open(os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin",
                        "ai-layoff-tracker", "includes", "subscribe.php"), encoding="utf-8").read()
ROUTE = re.search(r"register_rest_route\('layoffs/v1', '/subscriber-digests', array\((.*?)\)\);", SRC, re.S).group(1)
FUNC = re.search(r"function alt_api_subscriber_digests\(\$request\) \{(.*?)\n\}\n", SRC, re.S).group(1)


class SubscriberDigests(unittest.TestCase):
    def test_route_is_get_and_key_gated_and_fails_closed(self):
        self.assertIn("'methods'             => 'GET'", ROUTE)
        self.assertIn("alt_api_permission", ROUTE)
        self.assertIn("__return_false", ROUTE)

    def test_every_row_is_digested_with_the_api_key(self):
        self.assertIn("SELECT email FROM $table\"", FUNC)
        self.assertNotIn("WHERE", FUNC)
        self.assertIn("hash_hmac('sha256', strtolower(trim((string) $email)), $key)", FUNC)
        self.assertIn("alt_get_api_key()", FUNC)

    def test_answer_carries_no_address_and_is_never_cached(self):
        answer = FUNC.split("$res = new WP_REST_Response(array(\n        'digests'")[1]
        self.assertNotIn("$email", answer)
        self.assertIn("no-store", FUNC)

    def test_failed_read_is_503_not_empty_and_calls_are_rate_limited(self):
        self.assertGreaterEqual(FUNC.count(", 503)"), 2)
        self.assertIn("last_error", FUNC)
        self.assertIn(", 429)", FUNC)

    def test_nothing_is_logged(self):
        for forbidden in ("error_log", "alt_log", "wp_mail"):
            self.assertNotIn(forbidden, FUNC)


if __name__ == "__main__":
    unittest.main()
