import unittest

from sources.warn_custom import _state_landing_url


class StateLandingUrlYear(unittest.TestCase):
    def test_florida_2027_notice_links_the_2027_list(self):
        self.assertTrue(_state_landing_url("FL", "2027-01-05").endswith("year=2027"))

    def test_earlier_notices_keep_the_stored_link(self):
        self.assertTrue(_state_landing_url("FL", "2026-12-01").endswith("year=2026"))
        self.assertTrue(_state_landing_url("FL", "2025-03-01").endswith("year=2026"))

    def test_undated_or_other_state_unchanged(self):
        self.assertTrue(_state_landing_url("FL", None).endswith("year=2026"))
        self.assertNotIn("2027", _state_landing_url("TX", "2027-01-01"))


if __name__ == "__main__":
    unittest.main()
