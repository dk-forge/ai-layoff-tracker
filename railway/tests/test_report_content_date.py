"""Report page dates are honest: a bulk updated_at touch leaves a report's lastmod alone.

SEO and GEO thread, 2026-12-26: /layoff-reports-sitemap.xml dated 201 of 205 URLs 2026-12-25.
See includes/report-content-date.php. The month-date rule itself is the company rule, pinned in
test_company_content_date.py; this pins that the report code reads it and not updated_at.
"""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"


def _src(*parts):
    return PLUGIN.joinpath(*parts).read_text(encoding="utf-8")


class ReportDatesComeFromContentNotUpdatedAt(unittest.TestCase):
    def test_the_month_query_never_reads_updated_at(self):
        m = re.search(r"function alt_report_months_lastmod.*?\n\}", _src("includes", "report-content-date.php"), re.S)
        self.assertIsNotNone(m)
        self.assertNotIn("updated_at", m.group(0))

    def test_a_reclassification_of_announced_moves_the_signature(self):
        src = _src("includes", "report-content-date.php")
        self.assertIn("IFNULL(l.announced, 0)", src)
        self.assertIn("$r['asig']", src)

    def test_result_is_cached_across_requests_by_data_revision(self):
        src = _src("includes", "report-content-date.php")
        self.assertIn("get_transient($ckey)", src)
        self.assertIn("md5((string) get_option('alt_data_ver', 1))", src)
        self.assertIn("set_transient($ckey, $out", src)

    def test_a_failed_read_is_never_stored(self):
        src = _src("includes", "report-content-date.php")
        failed = src.index("$wpdb->last_error !== ''")
        stored = src.index("set_transient($ckey")
        self.assertLess(failed, stored)
        self.assertIn("return $memo = (function_exists('alt_sitemap_lastmod_by')", src[failed:stored])

    def test_sitemap_eligibility_and_schema_read_the_same_month_dates(self):
        seo = _src("includes", "report-seo.php")
        art = _src("includes", "report-article.php")
        self.assertEqual(seo.count("alt_report_months_lastmod()"), 2)
        self.assertIn("alt_report_months_lastmod()", art)
        for src in (seo, art):
            self.assertNotIn("alt_sitemap_lastmod_by('month')", src.replace(
                ": alt_sitemap_lastmod_by('month')", ""))

    def test_the_fallback_keeps_the_page_alive_when_the_new_include_is_missing(self):
        self.assertIn("function_exists('alt_report_months_lastmod')", _src("includes", "report-seo.php"))
        self.assertIn("is_readable(ALT_PLUGIN_DIR . 'includes/report-content-date.php')",
                      _src("ai-layoff-tracker.php"))

    def test_a_month_with_rows_keeps_a_key_even_without_a_date(self):
        src = _src("includes", "report-content-date.php")
        self.assertIn("$all[$k] = '';", src)
        self.assertIn("array_merge($all, $dates)", src)


if __name__ == "__main__":
    unittest.main()
