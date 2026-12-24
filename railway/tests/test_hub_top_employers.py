"""The tracker page links the top employers (includes/company-index.php, templates/page-tracker.php)."""
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin/ai-layoff-tracker"
INDEX = (PLUGIN / "includes/company-index.php").read_text()
TEMPLATE = (PLUGIN / "templates/page-tracker.php").read_text()


class TopEmployers(unittest.TestCase):
    def test_the_hub_renders_fifty_company_links_from_the_helper(self):
        self.assertIn("alt_company_top_links(50)", TEMPLATE)
        self.assertIn("alt-browse-top", TEMPLATE)

    def test_only_employers_with_an_indexable_page_are_linked(self):
        # The URL comes from the same canonical-slug lookup the sitemap uses, and an
        # employer without one is skipped, so the hub never links a noindex page.
        body = INDEX.split("function alt_company_top_links", 1)[1].split("/* ---", 1)[0]
        self.assertIn("alt_company_directory_url_for_company", body)
        # 24 Dec 2026: 14 of the first 50 live links were noindex pages, because a directory row
        # exists for a company below the two-event floor. Keep only urls the sitemap offers.
        self.assertIn("alt_company_directory_indexable_lastmods()", body)
        self.assertIn("!isset($indexable[$url])", body)

    def test_it_uses_the_trackers_own_population_and_is_cached(self):
        body = INDEX.split("function alt_company_top_links", 1)[1].split("/* ---", 1)[0]
        self.assertIn("superset_of=0 AND announced=0", body)
        self.assertIn("set_transient($cache_key", body)
        self.assertIn("get_option('alt_data_ver'", body)


if __name__ == "__main__":
    unittest.main()
