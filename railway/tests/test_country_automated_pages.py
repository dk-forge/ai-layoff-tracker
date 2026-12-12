"""Exercise the existing country route and sitemap against synthetic rows."""

import json
import re
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin/ai-layoff-tracker"
PHP = r'''
define('ABSPATH', '/');
define('ALT_VERSION', 'fixture');
define('ALT_PLUGIN_DIR', getcwd() . '/');
define('MINUTE_IN_SECONDS', 60);
define('HOUR_IN_SECONDS', 3600);
function add_action(...$args) {}
function add_filter($name, $filter, ...$args) { $GLOBALS['filters'][$name][] = $filter; }
function add_query_arg($key, $value, $url) { return $url . '?' . urlencode($key) . '=' . urlencode($value); }
function home_url($path) { return 'https://tracker.example/blog' . $path; }
function esc_html($text) { return htmlspecialchars($text, ENT_QUOTES, 'UTF-8'); }
function esc_url($url) { return esc_html($url); }
function esc_url_raw($url) { return $url; }
function sanitize_text_field($text) { return strip_tags($text); }
function sanitize_key($text) { return strtolower($text); }
function sanitize_title($text) { return strtolower(str_replace(' ', '-', $text)); }
function wp_json_encode($value, $flags = 0) { return json_encode($value, $flags); }
function get_query_var($name) { return $GLOBALS['route'][$name] ?? ''; }
function get_option($name, $default) { return $default; }
function get_transient($key) { return $GLOBALS['cache'][$key] ?? false; }
function set_transient($key, $value, $ttl) { $GLOBALS['cache'][$key] = $value; }
function status_header($code) {}
function alt_sitemap_lastmod_by($dim) { return array(); }
function alt_sitemap_url_line($url, $date) { return '<url><loc>' . esc_url($url) . '</loc></url>'; }
function alt_render_page_header() {}
function alt_render_page_footer() {}
class WP_REST_Request {
    public $params;
    function set_query_params($params) { $this->params = $params; }
}
$rows = array();
foreach (array('Germany', 'France', 'Japan', 'Canada', 'Sweden', 'Norway') as $country) {
    for ($i = 1; $i <= ($country === 'Japan' ? 9 : 10); $i++) {
        $slug = sanitize_title($country);
        $jobs = array('Canada' => 50, 'Japan' => 0, 'France' => $i);
        $rows[$country][] = array(
            'company_name' => $country === 'Norway' ? 'A' : $country . ' Fixture Employer ' . $i,
            'job_count' => $jobs[$country] ?? (50 + $i),
            'layoff_date' => $country === 'Norway' ? '' : sprintf('2024-06-%02d', 30 - $i),
            'source_url' => $country === 'Sweden' && $i === 10 ? '' : "https://sources.example/$slug/$i",
            'source_name' => 'Fixture filing',
        );
    }
}
function alt_api_facets($request) {
    return array('countries' => array_keys($GLOBALS['rows']), 'industries' => array('Manufacturing'));
}
function alt_api_aggregate_compute($request) {
    $counts = array_map('count', $GLOBALS['rows']);
    if ($request->params['include'] === 'facet_counts') {
        return array('facet_counts' => array('country' => $counts, 'industry' => array('Manufacturing' => 10)));
    }
    return array('totals' => array('entries' => $counts[$request->params['country']]));
}
function alt_api_query_compute($request) {
    $params = $request->params;
    if ($params['sourced'] !== '1' || $params['exclude_supersets'] !== '1') {
        throw new RuntimeException('Unexpected country query scope');
    }
    return array('data' => $GLOBALS['rows'][$params['country']]);
}
require 'includes/company-directory.php';
require 'includes/breadcrumbs.php';
require 'includes/facet-pages.php';
if ($argv[1] === 'sitemap') {
    $route = array('alt_facet_sitemap' => '1');
    alt_facet_render_sitemap();
}
$route = array('alt_facet_dim' => 'country', 'alt_facet_slug' => $argv[1]);
ob_start();
alt_facet_breadcrumbs();
alt_facet_dataset_schema();
require 'templates/page-facet.php';
$html = ob_get_clean();
echo json_encode(array(
    'html' => $html,
    'core' => alt_facet_robots(array()),
    'yoast' => end($filters['wpseo_robots'])('index,follow'),
    'rank_math' => end($filters['rank_math/frontend/robots'])(array('index', 'follow')),
));
'''


def run_php(route):
    done = subprocess.run(
        ["php", "-d", "display_errors=stderr", "-r", PHP, "--", route],
        cwd=PLUGIN, capture_output=True, text=True,
    )
    if done.returncode or done.stderr:
        raise AssertionError(done.stderr or f"PHP exited with {done.returncode}")
    return done.stdout


class CountryAutomatedPagesTests(unittest.TestCase):
    def test_country_has_own_intro_sourced_list_links_and_dataset(self):
        germany = json.loads(run_php("germany"))
        france = json.loads(run_php("france"))
        for country, page, neighbour in (
            ("Germany", germany, "france"),
            ("France", france, "germany"),
        ):
            with self.subTest(country=country):
                html = page["html"]
                self.assertIn(f"<h1>Layoffs in {country}</h1>", html)
                intro = re.search(r'<p class="alt-facet-summary">([^<]+)</p>', html)[1]
                self.assertIn(f"{country} Fixture Employer 1", intro)
                self.assertIn(f"{country} Fixture Employer 2", intro)
                self.assertIn("51 jobs and" if country == "Germany" else "1 job and", intro)
                self.assertIn("2024-06-29", intro)
                self.assertIn(f'https://sources.example/{country.lower()}/1', html)
                self.assertNotIn(f'https://sources.example/{neighbour}/', html)
                self.assertIn('href="https://tracker.example/blog/ai-layoff-tracker/"', html)
                self.assertIn(f'href="https://tracker.example/blog/country-layoffs/{neighbour}/"', html)
                nodes = [json.loads(node) for node in re.findall(
                    r'<script type="application/ld\+json">([^<]+)</script>', html)]
                dataset = next(node for node in nodes if node["@type"] == "Dataset")
                self.assertEqual(dataset["spatialCoverage"], country)
                self.assertEqual(dataset["isPartOf"]["@id"],
                                 "https://tracker.example/blog/ai-layoff-tracker/#dataset")
                self.assertEqual(page["core"], [])
                self.assertEqual(page["yoast"], "index,follow")
                self.assertEqual(page["rank_math"], ["index", "follow"])

    def test_thin_countries_render_and_all_robots_paths_noindex_them(self):
        for slug in ("japan", "canada", "sweden", "norway"):
            with self.subTest(slug=slug):
                page = json.loads(run_php(slug))
                self.assertIn(f"<h1>Layoffs in {slug.title()}</h1>", page["html"])
                self.assertIn(f"https://sources.example/{slug}/1", page["html"])
                self.assertIn('"@type":"BreadcrumbList"', page["html"])
                self.assertNotIn('"@type":"Dataset"', page["html"])
                self.assertEqual(page["core"], {"noindex": True})
                self.assertEqual(page["yoast"], "noindex,follow")
                self.assertEqual(page["rank_math"], ["noindex", "follow"])
        japan = json.loads(run_php("japan"))["html"]
        intro = re.search(r'<p class="alt-facet-summary">([^<]+)</p>', japan)[1]
        self.assertIn("Japan Fixture Employer 1", intro)
        self.assertNotIn("0 jobs", intro)

    def test_country_sitemap_only_includes_qualified_pages(self):
        root = ET.fromstring(run_php("sitemap"))
        paths = {node.text for node in root.findall(".//{*}loc")}
        self.assertEqual(paths, {
            "https://tracker.example/blog/country-layoffs/france/",
            "https://tracker.example/blog/country-layoffs/germany/",
            "https://tracker.example/blog/industry-layoffs/manufacturing/",
        })
