"""Industry-in-place pages (/industry-layoffs/{industry}/in/{place}/), run against synthetic rows.

Pins the publication rules: a page exists only for a cell with at least the
floor of source-linked events, a thin cell is a 404 and is in no sitemap or
link, a state and a country both resolve, the intro and sources come from the
visible entries, and no page ranks places against each other.
"""

import json
import os
import re
import subprocess
import unittest
from datetime import datetime, timezone
from pathlib import Path


PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin/ai-layoff-tracker"
MODULE = (PLUGIN / "includes/facet-combo-pages.php").read_text()
TEMPLATE = (PLUGIN / "templates/page-facet-combo.php").read_text()
BOOTSTRAP = (PLUGIN / "ai-layoff-tracker.php").read_text()
DB_PHP = (PLUGIN / "includes/db.php").read_text()

PHP = r'''
define('ABSPATH', '/');
define('ALT_VERSION', 'fixture');
define('ALT_PLUGIN_DIR', getcwd() . '/');
define('MINUTE_IN_SECONDS', 60);
define('HOUR_IN_SECONDS', 3600);
function add_action(...$args) {}
function add_filter($name, $filter, ...$args) { $GLOBALS['filters'][$name][] = $filter; }
function add_rewrite_rule(...$args) {}
function add_query_arg($key, $value = null, $url = null) {
    if (is_array($key)) return $value . '?' . http_build_query($key);
    return $url . '?' . urlencode($key) . '=' . urlencode($value);
}
function home_url($path) { return 'https://tracker.example/blog' . $path; }
function esc_html($text) { return htmlspecialchars($text, ENT_QUOTES, 'UTF-8'); }
function esc_attr($text) { return esc_html($text); }
function esc_url($url) { return esc_html($url); }
function esc_url_raw($url) { return $url; }
function sanitize_text_field($text) { return strip_tags($text); }
function sanitize_key($text) { return strtolower($text); }
function sanitize_title($text) { return trim(preg_replace('/[^a-z0-9]+/', '-', strtolower($text)), '-'); }
function wp_json_encode($value, $flags = 0) { return json_encode($value, $flags); }
function get_query_var($name) { return $GLOBALS['route'][$name] ?? ''; }
function get_option($name, $default = false) { return array_key_exists($name, $GLOBALS['opts']) ? $GLOBALS['opts'][$name] : $default; }
function update_option($name, $value, $autoload = null) { $GLOBALS['opts'][$name] = $value; return true; }
$GLOBALS['opts'] = array();
function get_transient($key) { return $GLOBALS['cache'][$key] ?? false; }
function set_transient($key, $value, $ttl) { $GLOBALS['cache'][$key] = $value; }
function status_header($code) {}
function alt_sitemap_url_line($url, $date) { return '<url><loc>' . esc_url($url) . '</loc></url>'; }
function alt_sitemap_lastmod_by($dim) { return array(); }
function alt_seo_cap_description($t, $n = 155) { return $t; }
function alt_render_page_header() {}
function alt_render_page_footer() {}
function alt_us_state_names() { return array('CA' => 'California', 'TX' => 'Texas'); }
class WP_REST_Request {
    public $params;
    function set_query_params($params) { $this->params = $params; }
}
function make_rows($industry, $place, $n, $same = false) {
    $year = (int) gmdate('Y') - (int) getenv('ROWS_YEARS_AGO');
    $rows = array();
    for ($i = 1; $i <= $n; $i++) {
        $slug = sanitize_title($industry . $place);
        $rows[] = array(
            'company_name' => $same ? 'Same Employer' : $industry . ' ' . $place . ' Employer ' . $i,
            'job_count' => $same ? 100 : 100 + $i,
            'company_name_override' => null,
            'layoff_date' => sprintf('%d-06-%02d', $year, 28 - ($i % 27)),
            'source_url' => "https://sources.example/$slug/$i",
            'source_name' => 'Fixture filing',
        );
    }
    return $rows;
}
$GLOBALS['cells'] = array(
    'Technology|CA' => make_rows('Technology', 'CA', 26),
    'Technology|Germany' => make_rows('Technology', 'Germany', 30),
    'Healthcare & Pharma|CA' => make_rows('Healthcare', 'CA', 24),
    'Technology|TX' => make_rows('Technology', 'TX', 26, true),
);
function alt_api_facets($request) {
    return array('countries' => array('Germany', 'Japan', 'Multiple countries'), 'states' => array('CA', 'TX'),
                 'industries' => array('Technology', 'Healthcare & Pharma'));
}
function cell_key($p) {
    $place = $p['state'] ?? $p['country'] ?? null;
    return ($p['industry'] ?? '') . '|' . $place;
}
$GLOBALS['agg_calls'] = 0;
function alt_api_aggregate_compute($request) {
    $p = $request->params;
    if (($p['include'] ?? '') !== 'facet_counts') $GLOBALS['agg_calls']++;
    if (($p['include'] ?? '') === 'facet_counts') {
        $state = array(); $country = array();
        foreach ($GLOBALS['cells'] as $k => $rows) {
            $parts = explode('|', $k);
            if (in_array($parts[1], array('CA', 'TX'), true)) $state[$k] = count($rows); else $country[$k] = count($rows);
        }
        return array('facet_counts' => array('country' => array('Germany' => 30), 'state' => array('CA' => 50), 'industry' => array()),
                     'combo_counts' => array('industry_state' => $state, 'industry_country' => $country));
    }
    $rows = $GLOBALS['cells'][cell_key($p)] ?? array();
    $year = (int) gmdate('Y') - (int) getenv('ROWS_YEARS_AGO');
    return array('totals' => array('entries' => count($rows), 'jobs' => 5000, 'companies' => count($rows),
                                   'ai_entries' => 0, 'min_date' => '2019-01-01', 'max_date' => $year . '-06-28'),
                 'repeat_companies' => array(), 'series' => array());
}
function alt_api_query_compute($request) {
    $p = $request->params;
    if (($p['sourced'] ?? '') !== '1' || ($p['exclude_supersets'] ?? '') !== '1') {
        throw new RuntimeException('Unexpected combo query scope');
    }
    return array('data' => $GLOBALS['cells'][cell_key($p)] ?? array());
}
require 'includes/company-directory.php';
require 'includes/breadcrumbs.php';
require 'includes/facet-pages.php';
require 'includes/facet-combo-pages.php';
$mode = $argv[1];
if ($mode === 'sitemap') {
    $route = array('alt_combo_sitemap' => '1');
    alt_facet_combo_render_sitemap();
}
if ($mode === 'gaps') {
    echo json_encode(array_map(function ($c) { return $c['industry'] . '|' . $c['place']; }, alt_facet_combo_gaps()));
    exit;
}
if ($mode === 'budget') {
    $GLOBALS['alt_combo_budget'] = 0;
    $sizes = array();
    for ($i = 0; $i < 4; $i++) { $sizes[] = count(alt_facet_combo_published(true)); }
    echo json_encode($sizes);
    exit;
}
if ($mode === 'stale') {
    alt_facet_combo_published(true);
    $before = count(alt_facet_combo_published(false));
    $GLOBALS['opts']['alt_data_ver'] = 2;
    echo json_encode(array('before' => $before, 'after_expiry' => count(alt_facet_combo_published(false))));
    exit;
}
if ($mode === 'aggcalls') {
    $route = array('alt_combo_ind' => $argv[2], 'alt_combo_place' => $argv[3]);
    alt_facet_combo_current();
    echo json_encode(array('aggregates' => $GLOBALS['agg_calls']));
    exit;
}
if ($mode === 'links') {
    alt_facet_combo_published(true);
    echo alt_facet_combo_links_html($argv[2], $argv[3], $argv[4]);
    exit;
}
alt_facet_combo_published(true);
$route = array('alt_combo_ind' => $argv[2], 'alt_combo_place' => $argv[3]);
if (!alt_facet_combo_current()) { echo json_encode(array('missing' => true)); exit; }
ob_start();
alt_facet_combo_breadcrumbs();
alt_facet_combo_dataset_schema();
require 'templates/page-facet-combo.php';
$html = ob_get_clean();
$d = alt_facet_combo_current();
echo json_encode(array('html' => $html, 'title' => alt_facet_combo_title($d), 'desc' => alt_facet_combo_description($d),
                       'core' => alt_facet_combo_robots(array()), 'indexable' => $d['indexable']));
'''


def run_php(*args, rows_years_ago=0):
    done = subprocess.run(
        ["php", "-d", "display_errors=stderr", "-r", PHP, "--", *args],
        cwd=PLUGIN, capture_output=True, text=True,
        env=dict(os.environ, ROWS_YEARS_AGO=str(rows_years_ago)),
    )
    if done.returncode or done.stderr:
        raise AssertionError(done.stderr or f"PHP exited with {done.returncode}")
    return done.stdout


class ComboPagesExecution(unittest.TestCase):
    def test_state_page_has_own_intro_sources_links_and_dataset(self):
        page = json.loads(run_php("page", "technology", "california"))
        html = page["html"]
        self.assertIn("<h1>Technology layoffs in California</h1>", html)
        intro = re.search(r'<p class="alt-facet-summary">([^<]+)', html)[1]
        self.assertIn("26 source-linked entries", intro)
        self.assertIn("for the Technology sector in California", intro)
        self.assertIn("https://sources.example/technologyca/1", html)
        self.assertNotIn("sources.example/technologygermany", html)
        self.assertIn('href="https://tracker.example/blog/industry-layoffs/technology/"', html)
        self.assertIn('href="https://tracker.example/blog/state-layoffs/california/"', html)
        nodes = [json.loads(n) for n in re.findall(r'<script type="application/ld\+json">([^<]+)</script>', html)]
        dataset = next(n for n in nodes if n["@type"] == "Dataset")
        self.assertEqual(dataset["spatialCoverage"], "California, United States")
        self.assertEqual(page["core"], [])
        self.assertTrue(page["indexable"])
        year = datetime.now(timezone.utc).year
        self.assertEqual(page["title"], f"Technology layoffs in California {year}: dates and sources")

    def test_title_of_a_cell_with_nothing_this_year_names_its_latest_year(self):
        page = json.loads(run_php("page", "technology", "california", rows_years_ago=1))
        year = datetime.now(timezone.utc).year - 1
        self.assertEqual(page["title"], f"Technology layoffs in California: {year} and history")

    def test_country_page_resolves_and_links_the_state_sibling(self):
        page = json.loads(run_php("page", "technology", "germany"))
        self.assertIn("<h1>Technology layoffs in Germany</h1>", page["html"])
        self.assertIn('href="https://tracker.example/blog/industry-layoffs/technology/in/california/"', page["html"])
        self.assertIn("Entries whose country is stated as several countries", page["html"])

    def test_cell_below_the_floor_is_no_page(self):
        self.assertEqual(json.loads(run_php("page", "healthcare-pharma", "california")), {"missing": True})

    def test_unknown_industry_or_place_is_no_page(self):
        self.assertEqual(json.loads(run_php("page", "mining", "california")), {"missing": True})
        self.assertEqual(json.loads(run_php("page", "technology", "atlantis")), {"missing": True})

    def test_sitemap_lists_only_cells_at_or_above_the_floor(self):
        xml = run_php("sitemap")
        self.assertIn("/industry-layoffs/technology/in/california/", xml)
        self.assertIn("/industry-layoffs/technology/in/germany/", xml)
        self.assertNotIn("healthcare", xml)

    def test_cell_at_the_floor_with_a_thin_intro_is_noindex_and_not_in_sitemap(self):
        page = json.loads(run_php("page", "technology", "texas"))
        self.assertFalse(page["indexable"])
        self.assertEqual(page["core"], {"noindex": True})
        self.assertNotIn("/in/texas/", run_php("sitemap"))
        self.assertNotIn("in/texas", run_php("links", "industry", "Technology", "Technology"))

    def test_below_floor_url_costs_no_aggregate(self):
        self.assertEqual(json.loads(run_php("aggcalls", "healthcare-pharma", "california")), {"aggregates": 0})
        self.assertEqual(json.loads(run_php("aggcalls", "technology", "california")), {"aggregates": 1})

    def test_below_floor_cells_are_listed_for_editors_not_published(self):
        gaps = json.loads(run_php("gaps"))
        self.assertEqual(gaps, ["Healthcare & Pharma|CA"])

    def test_hub_links_only_point_at_published_cells(self):
        html = run_php("links", "industry", "Technology", "Technology")
        self.assertIn("Technology layoffs by place", html)
        self.assertIn("/industry-layoffs/technology/in/california/", html)
        self.assertEqual(run_php("links", "state", "CA", "California").count("<li>"), 1)
        self.assertEqual(run_php("links", "industry", "Healthcare & Pharma", "Healthcare & Pharma"), "")


    def test_link_lists_are_alphabetical_and_carry_no_counts(self):
        html = run_php("links", "industry", "Technology", "Technology")
        self.assertLess(html.index("California"), html.index("Germany"))
        self.assertNotIn("entries", html)
        page = json.loads(run_php("page", "technology", "california"))["html"]
        self.assertNotIn("alt-facet-links-val", page)


class ComboPagesRefresh(unittest.TestCase):
    def test_build_is_time_budgeted_and_finishes_over_several_runs(self):
        sizes = json.loads(run_php("budget"))
        self.assertEqual(sizes, sorted(sizes))
        self.assertLess(sizes[0], sizes[-1], "a zero budget must build one cell per run, not everything")
        self.assertEqual(sizes[-1], 2)

    def test_expired_flags_keep_serving_the_old_links(self):
        got = json.loads(run_php("stale"))
        self.assertEqual(got["before"], 2)
        self.assertEqual(got["after_expiry"], 2)


class ComboPagesGuards(unittest.TestCase):
    def test_floor_is_one_number_and_is_the_count_gate(self):
        self.assertEqual(len(re.findall(r"function alt_facet_combo_floor\(\) \{ return 25; \}", MODULE)), 1)
        self.assertIn("if ($entries < alt_facet_combo_floor()) return null;", MODULE)

    def test_module_is_loaded_and_counts_are_opt_in(self):
        self.assertIn("require_once ALT_PLUGIN_DIR . 'includes/facet-combo-pages.php';", BOOTSTRAP)
        self.assertIn("'combo_counts'   => $combo_counts,", DB_PHP)
        self.assertIn("$combo_counts = array('industry_state' => array(), 'industry_country' => array());", DB_PHP)

    def test_no_ranking_language_on_the_page(self):
        text = (MODULE + TEMPLATE).lower()
        for word in ("most affected", "worst", "top 10", "ranked", "highest"):
            self.assertNotIn(word, text)

    def test_page_says_what_it_counts(self):
        self.assertIn("not a complete count of layoffs", TEMPLATE)

    def test_wording_never_says_blamed(self):
        self.assertNotIn("blamed", (MODULE + TEMPLATE).lower())


if __name__ == "__main__":
    unittest.main()
