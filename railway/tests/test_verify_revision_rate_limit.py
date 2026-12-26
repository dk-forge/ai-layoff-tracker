"""The deploy verify step must survive a GitHub API 403 rate limit (todo#4358)."""
import pathlib
import re
import unittest

WORKFLOW = pathlib.Path(__file__).resolve().parents[2] / ".github/workflows/deploy-plugin.yml"


def _verify_step() -> str:
    text = WORKFLOW.read_text()
    return text[text.index("  verify-revision:"):]


class VerifyRevisionRateLimit(unittest.TestCase):
    def test_reads_are_authenticated(self):
        step = _verify_step()
        self.assertIn("GH_READ_TOKEN: ${{ github.token }}", step)
        self.assertIn('add_header("Authorization"', step)

    def test_rate_limit_is_retried_not_fatal(self):
        self.assertTrue(re.search(r"\(403, 429, 500, 502, 503, 504\)", _verify_step()))

    def test_only_the_helper_calls_urlopen(self):
        calls = [l for l in _verify_step().splitlines() if "urllib.request.urlopen(" in l]
        self.assertEqual(len(calls), 1, calls)


if __name__ == "__main__":
    unittest.main()
