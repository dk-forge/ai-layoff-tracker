"""Offline behavior checks for sitemap index hooks and lastmod sources."""
import json
import sqlite3
import unittest
from xml.etree import ElementTree as ET

from test_seo_sitemap_meta import PLUGIN, REPORT, _fn, _meta, _php, _report_fns

NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
BLOG = "https://example.org/blog"
INCLUDES = PLUGIN / "includes"


class SitemapIndexing(unittest.TestCase):
    def test_wordpress_robots_advertises_index_once_on_public_site(self):
        result = _php(_meta() + """
            class WPSEO_Options { static function get($name) { return true; } }
            $base = "User-agent: *\r\nDisallow: /blog/wp-admin/\r\n";
            $public = alt_sitemap_robots_txt($base, true);
            echo json_encode([$public, alt_sitemap_robots_txt($public, true),
                              alt_sitemap_robots_txt($base, false)]);
        """)
        public, again, private = json.loads(result)
        self.assertIn(f"Sitemap: {BLOG}/sitemap_index.xml", public)
        self.assertEqual(public, again)
        self.assertIn("Disallow: /blog/wp-admin/", public)
        self.assertNotIn("Sitemap:", private)

    def test_both_seo_indexes_reference_all_six_children(self):
        modules = ["company-directory", "facet-pages", "report-seo",
                   "digest-archive", "digest-public-archive", "public-logs"]
        result = _php("""
            function alt_company_directory_indexable_urls() { return []; }
            function alt_company_index_url() { return home_url('/company-layoffs/'); }
            function alt_company_directory_sitemap_url() { return home_url('/company-layoffs-sitemap.xml'); }
            function alt_facet_sitemap_url() { return home_url('/layoff-facets-sitemap.xml'); }
            function alt_report_sitemap_url() { return home_url('/layoff-reports-sitemap.xml'); }
            function alt_edition_sitemap_url() { return home_url('/layoff-editions-sitemap.xml'); }
            function alt_facet_index() { return [['url' => '/fake/', 'dim' => 'industry', 'value' => 'x', 'display' => 'X']]; }
            function alt_editions_table_present() { return false; }
        """ + "".join(_fn(INCLUDES / (module + ".php"), name) for module, name in [
            ("company-directory", "alt_company_directory_sitemap_index_entry"),
            ("facet-pages", "alt_facet_sitemap_entries"),
            ("facet-pages", "alt_facet_sitemap_index_entry"),
            ("report-seo", "alt_report_sitemap_index_entry"),
            ("digest-archive", "alt_edition_sitemap_index_entry"),
            ("digest-public-archive", "alt_digest_pub_sitemap_index_entry"),
            ("public-logs", "alt_public_logs_sitemap_index_entry"),
        ]) + f"""
            $xml = '<sitemapindex xmlns="{NS[1:-1]}">';
            foreach (['alt_company_directory_sitemap_index_entry', 'alt_facet_sitemap_index_entry',
                      'alt_report_sitemap_index_entry', 'alt_edition_sitemap_index_entry',
                      'alt_digest_pub_sitemap_index_entry', 'alt_public_logs_sitemap_index_entry'] as $callback) {{
                $xml = $callback($xml);
            }}
            echo $xml . '</sitemapindex>';
        """)
        urls = [elem.text.removeprefix(BLOG + "/")
                for elem in ET.fromstring(result).iter(NS + "loc")]
        self.assertCountEqual(urls, [
            "company-layoffs-sitemap.xml", "layoff-facets-sitemap.xml",
            "layoff-reports-sitemap.xml", "layoff-editions-sitemap.xml",
            "layoff-digest-sitemap.xml", "layoff-logs-sitemap.xml",
        ])
        for module in modules:
            src = (INCLUDES / (module + ".php")).read_text()
            for hook in ("wpseo_sitemap_index", "rank_math/sitemap/index"):
                self.assertIn(f"add_filter('{hook}'", src, module)

    def test_report_sitemap_and_robots_agree_on_supported_periods(self):
        result = _php(_meta() + _report_fns() + "".join(_fn(REPORT, name) for name in [
            "alt_report_is_noindex", "alt_report_indexable_urls",
        ]) + """
            $ym = gmdate('Y-m');
            $quarter = gmdate('Y') . '-Q' . ceil((int) gmdate('n') / 3);
            $months = ['2022-01'=>'', $ym=>gmdate('Y-m-d')];
            echo json_encode([
                alt_report_indexable_urls($months), $quarter, $ym,
                alt_report_is_noindex(['kind'=>'quarter','slug'=>'2022-Q2'], $months),
                alt_report_is_noindex(['kind'=>'year','slug'=>'2023'], $months),
            ]);
        """)
        urls, quarter, current, empty_quarter, empty_year = json.loads(result)
        prefix = BLOG + "/ai-layoff-tracker/report/"
        self.assertCountEqual(urls, [prefix + slug + "/" for slug in (
            "archive", "2022", "2022-Q1", "2022-01", current[:4], quarter, current,
        )])
        self.assertTrue(empty_quarter)
        self.assertTrue(empty_year)

    def test_report_alias_leaves_native_page_sitemap(self):
        result = _php(_fn(REPORT, "alt_report_native_sitemap_entry") + """
            echo json_encode([
                alt_report_native_sitemap_entry(['loc'=>home_url('/ai-layoff-tracker/report/')]),
                alt_report_native_sitemap_entry(['loc'=>home_url('/ai-layoff-tracker/sources/')]),
            ]);
        """)
        alias, other = json.loads(result)
        self.assertFalse(alias)
        self.assertEqual(other["loc"], BLOG + "/ai-layoff-tracker/sources/")

    def test_lastmod_rejects_impossible_calendar_date(self):
        out = _php(_meta() + """
            echo alt_sitemap_url_line(home_url('/a/'), '2025-02-31');
        """)
        self.assertNotIn("<lastmod>", out)

    def test_log_sitemap_uses_newest_valid_date_in_each_log(self):
        path = INCLUDES / "public-logs.php"
        out = _php(_meta() + f"require '{path}';" + """
            echo alt_public_logs_sitemap_xml(
                [['date'=>'2025-03-19'], ['date'=>'2025-03-31'], ['date'=>'2025-04-31']],
                [['date'=>'2025-02-11']]);
        """)
        self.assertEqual([entry.findtext(NS + "lastmod") for entry in ET.fromstring(out)],
                         ["2025-03-31", "2025-02-11"])

    def test_row_lastmod_uses_write_date_before_effective_date(self):
        expression = _php(_meta() + "echo alt_sitemap_entry_date_sql();")
        with sqlite3.connect(":memory:") as db:
            db.create_function("UTC_DATE", 0, lambda: "2026-03-20")
            db.create_function("LEAST", 2, lambda *dates: min(dates) if None not in dates else None)
            result = db.execute(f"""
                WITH l(updated_at, announcement_date, layoff_date) AS
                (VALUES ('2026-03-04 15:00:00', '2026-02-25', '2026-05-01'),
                        (NULL, '2026-02-25', '2026-05-01'),
                        (NULL, NULL, '2026-05-01'))
                SELECT {expression} FROM l
            """).fetchall()
        self.assertEqual(result, [("2026-03-04",), ("2026-02-25",), (None,)])

    def test_tracker_hub_uses_newer_of_data_write_and_page_edit(self):
        out = _php(_meta() + """
            function alt_data_date_modified() { return '2026-02-07'; }
            $loc = home_url('/ai-layoff-tracker/');
            echo json_encode([
                alt_tracker_sitemap_entry(['loc'=>$loc, 'mod'=>'2026-02-01T10:00:00+00:00']),
                alt_tracker_sitemap_entry(['loc'=>$loc, 'mod'=>'2026-02-10T10:00:00+00:00']),
                alt_tracker_sitemap_entry(['loc'=>home_url('/ai-layoff-tracker/sources/')]),
            ]);
        """)
        updated, later_edit, unrelated = json.loads(out)
        self.assertEqual(updated["mod"], "2026-02-07")
        self.assertEqual(later_edit["mod"], "2026-02-10T10:00:00+00:00")
        self.assertNotIn("mod", unrelated)

    def test_editions_hub_changes_when_a_noindex_daily_edition_is_added(self):
        path = INCLUDES / "digest-archive.php"
        out = _php(_meta() + """
            function alt_edition_index_url() { return home_url('/ai-layoff-tracker/editions/'); }
            function alt_edition_url($freq, $slug) { return home_url('/ai-layoff-tracker/editions/' . $freq . '/' . $slug . '/'); }
            function alt_edition_indexable($freq) { return $freq === 'weekly'; }
            function alt_edition_all() { return [
                ['freq'=>'weekly', 'slug'=>'2025-W42', 'published_at'=>'2025-10-19',
                 'corrections'=>[['at'=>'2025-10-21']]],
                ['freq'=>'daily', 'slug'=>'2025-10-22', 'published_at'=>'2025-10-22'],
            ]; }
        """ + _fn(path, "alt_edition_sitemap_lastmods") + _fn(path, "alt_edition_correction_lastmod")
            + "echo json_encode(alt_edition_sitemap_lastmods());")
        hub = BLOG + "/ai-layoff-tracker/editions/"
        self.assertEqual(json.loads(out), {hub: "2025-10-22", hub + "weekly/2025-W42/": "2025-10-21"})

    def test_digest_hub_lastmod_accounts_for_an_older_edition_replacement(self):
        path = INCLUDES / "digest-public-archive.php"
        out = _php(_meta() + f"require '{path}';" + """
            echo alt_digest_pub_sitemap_xml([
                ['edition_date'=>'2025-11-18', 'kind'=>'daily', 'has_layoff_section'=>'1', 'saved_at'=>'2025-11-18 00:00:00'],
                ['edition_date'=>'2025-11-17', 'kind'=>'daily', 'has_layoff_section'=>'0', 'saved_at'=>'2025-11-20 00:00:00'],
            ], ['daily/2025-11-18'=>'2025-11-25', 'daily/2025-11-17'=>'2025-11-30']);
        """)
        dates = {entry.findtext(NS + "loc"): entry.findtext(NS + "lastmod")
                 for entry in ET.fromstring(out)}
        self.assertEqual(dates, {
            BLOG + "/ai-layoff-tracker/digest/": "2025-11-20",
            BLOG + "/ai-layoff-tracker/digest/2025-11-18/": "2025-11-25",
            BLOG + "/ai-layoff-tracker/digest/2025-11-17/": "2025-11-20",
        })
