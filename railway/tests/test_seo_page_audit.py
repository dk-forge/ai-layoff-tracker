"""Offline regression fixtures for SEO metadata and crawl paths."""
import json
import re
import unittest

from test_seo_ctr_titles import MAIN, PLUGIN, REPORT, SEO, TRACKER, _fn, _php

REPORT_HOOKS = """
    define('ABSPATH', '/');
    function add_action(...$args) {}
    function add_filter($name, $cb, ...$args) { $GLOBALS['hooks'][$name] = $cb; }
    function home_url($path) { return 'https://example.test/blog'.$path; }
    function is_page() { return true; }
    function get_queried_object_id() { return 7; }
    function get_permalink($id) { return home_url('/ai-layoff-tracker/report/'); }
    function trailingslashit($url) { return rtrim($url,'/').'/'; }
    function sanitize_text_field($text) { return $text; }
    function wp_unslash($text) { return $text; }
    function alt_sitemap_lastmod_by($group) { return ['2025-08'=>'2025-09-01']; }
""" + f"require '{PLUGIN / 'includes/report-seo.php'}';"


class PageSeo(unittest.TestCase):
    def test_strict_metadata_boundaries(self):
        title, description = _php(
            "define('ALT_SEO_TITLES_TEST', 1);" + SEO
            + "echo json_encode([alt_seo_layoff_title(str_repeat('é', 160), '', 0, false, 0),"
            "alt_seo_layoff_description(str_repeat('é', 160), 0, 0, '', false, 0, 0)]);"
        )
        self.assertLess(len(title), 60)
        self.assertLess(len(description), 155)
        self.assertTrue(title.endswith(" layoffs"))
        self.assertIn("layoffs", description)

    def test_state_and_country_titles(self):
        facet = (PLUGIN / "includes/facet-pages.php").read_text()
        result = _php(
            "".join(_fn(facet, name) for name in (
                "alt_facet_article_countries", "alt_facet_phrase", "alt_facet_heading", "alt_facet_title",
            ))
            + """echo json_encode([
                alt_facet_title(['dim'=>'state','display'=>'North Carolina','warn'=>['notices'=>2,'year'=>2026]]),
                alt_facet_title(['dim'=>'country','display'=>'United States'])
            ]);"""
        )
        self.assertIn("WARN notices 2026", result[0])
        self.assertIn("Layoffs in the United States", result[1])
        for title in result:
            self.assertLess(len(title), 60, title)

    def test_facet_meta_has_no_totals_and_no_future_year(self):
        facet = (PLUGIN / "includes/facet-pages.php").read_text()
        result = _php(
            "".join(_fn(facet, name) for name in (
                "alt_facet_article_countries", "alt_facet_phrase", "alt_facet_heading", "alt_facet_title",
                "alt_facet_description", "alt_facet_clamp_today",
            ))
            + """$d = ['dim'=>'country','display'=>'United States','entries'=>52156,'jobs'=>7009418,
                'companies'=>31363,'ai_entries'=>30,'min_date'=>'2002-01-01',
                'max_date'=>alt_facet_clamp_today('2028-06-30')];
            $i = ['dim'=>'industry','display'=>'Technology','entries'=>5028,'jobs'=>2221764,'companies'=>2555,
                'ai_entries'=>3,'min_date'=>'2002-01-01','max_date'=>gmdate('Y-m-d'),'timeline'=>[]];
            echo json_encode([alt_facet_description($d), alt_facet_description($i), alt_facet_title($i), $d['max_date']]);"""
        )
        for text in result[:3]:
            self.assertNotRegex(text, r"\d{2,3},\d{3}", text)
        self.assertNotIn("2028", result[0])
        self.assertLessEqual(result[3], __import__("datetime").date.today().isoformat())
        self.assertIn("Technology layoffs", result[2])

    def test_report_head_has_description_and_leaves_canonical_to_wordpress(self):
        head = _php(
            """
            function alt_report_is_report_page() { return true; }
            function alt_report_period_identity() { return ['kind'=>'month','slug'=>'2025-09']; }
            function alt_report_canonical_url() { return 'https://example.test/2025-09/'; }
            function esc_attr($value) { return htmlspecialchars($value, ENT_QUOTES); }
            """
            + _fn((PLUGIN / "includes/seo-sitemap-meta.php").read_text(), "alt_seo_cap_description")
            + "".join(_fn(REPORT, name) for name in (
                "alt_report_period_label", "alt_report_seo_description", "alt_report_head_fallback",
            ))
            + "$_GET['scope'] = 'us'; ob_start(); alt_report_head_fallback();"
              "echo json_encode(ob_get_clean());"
        )
        self.assertIn('<meta name="description"', head)
        self.assertIn("US job cuts in September 2025", head)
        self.assertNotIn("canonical", head)

    def test_filtered_us_report_does_not_emit_worldwide_article(self):
        article = (PLUGIN / "includes/report-article.php").read_text()
        emitted = _php(
            """
            function alt_report_is_report_page() { return true; }
            function alt_report_period_identity() { return ['kind'=>'month','slug'=>'2025-09']; }
            function alt_report_period_label($id) { return 'September 2025'; }
            function alt_report_canonical_url() { return 'https://example.test/2025-09/'; }
            function alt_sitemap_lastmod_by($group) { return ['2025-09'=>'2025-09-30']; }
            function home_url($path) { return 'https://example.test'.$path; }
            function rest_url($path) { return 'https://example.test/wp-json/'.$path; }
            function wp_json_encode($value, $flags) { return json_encode($value, $flags); }
            """
            + _fn(REPORT, "alt_report_is_noindex")
            + _fn(article, "alt_report_article_node") + _fn(article, "alt_report_period_range")
            + _fn(article, "alt_report_dataset_node") + _fn(article, "alt_report_article_schema")
            + """ob_start(); alt_report_article_schema(); $world = ob_get_clean();
                 $_GET['scope'] = 'us'; ob_start(); alt_report_article_schema();
                 echo json_encode([$world, ob_get_clean()]);"""
        )
        self.assertIn("September 2025 Layoffs Report", emitted[0])
        self.assertEqual(emitted[1], "")

    def test_calendar_alone_cannot_make_an_empty_month_indexable(self):
        state = _php(
            _fn(REPORT, "alt_report_is_noindex")
            + """$months = ['2025-08'=>'2025-09-01'];
                 echo json_encode([
                     alt_report_is_noindex(['kind'=>'month','slug'=>'2025-08'], $months),
                     alt_report_is_noindex(['kind'=>'month','slug'=>'2025-09'], $months),
                     alt_report_is_noindex(['kind'=>'week','slug'=>'2025-W41'], $months),
                 ]);"""
        )
        self.assertEqual(state, [False, True, True])

    def test_core_canonical_matches_seo_plugins_for_the_report_alias(self):
        actual = _php(
            REPORT_HOOKS
            + """$alias = get_permalink(7);
                 $expected = $alias.gmdate('Y-m', strtotime('first day of previous month UTC')).'/';
                 echo json_encode([
                     $expected,
                     $hooks['get_canonical_url']($alias, (object)['ID'=>7]),
                     $hooks['wpseo_canonical']($alias),
                     $hooks['rank_math/frontend/canonical']($alias),
                     $hooks['get_canonical_url']('keep', (object)['ID'=>4]),
                 ]);"""
        )
        self.assertEqual(actual, [actual[0], actual[0], actual[0], actual[0], "keep"])

    def test_empty_month_robots_are_consistent_with_and_without_an_seo_plugin(self):
        state = _php(
            REPORT_HOOKS
            + """$_GET['period'] = '2025-09';
                 echo json_encode([
                     $hooks['wp_robots'](['index'=>true, 'nofollow'=>true]),
                     $hooks['wpseo_robots']('index, follow'),
                     $hooks['rank_math/frontend/robots'](['index'=>'index']),
                 ]);"""
        )
        self.assertEqual(state, [
            {"noindex": True, "follow": True},
            "noindex, follow",
            {"noindex": "noindex", "follow": "follow"},
        ])

    def test_world_month_without_data_emits_no_article(self):
        article = (PLUGIN / "includes/report-article.php").read_text()
        emitted = _php(
            """
            function alt_report_is_report_page() { return true; }
            function alt_report_period_identity() { return ['kind'=>'month','slug'=>'2025-09']; }
            function alt_sitemap_lastmod_by($group) { return ['2025-08'=>'2025-09-01']; }
            """
            + _fn(REPORT, "alt_report_is_noindex")
            + _fn(article, "alt_report_article_schema")
            + "ob_start(); alt_report_article_schema(); echo json_encode(ob_get_clean());"
        )
        self.assertEqual(emitted, "")

    def test_company_peer_links_use_the_canonical_bucket_and_skip_self(self):
        template = (PLUGIN / "templates/page-company-directory.php").read_text()
        start = template.index("<?php if (function_exists('alt_company_index_entries'))")
        end = template.index("<?php // Two-question FAQ", start)
        html = _php(
            """
            function alt_company_index_bucket($slug) { return substr($slug, 0, 1); }
            function alt_company_index_entries($bucket) {
                return array_map(function ($suffix) use ($bucket) {
                    $slug = $bucket.$suffix;
                    return ['slug'=>$slug, 'url'=>'https://example.test/'.$slug.'/', 'name'=>'Firm & '.$suffix];
                }, range(1, 5));
            }
            function esc_url($url) { return $url; }
            function esc_html($text) { return htmlspecialchars($text); }
            $alt_company = ['slug'=>'a1'];
            ob_start(); if (true) : ?>
            """
            + template[start:end] + "<?php echo json_encode(ob_get_clean());"
        )
        self.assertEqual(html.count("<a "), 3)
        self.assertNotIn("/a1/", html)
        self.assertNotIn("/a5/", html)
        self.assertIn('href="https://example.test/a2/">Firm &amp; 2</a>', html)

    def test_employer_links_render_even_without_facets(self):
        section = TRACKER[TRACKER.index("$alt_browse ="):TRACKER.index('<?php // "Key numbers')]
        html = _php(
            """
            function alt_facet_index() { return []; }
            function alt_company_index_counts() { return ['a'=>1]; }
            function alt_company_index_buckets() { return ['a']; }
            function alt_company_index_url($bucket = '') { return 'https://example.test/company-layoffs/'.$bucket; }
            function esc_html($text) { return htmlspecialchars($text); }
            function esc_url($url) { return $url; }
            ob_start();
            """
            + section + "<?php echo json_encode(ob_get_clean());"
        )
        self.assertIn('href="https://example.test/company-layoffs/a"', html)

    def test_hub_schema_does_not_promise_quotes_for_every_entry(self):
        html = _php(
            """
            function alt_page_needs_assets() { return true; }
            function is_page($slug = '') { return true; }
            function home_url($path) { return 'https://example.test/blog'.$path; }
            function admin_url($path) { return home_url('/wp-admin/'.$path); }
            function rest_url($path) { return home_url("/wp-json/".$path); }
            function get_queried_object_id() { return 7; }
            function get_permalink($id) { return home_url('/ai-layoff-tracker/'); }
            function trailingslashit($url) { return rtrim($url,'/').'/'; }
            function alt_data_date_modified() { return null; }
            function alt_faq_items() { return [['Test question', 'Test answer']]; }
            function esc_attr($value) { return htmlspecialchars($value, ENT_QUOTES); }
            function esc_url($value) { return esc_attr($value); }
            function wp_json_encode($value, $flags) { return json_encode($value, $flags); }
            function apply_filters($hook, $value) { return $value; }
            """
            + "".join(_fn(MAIN, name) for name in (
                "alt_seo_head", "alt_tracker_title_text", "alt_tracker_seo_title_text", "alt_tracker_meta_description",
            ))
            + "ob_start(); alt_seo_head(); echo json_encode(ob_get_clean());"
        )
        dataset, faq = map(json.loads, re.findall(r'<script type="application/ld\+json">(.*?)</script>', html))
        self.assertEqual(dataset["url"], "https://example.test/blog/ai-layoff-tracker/")
        self.assertEqual(dataset["spatialCoverage"], {"@type": "Place", "name": "Worldwide"})
        self.assertEqual(dataset["includedInDataCatalog"], {
            "@type": "DataCatalog", "@id": "https://example.test/blog/#tracker-catalog",
            "name": "Ask The Recruiter trackers",
        })
        self.assertIn({"@type": "DataDownload", "encodingFormat": "application/json",
                       "contentUrl": "https://example.test/blog/wp-json/layoffs/v1/query"}, dataset["distribution"])
        self.assertNotIn("the exact quote and a link to the source behind every entry", dataset["description"])
        self.assertIn("source links", dataset["description"])
        self.assertEqual(faq["mainEntity"][0]["acceptedAnswer"]["text"], "Test answer")
        self.assertIn('<meta name="description" content="Verified ', html)
