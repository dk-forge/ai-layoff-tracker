"""Exercise the public scorecard route with synthetic WordPress data."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import unittest

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"

FIXTURE = r"""
define('ABSPATH', '/');
define('ALT_PLUGIN_DIR', $argv[1] . '/');
define('ALT_VERSION', 'fixture');
define('ARRAY_A', 'ARRAY_A');
define('MINUTE_IN_SECONDS', 60);
function add_action($hook, $callback) {
    if ($hook === 'rest_api_init') $callback();
}
function add_filter() {}
function register_rest_route($namespace, $path, $settings) {
    $GLOBALS['routes'][$namespace . $path] = $settings;
}
function alt_cold_compute_guard($key, $compute, $outer) { return $compute(); }
function alt_is_outer_rest_call($request) { return true; }
function get_transient($key) { return false; }
function set_transient($key, $value, $ttl) { $GLOBALS['cached'] = true; }
function get_option($key, $default) {
    return $key === 'alt_last_write' && $GLOBALS['mode'] !== 'empty' ? 1764633600 : $default;
}
function rest_ensure_response($data) { return new WP_REST_Response($data); }
class WP_REST_Request {}
class WP_REST_Response {
    public $data;
    function __construct($data) { $this->data = $data; }
    function header($name, $value) {}
}
class WP_Error {
    public $code;
    public $data;
    function __construct($code, $message, $data) { $this->code = $code; $this->data = $data; }
}
function is_wp_error($value) { return $value instanceof WP_Error; }
function home_url($path) { return 'https://tracker.example/blog' . $path; }
function alt_db_table() { return 'fixture_layoffs'; }
function alt_company_directory_table() { return 'fixture_directory'; }
function alt_company_directory_supported_events_sql() { return 'SELECT company_key, supported FROM fixture_events'; }
function alt_company_directory_indexable_floor() { return 2; }
function alt_company_directory_url($slug) { return home_url('/company/' . $slug . '/'); }
function alt_facet_catalogue() {
    return $GLOBALS['mode'] === 'empty' ? [] : [
        'country' => ['thin' => 'Thin', 'zero' => 'Zero', 'wide' => 'Wide', 'gated' => 'Gated'],
        'industry' => array_combine(range(1, 12), range(1, 12)),
        'state' => ['AA' => 'Alpha'],
    ];
}
function alt_facet_counts() {
    return [
        'country' => ['thin' => 3, 'wide' => 30, 'gated' => 30],
        'industry' => array_fill_keys(range(1, 12), 10),
        'state' => ['AA' => 30],
    ];
}
function alt_facet_indexable_floor() { return 10; }
function alt_facet_query_params($dim, $value) { return $value; }
function alt_facet_events($value) { return $value; }
function alt_facet_country_summary($display, $value) { return ['indexable' => $value !== 'gated']; }
function alt_facet_url($dim, $label) { return home_url('/' . $dim . '/' . strtolower($label) . '/'); }
function alt_sitemap_lastmod_by($column) { return $GLOBALS['mode'] === 'empty' ? [] : ['2025-11' => '2025-12-01']; }
class FixtureDB {
    public $last_error = '';
    function prepare($sql, ...$args) { return $sql; }
    function get_results($sql, $format) {
        if ($GLOBALS['mode'] === 'failure') {
            $this->last_error = 'fixture database failure';
            return null;
        }
        if ($GLOBALS['mode'] === 'empty') return [];
        if (str_contains($sql, 'fixture_directory')) return [
            ['canon_slug' => 'a', 'entries' => '40', 'approved' => '1'],
            ['canon_slug' => 'b', 'entries' => '50', 'approved' => '0'],
            ['canon_slug' => 'c', 'entries' => '1', 'approved' => '1'],
        ];
        if (str_contains($sql, 'fixture_layoffs')) return [
            ['month' => '2025-11', 'entries' => '50'],
            ['month' => '2025-10', 'entries' => '1'],
        ];
        throw new RuntimeException('Unexpected fixture query: ' . $sql);
    }
}
$mode = $argv[2];
$wpdb = new FixtureDB();
require ALT_PLUGIN_DIR . 'includes/report-seo.php';
require ALT_PLUGIN_DIR . 'includes/daily-scorecard.php';
$route = $routes['layoffs/v1/daily-scorecard'];
$result = $route['callback'](new WP_REST_Request());
echo json_encode([
    'methods' => $route['methods'],
    'public' => $route['permission_callback'] === '__return_true',
    'response' => $result->data,
    'cached' => isset($cached),
]);
"""


class DailyScorecard(unittest.TestCase):
    def run_route(self, mode):
        result = subprocess.run(
            ["php", "-r", FIXTURE, str(PLUGIN), mode],
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_public_feed_ranks_indexable_pages_and_counts_thin_pages(self):
        result = self.run_route("populated")
        self.assertEqual(result["methods"], "GET")
        self.assertTrue(result["public"])
        self.assertTrue(result["cached"])
        feed = result["response"]
        self.assertEqual(feed["newest_data_date"], "2025-12-02")
        self.assertEqual(feed["indexable_pages"], 16)
        now = datetime.now(timezone.utc)
        self.assertEqual(feed["pages_per_type"], {
            "company": 3, "country": 3, "state": 1, "industry": 12,
            "month": (now.year - 2023) * 12 + now.month,
        })
        pages = feed["top_pages_by_entries"]
        self.assertEqual(len(pages), 10)
        self.assertEqual(pages[:4], [
            {"type": "month", "url": "https://tracker.example/blog/ai-layoff-tracker/report/2025-11/", "entries": 50},
            {"type": "company", "url": "https://tracker.example/blog/company/a/", "entries": 40},
            {"type": "country", "url": "https://tracker.example/blog/country/wide/", "entries": 30},
            {"type": "state", "url": "https://tracker.example/blog/state/alpha/", "entries": 30},
        ])
        self.assertNotIn("/company/b/", json.dumps(pages))
        self.assertNotIn("/country/gated/", json.dumps(pages))

    def test_empty_data_has_no_date_or_indexable_pages(self):
        feed = self.run_route("empty")["response"]
        self.assertIsNone(feed["newest_data_date"])
        self.assertEqual(feed["indexable_pages"], 0)
        self.assertEqual(feed["top_pages_by_entries"], [])

    def test_database_failure_is_unavailable_and_not_cached(self):
        result = self.run_route("failure")
        self.assertEqual(result["response"], {"status": 503})
        self.assertFalse(result["cached"])

    def test_plugin_loads_scorecard_module(self):
        main = (PLUGIN / "ai-layoff-tracker.php").read_text(encoding="utf-8")
        expected = "    require_once ALT_PLUGIN_DIR . 'includes/daily-scorecard.php';"
        self.assertTrue(expected in main.splitlines(), "The plugin must load the scorecard module")
