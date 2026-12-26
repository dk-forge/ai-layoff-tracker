"""Facet page dates are honest: a bulk updated_at touch leaves a country, state or industry page's date alone.

SEO and GEO thread, 2026-12-26: /layoff-facets-sitemap.xml dated 67 of 110 URLs 2026-12-25. The company rule
(alt_company_content_dates_apply) is pinned in test_company_content_date.py; this pins that the facet code
reads it for the sitemap, the visible line and the schema, and that the read is cached and failure-safe.
"""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"


def _src(*parts):
    return PLUGIN.joinpath(*parts).read_text(encoding="utf-8")


class FacetDatesComeFromContentNotUpdatedAt(unittest.TestCase):
    def test_the_group_query_never_reads_updated_at(self):
        m = re.search(r"function alt_facet_content_dates_all.*?\n\}", _src("includes", "facet-content-date.php"), re.S)
        self.assertIsNotNone(m)
        self.assertNotIn("updated_at", m.group(0))

    def test_columns_are_a_fixed_list(self):
        src = _src("includes", "facet-content-date.php")
        self.assertIn("array('country' => 'country', 'state' => 'state', 'industry' => 'industry')", src)

    def test_announced_is_part_of_the_signature(self):
        src = _src("includes", "facet-content-date.php")
        self.assertIn("IFNULL(l.announced, 0)", src)
        self.assertIn("$r['asig']", src)

    def test_sitemap_page_and_schema_read_the_same_function(self):
        self.assertIn("alt_facet_content_date($entry['dim'], $entry['value'])", _src("includes", "facet-pages.php"))
        self.assertIn("alt_facet_content_date($data['dim'], $data['value'])", _src("includes", "facet-pages.php"))
        self.assertIn("alt_facet_content_date($alt_f['dim'], $alt_f['value'])", _src("templates", "page-facet.php"))

    def test_cached_by_revision_and_a_failed_read_is_never_stored(self):
        src = _src("includes", "facet-content-date.php")
        self.assertIn("md5((string) get_option('alt_data_ver', 1))", src)
        failed = src.index("$wpdb->last_error !== ''")
        stored = src.index("set_transient($ckey")
        self.assertLess(failed, stored)

    def test_the_company_sitemap_scan_is_cached_by_revision(self):
        src = _src("includes", "company-content-date.php")
        self.assertIn("alt_company_content_dates_' . md5((string) get_option('alt_data_ver', 1))", src)
        self.assertIn("if ($ckey !== '' && $dates) set_transient($ckey, $dates", src)

    def test_signature_uses_the_pages_sourced_population_and_retained_sources(self):
        src = _src("includes", "facet-content-date.php")
        self.assertIn("alt_e.canonical_layoff_id = l.id", src)
        self.assertIn("alt_r.source_url <> ''", src)
        self.assertIn("SUM(CRC32(r.source_url))", src)
        self.assertIn("$by[(string) $r['k']]", src)

    def test_any_failed_read_voids_the_answer_in_both_scans(self):
        facet = _src("includes", "facet-content-date.php")
        self.assertEqual(facet.count("$wpdb->last_error !== ''"), 2)
        company = _src("includes", "company-content-date.php")
        body = company[company.index("function alt_company_content_signatures"):company.index("function alt_company_content_dates(")]
        self.assertEqual(body.count("$wpdb->last_error !== ''"), 3)
        self.assertNotIn("?: array()", body)

    def test_a_changed_signature_format_uses_a_new_state_key(self):
        src = _src("includes", "facet-content-date.php")
        self.assertIn("get_option('alt_facet_content_state_v2')", src)
        self.assertIn("update_option('alt_facet_content_state_v2'", src)
        self.assertNotIn("'alt_facet_content_state')", src)

    def test_include_is_required_guarded(self):
        main = _src("ai-layoff-tracker.php")
        self.assertIn("is_readable(ALT_PLUGIN_DIR . 'includes/facet-content-date.php')", main)


if __name__ == "__main__":
    unittest.main()
