<?php
/**
 * THE LAYOFF-TO-RESUME CLICK COUNTER (dk-forge/todo#2983, follow-up 2026-12-18).
 *
 * WHY IT EXISTS. The resume line ("Laid off from <company>? Check your resume
 * against open jobs, free.") went live on 2026-11-25 on every company page and
 * in the daily and weekly digest. Three weeks later PostHog showed zero visits
 * from it, and that zero meant nothing: PostHog recorded no session on /blog at
 * all and 56 site-wide in 24 days, because it only sees a visit the browser
 * chooses to report. A click and no click looked the same. This counts the
 * click on our own server, where nothing a browser blocks can hide it.
 *
 * WHAT IT DOES. GET /layoffs/v1/resume-go?m=<medium>&c=<company-slug> adds 1
 * to a daily total and answers 302 to the same fully tagged /resume-score URL
 * the line used before, built by alt_layoff_resume_url(), so PostHog and any
 * other analytics see exactly what they saw before.
 *
 * WHAT IT STORES, AND WHY THAT IS ALL. Five columns: day, medium, slug, human,
 * bot. No address, no user agent, no referrer, no per-click row. The digest
 * footer already tells readers "Links in it pass through a counter on our own
 * site, which adds 1 to a total for that link. It stores no identifier", and
 * this is held to the same sentence. The day is there because the owner
 * decides on the experiment at a set date and needs the trend, not the people.
 *
 * WHAT IS NOT COUNTED AS A READER, AND THE LIMIT OF THAT.
 *   - HEAD requests (link checkers) are redirected and not counted.
 *   - A user agent that names itself a bot, crawler or HTTP library, or sends
 *     none, goes to `bot`, not `human`. Company pages are crawled constantly,
 *     and nofollow is a hint crawlers may ignore.
 *   - One address adds at most ALT_RESUME_CLICK_CEILING in ten minutes. The
 *     key is a hash in an expiring transient, the shape the digest /click
 *     limiter and blog-claps.php use. Past it the reader still lands.
 *   A mail security scanner that fetches every link with an ordinary browser
 *   user agent is counted as human. That inflates digest-email, not
 *   company-page, so read the two media separately.
 *
 * THE READER IS NEVER REFUSED HERE. Whatever the parameters, the answer is a
 * redirect to our own /resume-score; the Location is built from a whitelist
 * and a [a-z0-9-] slug, never echoed. The site-wide public limiter
 * (public-rate-limits.php, 120 requests a minute per address) still applies to
 * this route as it does to /click; that ceiling is far above a reader.
 *
 * READING IT. GET /layoffs/v1/resume-clicks?days=N (keyed, X-Layoff-API-Key)
 * returns totals per medium and per slug. railway/resume_loop_report.py prints
 * it. tests/test_resume_click_counter.py pins all of the above.
 */
if (!defined('ABSPATH')) exit;

/** Counted hits one address may add in ten minutes; past it the reader still lands. */
if (!defined('ALT_RESUME_CLICK_CEILING')) define('ALT_RESUME_CLICK_CEILING', 20);

function alt_resume_clicks_table() {
    global $wpdb;
    return $wpdb->prefix . 'alt_resume_clicks';
}

/** The two places the line is shown. Anything else reads as a company page. */
function alt_resume_click_medium($medium) {
    return in_array($medium, array('company-page', 'digest-email'), true) ? $medium : 'company-page';
}

function alt_resume_clicks_install() {
    global $wpdb;
    if (!function_exists('dbDelta')) {
        require_once ABSPATH . 'wp-admin/includes/upgrade.php';
    }
    $table = alt_resume_clicks_table();
    // Five columns. Nowhere to record who, from where or with what. See the header.
    dbDelta("CREATE TABLE $table (
        day DATE NOT NULL,
        medium VARCHAR(16) NOT NULL,
        slug VARCHAR(64) NOT NULL,
        human INT UNSIGNED NOT NULL DEFAULT 0,
        bot INT UNSIGNED NOT NULL DEFAULT 0,
        PRIMARY KEY  (day, medium, slug)
    ) " . $wpdb->get_charset_collate() . ";");
}

/** Self-heal, as alt_claps_table_ready(): an FTPS deploy can serve before activation. */
function alt_resume_clicks_ready($create = true) {
    global $wpdb;
    static $ready = null;
    if ($ready === true) return true;
    $table = alt_resume_clicks_table();
    $ok = $wpdb->get_var($wpdb->prepare('SHOW TABLES LIKE %s', $wpdb->esc_like($table))) === $table;
    if (!$ok && $create) {
        alt_resume_clicks_install();
        $ok = $wpdb->get_var($wpdb->prepare('SHOW TABLES LIKE %s', $wpdb->esc_like($table))) === $table;
    }
    if ($ok) $ready = true;
    return $ok;
}

/** The link the resume line carries: through the counter, to the tagged target. */
function alt_resume_click_url($company, $medium, $slug = '') {
    $s = alt_layoff_resume_slug($company, $slug);
    return add_query_arg(array('m' => alt_resume_click_medium($medium), 'c' => $s !== '' ? $s : 'unknown'),
        rest_url('layoffs/v1/resume-go'));
}

/** A user agent that says it is not a person. Empty counts as not a person. */
function alt_resume_click_is_bot($ua) {
    $ua = trim((string) $ua);
    if ($ua === '') return true;
    return (bool) preg_match('/bot|crawl|spider|slurp|preview|fetch|scan|monitor|headless|lighthouse|'
        . 'facebookexternalhit|embedly|python|curl|wget|go-http|java\/|okhttp|axios|node-fetch|libwww/i', $ua);
}

/** True while this address is under the ceiling. The key is a hash and it expires. */
function alt_resume_click_may_count() {
    $ip = function_exists('alt_public_client_ip') ? alt_public_client_ip() : null;
    if ($ip === null) $ip = (string) ($_SERVER['REMOTE_ADDR'] ?? '');
    // Salted when WordPress is there, so the stored key cannot be reversed to an address.
    $key = 'alt_rgo_' . (function_exists('wp_hash') ? wp_hash($ip) : md5($ip));
    $hits = (int) get_transient($key);
    set_transient($key, $hits + 1, 10 * MINUTE_IN_SECONDS);
    return $hits < ALT_RESUME_CLICK_CEILING;
}

function alt_resume_click_add($medium, $slug, $is_bot) {
    global $wpdb;
    if (!alt_resume_clicks_ready()) return;
    $table = alt_resume_clicks_table();
    $day = current_time('Y-m-d', true);
    $wpdb->query($wpdb->prepare(
        'INSERT IGNORE INTO ' . $table . ' (day, medium, slug, human, bot) VALUES (%s, %s, %s, 0, 0)',
        $day, $medium, $slug));
    $col = $is_bot ? 'bot' : 'human';
    $wpdb->query($wpdb->prepare(
        'UPDATE ' . $table . " SET $col = $col + 1 WHERE day = %s AND medium = %s AND slug = %s",
        $day, $medium, $slug));
}

/** GET /layoffs/v1/resume-go: count, then always land the reader. */
function alt_api_resume_go($request) {
    $medium = alt_resume_click_medium((string) $request->get_param('m'));
    $slug = alt_layoff_resume_slug('', (string) $request->get_param('c'));
    if ($slug === '') $slug = 'unknown';
    $target = alt_layoff_resume_url('', $medium, $slug);

    if (strtoupper((string) $request->get_method()) === 'GET') {
        $is_bot = alt_resume_click_is_bot($_SERVER['HTTP_USER_AGENT'] ?? '');
        // Counting must never cost the reader the redirect.
        try {
            if ($is_bot || alt_resume_click_may_count()) alt_resume_click_add($medium, $slug, $is_bot);
        } catch (\Throwable $e) {
            if (function_exists('error_log')) error_log('[alt-resume-go] not counted: ' . $e->getMessage());
        }
    }
    return new WP_REST_Response(null, 302, array(
        'Location'      => $target,
        'Cache-Control' => 'no-store, private',
        'X-Robots-Tag'  => 'noindex, nofollow',
    ));
}

/** GET /layoffs/v1/resume-clicks?days=N (keyed): totals per medium and per slug. */
function alt_api_resume_clicks($request) {
    global $wpdb;
    $days = (int) $request->get_param('days');
    if ($days < 1) $days = 30;
    if ($days > 400) $days = 400;
    $to = current_time('Y-m-d', true);
    $from = gmdate('Y-m-d', strtotime($to . ' 00:00:00 UTC') - ($days - 1) * DAY_IN_SECONDS);

    $totals = array('company-page' => array('human' => 0, 'bot' => 0),
                    'digest-email' => array('human' => 0, 'bot' => 0));
    $by_slug = array();
    // A missing table and a failed SHOW TABLES look the same here: UNKNOWN, never zero.
    $unreadable = new WP_REST_Response(array('error' => 'click totals could not be read'), 503,
        array('Cache-Control' => 'no-store, private'));
    if (!alt_resume_clicks_ready(false)) return $unreadable;
    $rows = $wpdb->get_results($wpdb->prepare(
        'SELECT medium, slug, SUM(human) AS human, SUM(bot) AS bot FROM ' . alt_resume_clicks_table()
        . ' WHERE day >= %s AND day <= %s GROUP BY medium, slug ORDER BY SUM(human) DESC, SUM(bot) DESC, slug ASC',
        $from, $to), ARRAY_A);
    // A failed read is not a measured zero: answer 503 so the report script reports UNKNOWN.
    if ($rows === null || !empty($wpdb->last_error)) {
        return $unreadable;
    }
    foreach ((array) $rows as $r) {
        $m = alt_resume_click_medium((string) $r['medium']);
        $totals[$m]['human'] += (int) $r['human'];
        $totals[$m]['bot'] += (int) $r['bot'];
        if (count($by_slug) < 100) {
            $by_slug[] = array('medium' => $m, 'slug' => (string) $r['slug'],
                               'human' => (int) $r['human'], 'bot' => (int) $r['bot']);
        }
    }
    return new WP_REST_Response(array('from' => $from, 'to' => $to, 'totals' => $totals, 'by_slug' => $by_slug),
        200, array('Cache-Control' => 'no-store, private'));
}

function alt_resume_click_routes() {
    register_rest_route('layoffs/v1', '/resume-go', array(
        'methods'             => 'GET',
        'callback'            => 'alt_api_resume_go',
        'permission_callback' => '__return_true',
    ));
    register_rest_route('layoffs/v1', '/resume-clicks', array(
        'methods'             => 'GET',
        'callback'            => 'alt_api_resume_clicks',
        'permission_callback' => 'alt_api_permission',
    ));
}
add_action('rest_api_init', 'alt_resume_click_routes');
