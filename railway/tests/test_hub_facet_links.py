"""The tracker page links the indexable industry, country and state pages (includes/facet-pages.php)."""
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin/ai-layoff-tracker"
FACETS = (PLUGIN / "includes/facet-pages.php").read_text()
TEMPLATE = (PLUGIN / "templates/page-tracker.php").read_text()


class HubFacetLinks(unittest.TestCase):
    def helper(self):
        return FACETS.split("function alt_facet_hub_links", 1)[1].split("function alt_facet_sitemap_url", 1)[0]

    def test_it_uses_the_sitemap_set_so_no_noindex_page_is_linked(self):
        self.assertIn("alt_facet_sitemap_entries()", self.helper())

    def test_lists_are_alphabetical_and_carry_no_counts(self):
        body = self.helper()
        self.assertIn("strcasecmp($a['display'], $b['display'])", body)
        self.assertNotIn("events", body)
        block = TEMPLATE.split("alt_facet_hub_links()", 1)[1].split("</section>", 1)[0]
        self.assertNotIn("alt-browse-n", block)

    def test_it_is_cached_on_the_data_version(self):
        body = self.helper()
        self.assertIn("set_transient($cache_key", body)
        self.assertIn("get_option('alt_data_ver'", body)

    def test_the_hub_renders_all_three_dimensions(self):
        for dim in ("industry", "country", "state"):
            self.assertIn("'%s' =>" % dim, TEMPLATE.split("alt_facet_hub_links()", 1)[1][:600])


if __name__ == "__main__":
    unittest.main()
