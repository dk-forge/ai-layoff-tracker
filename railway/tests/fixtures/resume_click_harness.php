<?php
/**
 * Test harness for includes/resume-click.php (todo#2983 click counter):
 * WordPress stubs plus a SQLite $wpdb on a FILE, driving the REAL functions.
 * Same shape as fixtures/claps_harness.php.
 *
 *   argv[1]  absolute path to the plugin's includes/ directory
 *   argv[2]  absolute path to the SQLite file
 *   argv[3]  mode, see the switch at the bottom
 *   argv[4]  JSON object of mode arguments
 *
 * Every mode prints one JSON object.
 */

error_reporting(E_ALL & ~E_DEPRECATED);

define('ABSPATH', '/tmp/');
define('MINUTE_IN_SECONDS', 60);
define('HOUR_IN_SECONDS', 3600);
define('DAY_IN_SECONDS', 86400);
define('OBJECT', 'OBJECT');
define('ARRAY_A', 'ARRAY_A');

$GLOBALS['__transients'] = array();
$GLOBALS['__routes'] = array();

function add_action(...$a) {}
function add_filter(...$a) {}
function register_rest_route($ns, $route, $args) { $GLOBALS['__routes'][] = array($ns, $route, $args); }
function esc_html($s) { return htmlspecialchars((string) $s, ENT_QUOTES); }
function esc_attr($s) { return htmlspecialchars((string) $s, ENT_QUOTES); }
function esc_url($s) { return htmlspecialchars((string) $s, ENT_QUOTES); }
function esc_url_raw($s) { return (string) $s; }
function apply_filters($tag, $value) { return $value; }
function get_option($k, $d = false) { return $d; }
function wp_http_validate_url($u) { return filter_var($u, FILTER_VALIDATE_URL) ? $u : false; }
function home_url($p = '') { return 'https://asktherecruiter.com/blog' . $p; }
function rest_url($path = '') { return 'https://asktherecruiter.com/blog/wp-json/' . ltrim($path, '/'); }
function add_query_arg($args, $url) {
    return $url . (strpos($url, '?') === false ? '?' : '&') . http_build_query($args, '', '&', PHP_QUERY_RFC3986);
}
function get_transient($k) {
    return array_key_exists($k, $GLOBALS['__transients']) ? $GLOBALS['__transients'][$k]['value'] : false;
}
function set_transient($k, $v, $ttl = 0) { $GLOBALS['__transients'][$k] = array('value' => $v, 'ttl' => $ttl); return true; }
function current_time($type, $gmt = 0) { return $GLOBALS['__today'] ?? gmdate('Y-m-d'); }
function alt_public_client_ip() { return $GLOBALS['__client_ip'] ?? null; }

// The base URL helper lives in the main plugin file; this is its default.
define('ALT_RESUME_CTA_DEFAULT_BASE', 'https://asktherecruiter.com');
function alt_resume_cta_base() { return ALT_RESUME_CTA_DEFAULT_BASE; }

class WP_REST_Response {
    public $data; public $status; public $headers = array();
    public function __construct($data = null, $status = 200, $headers = array()) {
        $this->data = $data; $this->status = $status; $this->headers = $headers;
    }
    public function header($k, $v) { $this->headers[$k] = $v; }
}

class WP_REST_Request {
    public $params = array(); public $method = 'GET';
    public function __construct($method = 'GET', $params = array()) { $this->method = $method; $this->params = $params; }
    public function get_param($k) { return $this->params[$k] ?? null; }
    public function get_method() { return $this->method; }
}

function dbDelta($sql) {
    global $wpdb;
    $sql = preg_replace('/\bUNSIGNED\b/i', '', $sql);
    $sql = preg_replace('/\)\s*[^)]*$/', ')', trim(rtrim(trim($sql), ';')));
    $sql = preg_replace('/^CREATE TABLE\b/i', 'CREATE TABLE IF NOT EXISTS', $sql);
    $wpdb->pdo->exec($sql);
    return array();
}

class FakeWpdb {
    public $prefix = 'wp_';
    public $pdo;
    public $last_error = '';
    public $fail_reads = false;
    public function __construct($path) {
        $this->pdo = new PDO('sqlite:' . $path);
        $this->pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $this->pdo->exec('PRAGMA busy_timeout = 20000');
    }
    public function get_charset_collate() { return 'DEFAULT CHARACTER SET utf8mb4'; }
    public function esc_like($s) { return $s; }
    public function prepare($sql, ...$args) {
        if (count($args) === 1 && is_array($args[0])) $args = $args[0];
        $i = 0;
        return preg_replace_callback('/%[sd]/', function ($m) use (&$i, $args) {
            $v = $args[$i++];
            return $m[0] === '%d' ? (string) (int) $v : $this->pdo->quote((string) $v);
        }, $sql);
    }
    public function get_var($sql) {
        if (preg_match("/SHOW TABLES LIKE '(.+)'/", $sql, $m)) {
            $st = $this->pdo->query("SELECT name FROM sqlite_master WHERE type='table' AND name=" . $this->pdo->quote($m[1]));
            $r = $st->fetchColumn();
            return $r === false ? null : $r;
        }
        $r = $this->pdo->query($sql)->fetchColumn();
        return $r === false ? null : $r;
    }
    public function get_results($sql, $output = OBJECT) {
        if ($this->fail_reads) { $this->last_error = 'simulated read failure'; return null; }
        $rows = $this->pdo->query($sql)->fetchAll(PDO::FETCH_ASSOC);
        return $output === ARRAY_A ? $rows : array_map(function ($r) { return (object) $r; }, $rows);
    }
    public function query($sql) {
        $sql = preg_replace('/^\s*INSERT IGNORE\b/i', 'INSERT OR IGNORE', $sql);
        return $this->pdo->exec($sql);
    }
}

$INC = rtrim($argv[1], '/');
$wpdb = new FakeWpdb($argv[2]);
$GLOBALS['wpdb'] = $wpdb;
$MODE = $argv[3] ?? 'install';
$ARGS = json_decode($argv[4] ?? '{}', true) ?: array();
$wpdb->fail_reads = !empty($ARGS['fail_reads']);

require_once $INC . '/atr-signup-cta.php';
if (empty($ARGS['without_counter'])) require_once $INC . '/resume-click.php';

function out($d) { echo json_encode($d), "\n"; }

switch ($MODE) {
case 'install':
    alt_resume_clicks_install();
    out(array('ok' => true));
    break;

case 'routes':
    alt_resume_click_routes();
    $routes = array();
    foreach ($GLOBALS['__routes'] as $r) {
        $routes[$r[1]] = array('methods' => $r[2]['methods'],
                               'permission' => is_string($r[2]['permission_callback']) ? $r[2]['permission_callback'] : 'closure');
    }
    out($routes);
    break;

case 'line':
    out(array('html' => alt_layoff_resume_line_html($ARGS['company'] ?? '', $ARGS['slug'] ?? ''),
              'email' => alt_layoff_resume_email_parts($ARGS['company'] ?? '')));
    break;

case 'go':
    // Several requests in ONE process, so the per-process transient throttle
    // is shared between them exactly as a real object cache would share it.
    $results = array();
    foreach ((array) ($ARGS['requests'] ?? array()) as $req) {
        $_SERVER['HTTP_USER_AGENT'] = $req['ua'] ?? 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)';
        $GLOBALS['__client_ip'] = $req['ip'] ?? '203.0.113.7';
        $_SERVER['REMOTE_ADDR'] = $req['remote'] ?? '203.0.113.7';
        $GLOBALS['__today'] = $req['day'] ?? '2026-12-18';
        $res = alt_api_resume_go(new WP_REST_Request($req['method'] ?? 'GET', $req['params'] ?? array()));
        $results[] = array('status' => $res->status, 'headers' => $res->headers);
    }
    out(array('results' => $results, 'transients' => $GLOBALS['__transients']));
    break;

case 'report':
    $GLOBALS['__today'] = $ARGS['today'] ?? '2026-12-18';
    $res = alt_api_resume_clicks(new WP_REST_Request('GET', $ARGS['params'] ?? array()));
    out(array('status' => $res->status, 'data' => $res->data, 'headers' => $res->headers));
    break;

case 'dump':
    $tables = array();
    foreach ($wpdb->pdo->query("SELECT name, sql FROM sqlite_master WHERE type='table'")->fetchAll(PDO::FETCH_ASSOC) as $t) {
        $cols = array();
        foreach ($wpdb->pdo->query('PRAGMA table_info(' . $t['name'] . ')')->fetchAll(PDO::FETCH_ASSOC) as $c) $cols[] = $c['name'];
        $tables[$t['name']] = array('columns' => $cols,
            'rows' => $wpdb->pdo->query('SELECT * FROM ' . $t['name'])->fetchAll(PDO::FETCH_ASSOC));
    }
    out($tables ? $tables : new stdClass());
    break;

default:
    out(array('error' => 'unknown mode ' . $MODE));
}
