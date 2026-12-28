"""The tracker page links the indexable industry, country and state pages (includes/facet-pages.php)."""
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin/ai-layoff-tracker"
FACETS = (PLUGIN / "includes/facet-pages.php").read_text()
TEMPLATE = (PLUGIN / "templates/page-tracker.php").read_text()


class HubFacetLinks(unittest.TestCase):
    def helper(self):
        return FACETS.split("function alt_facet_hub_links_refresh", 1)[1].split("function alt_facet_sitemap_url", 1)[0]

    def reader(self):
        return FACETS.split("function alt_facet_hub_links()", 1)[1].split("function alt_facet_hub_links_refresh", 1)[0]

    def test_it_uses_the_sitemap_set_so_no_noindex_page_is_linked(self):
        self.assertIn("alt_facet_sitemap_entries()", self.helper())

    def test_lists_are_alphabetical_and_carry_no_counts(self):
        body = self.helper()
        self.assertIn("strcasecmp($a['display'], $b['display'])", body)
        self.assertNotIn("events", body)
        block = TEMPLATE.split("alt_facet_hub_links()", 1)[1].split("</section>", 1)[0]
        self.assertNotIn("alt-browse-n", block)

    def test_the_hub_render_never_builds_the_list(self):
        # A cold cache used to run the per-country queries on the hottest page, unlocked.
        body = self.reader()
        self.assertNotIn("alt_facet_sitemap_entries", body)
        self.assertIn("get_option('alt_facet_hub_links_state'", body)
        self.assertIn("wp_schedule_single_event", body)

    def test_the_warm_up_is_locked_and_stores_the_last_good_list(self):
        body = self.helper()
        self.assertIn("alt_facet_hub_links_lock", body)
        self.assertIn("update_option('alt_facet_hub_links_state'", body)
        self.assertIn("add_action('alt_facet_hub_warm', 'alt_facet_hub_links_refresh')", body)

    def test_the_hub_renders_all_three_dimensions(self):
        for dim in ("industry", "country", "state"):
            self.assertIn("'%s' =>" % dim, TEMPLATE.split("alt_facet_hub_links()", 1)[1][:600])

    def test_the_facet_block_only_adds_pages_the_count_lists_do_not_link(self):
        # The count lists above it already link every page they know of; repeating
        # them doubled 110 links on the hub. A page they miss must still be linked.
        block = TEMPLATE.split("alt_facet_hub_links()", 1)[1].split("</section>", 1)[0]
        self.assertIn("$alt_linked[$alt_f['url']] = true", block)
        self.assertIn("empty($alt_linked[$alt_fl['url']])", block)


if __name__ == "__main__":
    unittest.main()
