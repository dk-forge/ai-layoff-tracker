<?php
/** Source-linked company-directory foundation. */
if (!defined('ABSPATH')) exit;

function alt_company_directory_is_request() { return (string) get_query_var('alt_company_layoffs_slug') !== ''; }
function alt_company_directory_source_url($url) {
    $url = esc_url_raw((string) $url);
    return preg_match('#^https?://#i', $url) ? $url : '';
}
/**
 * The public URL for a company slug.
 *
 * DO NOT reintroduce a bare rawurlencode() here. Slugs are produced by
 * sanitize_title(), which returns a path-safe token: lowercase ASCII and
 * dashes, plus percent-escapes for any character it could not transliterate.
 * Running rawurlencode() over that output escapes the "%" a SECOND time, so a
 * slug holding one escape shipped as %25e2%2580%25a0. That matches no rewrite
 * rule, so the company page 404s while the same page answers 200 at its
 * singly-encoded URL.
 *
 * It was measured on 2026-08-19, on the only two companies whose names carry a
 * character sanitize_title() could not fold: both were linked from their
 * country facet page and both were dead, and every all-ASCII slug was
 * unaffected because it holds no "%" to double-encode. The failure is silent
 * and it grows with international coverage, and it would have reached the
 * sitemap the moment either company crossed the indexable floor.
 *
 * So encode only what is not already a valid escape: a "%" that does not begin
 * one, and any character with no business in a path segment. A slug that is
 * already clean passes through untouched.
 */
function alt_company_directory_url($slug) {
    $safe = preg_replace_callback(
        '/%(?![0-9A-Fa-f]{2})|[^A-Za-z0-9._~%-]/',
        function ($m) { return rawurlencode($m[0]); },
        (string) $slug
    );
    return home_url('/company-layoffs/' . $safe . '/');
}

/**
 * The ONE canonical directory row for a company_key.
 *
 * SCOPE (audit 2026-07-28): the directory table carries UNIQUE KEY company_key,
 * so two rows can never share a key TODAY - this helper and the 301 below are
 * a guard for the day that constraint is relaxed or bypassed, not a fix for
 * the observed Meta/Meta-Platforms pair. That pair holds two DIFFERENT stale
 * keys (layoff rows keep the company_key computed at write time; nothing
 * re-normalizes history when an alias is added), so merging it requires the
 * entity re-key repair tracked in HANDOFF.md, not URL canonicalisation.
 *
 * Aliases mean several directory rows can share a company_key ("Meta" and
 * "Meta Platforms" both key to `meta`). Because the page gathers events BY
 * company_key, every such row renders byte-identical content at a different
 * URL — duplicate content that splits ranking signals and looks sloppy to a
 * reporter. Both were live in the sitemap (audit 2026-07-27).
 *
 * The winner is deterministic and stable: approved outranks noindex, then the
 * shortest slug (the plain brand name, "meta" over "meta-platforms"), then the
 * lowest id as a final tiebreak so the choice never flips between requests.
 */
function alt_company_directory_canonical_slug($company_key) {
    global $wpdb;
    $company_key = (string) $company_key;
    if ($company_key === '') return '';
    $directory = alt_company_directory_table();
    $slug = $wpdb->get_var($wpdb->prepare(
        "SELECT slug FROM $directory
         WHERE company_key = %s AND review_status IN ('approved','noindex')
         ORDER BY (review_status = 'approved') DESC, CHAR_LENGTH(slug) ASC, id ASC
         LIMIT 1", $company_key));
    return (string) $slug;
}

/**
 * THE THIN-CONTENT FLOOR: two source-linked canonical events to be INDEXABLE.
 *
 * Below it the page is still built and still returns 200 — it is `noindex,
 * follow`, not absent. That distinction is the whole policy, so it is worth
 * writing down why each half is the way it is.
 *
 * Why the page EXISTS below the floor: the employer is real, the event is real,
 * and the URL is the stable thing we ask people to cite. Deleting it would 404
 * a record we published, and it is the page that carries a reader from a single
 * entry permalink back into the tracker. `follow` is deliberate: the links out
 * of a thin page are the point of keeping it.
 *
 * Why it is NOT indexable below the floor: with one event this page shows what
 * the entry permalink and the tracker row already show, in the same words. That
 * is a near-duplicate, and ~33k of them would be a mass-generated doorway set,
 * which is the pattern that costs a domain its standing (the same reasoning
 * that keeps weekly report pulses out of the index in report-seo.php).
 *
 * Why TWO and not three or five: at two the page starts doing something no
 * other URL on the site does — it is the only place that assembles one
 * employer's separate filings into one history, which is exactly what someone
 * searching "<company> layoffs" is looking for. A higher floor would exclude
 * pages that genuinely answer the question. Counting is deliberately by EVENT,
 * not by job count: a small employer's two documented notices are a real
 * record, and a job-count floor would just index the big companies.
 */
function alt_company_directory_indexable_floor() { return 2; }

/**
 * The employer's events, THROUGH THE QUERY LAYER.
 *
 * This used to be hand-written SQL, which is how the page ended up as the one
 * surface that never learned about supersets: /aggregate, the report pages and
 * the press page all append `superset_of = 0`, and this did not — so an
 * employer whose company-wide news total had been reconciled against its own
 * per-site WARN rows had BOTH shown here and BOTH summed into the page total.
 * Going through alt_api_query_compute() means the page inherits the filter
 * semantics rather than re-deriving them, and each row arrives in the same
 * shape /query serves (permalink, additional_sources, archived URLs included).
 *
 * Paged rather than capped at one request: an employer that legally filed a
 * notice per site can have hundreds of events (Boeing has ~324), and showing
 * the first 200 while printing a total computed from all of them is how a page
 * ends up contradicting itself. MAX_ROWS is a safety ceiling, not an expected
 * outcome; when it is hit the template says so instead of quietly truncating.
 */
function alt_company_directory_event_rows($company_key) {
    $per_page = 200;              // alt_api_query_compute's own hard cap
    $max_rows = 1000;             // safety ceiling for a pathological employer
    $rows = array();
    $total = 0;
    for ($page = 1; count($rows) < $max_rows; $page++) {
        $r = new WP_REST_Request('GET');
        $r->set_query_params(array(
            'company_key'       => (string) $company_key,
            'sourced'           => '1',
            'exclude_supersets' => '1',
            'sort'              => 'layoff_date',
            'dir'               => 'desc',
            'per_page'          => (string) $per_page,
            'page'              => (string) $page,
        ));
        $out = alt_api_query_compute($r);
        $batch = (isset($out['data']) && is_array($out['data'])) ? $out['data'] : array();
        $total = (int) ($out['total'] ?? 0);
        if (!$batch) break;
        foreach ($batch as $row) { $rows[] = $row; }
        if (count($batch) < $per_page) break;
    }
    return array('rows' => $rows, 'total' => $total);
}

/**
 * Every retained source for a row, as {name, type, url}. The row's own primary
 * link first, then the other reports on the same event that /query already
 * attached as `additional_sources`. Duplicates collapse; a row that ends up
 * with no reachable URL is dropped by the caller, because "every row here has a
 * source" is the page's entire claim.
 */
function alt_company_directory_row_sources(array $row) {
    $out = array(); $seen = array();
    $push = function ($name, $type, $url) use (&$out, &$seen) {
        $url = alt_company_directory_source_url($url);
        if ($url === '' || isset($seen[$url])) return;
        $seen[$url] = true;
        $out[] = array('name' => sanitize_text_field((string) $name),
                       'type' => sanitize_key((string) $type),
                       'url'  => $url);
    };
    $push($row['source_name'] ?? '', $row['source_type'] ?? '', $row['source_url'] ?? '');
    if (!empty($row['source_list_url'])) {
        $push($row['source_name'] ?? '', 'warn', $row['source_list_url']);
    }
    foreach ((array) ($row['additional_sources'] ?? array()) as $extra) {
        $push($extra['source_name'] ?? '', $extra['source_type'] ?? '', $extra['source_url'] ?? '');
    }
    return $out;
}

/**
 * The company page for a raw company NAME, or '' when that employer has none.
 *
 * Normalizes through alt_company_key() rather than slugging the name, because
 * the key is what groups an employer's filings ("Boeing", "Boeing Company" and
 * "The Boeing Co" are one key and one page) and sanitize_title() on the raw
 * name would miss two of the three. Used by the entry permalinks to link back
 * up to their employer, which is the link those pages never had.
 */
function alt_company_directory_url_for_company($company_name) {
    $company_name = trim((string) $company_name);
    if ($company_name === '' || !function_exists('alt_company_key')) return '';
    $normalized = function_exists('alt_normalize_company_ws')
        ? alt_normalize_company_ws($company_name) : $company_name;
    $key = alt_company_key($normalized);
    if ($key === '') return '';
    $slug = alt_company_directory_canonical_slug($key);
    return $slug !== '' ? alt_company_directory_url($slug) : '';
}

function alt_company_directory_data($slug) {
    global $wpdb;
    $slug = sanitize_title((string) $slug);
    if ($slug === '') return null;
    $directory = alt_company_directory_table();
    $company = $wpdb->get_row($wpdb->prepare("SELECT * FROM $directory WHERE slug = %s AND review_status IN ('approved','noindex') LIMIT 1", $slug), ARRAY_A);
    if (!$company || empty($company['company_key'])) return null;
    $cache_key = 'alt_company_dir_' . md5((int) get_option('alt_data_ver', 1) . '|' . (int) $company['id']);
    $cached = get_transient($cache_key);
    if (is_array($cached)) return $cached;

    $fetched = alt_company_directory_event_rows($company['company_key']);
    $event_rows = array(); $total_jobs = 0; $ai_events = 0;
    $first_date = ''; $last_date = ''; $countries = array();
    // Modal country / state / industry across this employer's events, so the
    // page can link OUT to the three facet pages it belongs to. Counted rather
    // than taken from the first row: an employer's one-off notice in another
    // state should not decide which state page it points at.
    $tally = array('country' => array(), 'state' => array(), 'industry' => array());
    foreach ($fetched['rows'] as $row) {
        $sources = alt_company_directory_row_sources($row);
        if (!$sources) continue;   // no reachable source, no row on this page
        $row['sources'] = $sources;
        $event_rows[] = $row;
        $total_jobs += max(0, (int) $row['job_count']);
        if (!empty($row['ai_explicit'])) $ai_events++;
        $date = (string) ($row['layoff_date'] ?? '');
        if ($date !== '') {
            if ($first_date === '' || $date < $first_date) $first_date = $date;
            if ($last_date === '' || $date > $last_date) $last_date = $date;
        }
        $country = trim((string) ($row['country'] ?? ''));
        if ($country !== '') $countries[$country] = true;
        foreach ($tally as $dim => $_) {
            $v = trim((string) ($row[$dim === 'country' ? 'country' : $dim] ?? ''));
            if ($dim === 'state') $v = strtoupper($v);
            if ($v === '') continue;
            $tally[$dim][$v] = ($tally[$dim][$v] ?? 0) + 1;
        }
    }
    if (!$event_rows) return null;
    // Links out to the country / US state / industry pages this employer's
    // records belong to. Only to facets that HAVE an indexable page, so a
    // company page never links into a thin one, and said once at the foot of
    // the page rather than per event (the note that printed 316 times on Boeing
    // is the standing lesson here).
    $facet_links = array();
    if (function_exists('alt_facet_url') && function_exists('alt_facet_count')) {
        $catalogue = alt_facet_catalogue();
        foreach ($tally as $dim => $counts) {
            if (!$counts) continue;
            arsort($counts);
            $top = (string) key($counts);
            if (!isset($catalogue[$dim][$top])) continue;
            if (alt_facet_count($dim, $top) < alt_facet_indexable_floor()) continue;
            $facet_links[] = array(
                'display' => (string) $catalogue[$dim][$top],
                'url'     => alt_facet_url($dim, $catalogue[$dim][$top]),
            );
        }
    }
    $data = array(
        'facet_links' => $facet_links,
        // Year-by-year, from the same rows the page lists (so it adds up to
        // the total above it). function_exists: FTP-deploy race guard.
        'timeline'    => function_exists('alt_timeline_by_year') ? alt_timeline_by_year(array_map(function ($r) {
            return array('date' => (string) ($r['layoff_date'] ?? ''), 'jobs' => (int) ($r['job_count'] ?? 0),
                         'ai_jobs' => !empty($r['ai_explicit']) ? (int) ($r['job_count'] ?? 0) : 0);
        }, $event_rows), (int) gmdate('Y')) : array(),
        'company'     => $company,
        'events'      => $event_rows,
        'total_jobs'  => $total_jobs,
        'ai_events'   => $ai_events,
        'first_date'  => $first_date,
        'last_date'   => $last_date,
        'countries'   => array_keys($countries),
        // True when the safety ceiling clipped the list, so the template can say
        // so rather than presenting a partial history as a complete one.
        'truncated'   => (int) $fetched['total'] > count($event_rows),
        'total_known' => (int) $fetched['total'],
        'indexable'   => $company['review_status'] === 'approved'
                         && count($event_rows) >= alt_company_directory_indexable_floor(),
        'url'         => alt_company_directory_url($company['slug']),
        'tracker_url' => add_query_arg('company', $company['display_name'], home_url('/ai-layoff-tracker/')),
    );
    set_transient($cache_key, $data, 5 * MINUTE_IN_SECONDS);
    return $data;
}

/** True when any row on the page cites a state WARN notice. */
function alt_company_directory_has_warn($data) {
    foreach ((array) $data['events'] as $row) {
        foreach ((array) ($row['sources'] ?? array()) as $src) {
            if (($src['type'] ?? '') === 'warn') return true;
        }
    }
    return false;
}

/**
 * Year the page's headline claims: the year of the latest dated entry, never
 * today's year, so a company whose last record is 2023 reads "layoffs 2023"
 * and not a year the data does not support. '' when no entry carries a date.
 */
function alt_company_directory_headline_year($data) {
    $d = (string) ($data['last_date'] ?? '');
    return preg_match('/^(\d{4})-/', $d, $m) ? $m[1] : '';
}

// Verification tiers can span multiple document types, including ERM
// records and press releases. Keep the summary and event list consistent.
function alt_company_evidence_label($row, $in_sentence = false) {
    $us = trim((string) ($row['country'] ?? '')) === 'United States';
    $types = array(
        '8k' => array('SEC filing', 'an SEC filing'),
        'erm' => array('European Restructuring Monitor', 'the European Restructuring Monitor'),
        'press_release' => array('Press release', 'a press release'),
        'news' => array('News report', 'a news report'),
        'warn' => $us ? array('State WARN notice', 'a state WARN notice')
                      : array('Government notice', 'a government notice'),
        'federal_rif' => array('Federal reduction-in-force record', 'a federal reduction-in-force record'),
    );
    $kind = strtolower(trim((string) ($row['source_type'] ?? '')));
    return $types[$kind][$in_sentence ? 1 : 0] ?? '';
}

/**
 * First-paragraph answer to "<company> layoffs <year>" (todo#3476 section B):
 * the latest dated entry with its job count, date, location and evidence type,
 * the total, and the employer's AI attribution when there is one. Built only
 * from fields the rows carry; a missing field drops its clause, never a hedge.
 * Returns PLAIN text; the template escapes it.
 */
function alt_company_directory_lede($data, $label) {
    $latest = null;
    foreach ((array) ($data['events'] ?? array()) as $row) {
        // Greatest date, the same policy as last_date (and so the headline year):
        // the rows arrive with future-effective notices sorted after past ones.
        $d = (string) ($row['layoff_date'] ?? '');
        if ($d !== '' && ($latest === null || $d > (string) $latest['layoff_date'])) $latest = $row;
    }
    $year = alt_company_directory_headline_year($data);
    if ($latest === null || $year === '') return '';
    $jobs = (int) ($latest['job_count'] ?? 0);
    $s = $label . ' layoffs ' . $year . ': the latest recorded entry is dated ' . $latest['layoff_date'];
    if ($jobs > 0) $s .= ', ' . number_format($jobs) . ' jobs';
    $loc = function_exists('alt_short_location') ? alt_short_location($latest['state'] ?? '', $latest['country'] ?? '') : '';
    if ($loc !== '') $s .= ' in ' . $loc;
    $type = alt_company_evidence_label($latest, true);
    $s .= $type !== '' ? ', backed by ' . $type . ' with the source linked below.' : ', with the source linked below.';
    $n = count((array) ($data['events'] ?? array()));
    $s .= ' In total ' . number_format((int) ($data['total_jobs'] ?? 0)) . ' jobs across ' . $n . ' recorded '
        . ($n === 1 ? 'entry' : 'entries') . '.';
    $ai = (int) ($data['ai_events'] ?? 0);
    if ($ai > 0) {
        $s .= ' ' . $ai . ($ai === 1 ? ' entry is' : ' entries are') . ' attributed to AI by the employer in its own words.';
    }
    return $s;
}

/** The name as shown: proper-cased, legal suffix dropped (includes/seo-titles.php). */
function alt_company_directory_name($data) {
    $raw = (string) $data['company']['display_name'];
    $name = function_exists('alt_seo_display_name') ? alt_seo_display_name($raw) : $raw;
    return $name !== '' ? $name : $raw;
}

/**
 * Meta description (2.20.292): built only from what the page shows, under
 * 155 characters, via alt_seo_layoff_description().
 */
function alt_company_directory_description($data, $now_ts = null) {
    return alt_seo_layoff_description(alt_company_directory_name($data), count($data['events']),
        (int) $data['total_jobs'], (string) $data['last_date'], alt_company_directory_has_warn($data),
        (int) $data['ai_events'], $ts = ($now_ts === null ? time() : (int) $now_ts), '',
        alt_seo_year_jobs($data['timeline'] ?? array(), (int) gmdate('Y', $ts)), (string) $data['first_date']);
}

function alt_company_directory_current() {
    if (!alt_company_directory_is_request()) return null;
    if (array_key_exists('alt_company_directory_current', $GLOBALS)) return $GLOBALS['alt_company_directory_current'];
    $GLOBALS['alt_company_directory_current'] = alt_company_directory_data(get_query_var('alt_company_layoffs_slug'));
    return $GLOBALS['alt_company_directory_current'];
}

/**
 * Send an alias URL to the canonical one with a 301, so duplicates consolidate
 * instead of competing. Runs on `template_redirect` (before output), and only
 * when the requested slug is genuinely a non-canonical alias of a real row.
 */
function alt_company_directory_redirect_aliases() {
    if (!alt_company_directory_is_request()) return;
    global $wpdb;
    $slug = sanitize_title((string) get_query_var('alt_company_layoffs_slug'));
    if ($slug === '') return;
    $directory = alt_company_directory_table();
    $key = $wpdb->get_var($wpdb->prepare(
        "SELECT company_key FROM $directory WHERE slug = %s AND review_status IN ('approved','noindex') LIMIT 1", $slug));
    if (!$key) return;
    $canonical = alt_company_directory_canonical_slug($key);
    // Loop guard: if a row ever lands with an unsanitised slug (manual insert,
    // import), redirecting to it would bounce forever between the sanitised
    // request and the raw stored value. Never redirect to a slug that does not
    // round-trip sanitize_title() unchanged.
    if ($canonical !== sanitize_title($canonical)) return;
    if ($canonical && $canonical !== $slug) {
        $target = alt_company_directory_url($canonical);
        // Keep the inbound query string (utm_* etc.) - the redirect exists to
        // consolidate referral traffic, so dropping attribution defeats it.
        if (!empty($_SERVER['QUERY_STRING'])) {
            $target .= '?' . sanitize_text_field(wp_unslash($_SERVER['QUERY_STRING']));
        }
        wp_safe_redirect($target, 301);
        exit;
    }
}
add_action('template_redirect', 'alt_company_directory_redirect_aliases', 1);

function alt_company_directory_register_route() { add_rewrite_rule('^company-layoffs/([^/]+)/?$', 'index.php?alt_company_layoffs_slug=$matches[1]', 'top'); }
add_action('init', 'alt_company_directory_register_route', 1);
function alt_company_directory_query_vars($vars) { $vars[] = 'alt_company_layoffs_slug'; return $vars; }
add_filter('query_vars', 'alt_company_directory_query_vars');

function alt_company_directory_prepare_request() {
    if (!alt_company_directory_is_request()) return;
    $data = alt_company_directory_current();
    if (!$data) {
        // A miss must never be cached: the slug becomes real the moment the
        // indexer admits that employer, and a cached 404 would outlive it.
        global $wp_query;
        $wp_query->set_404();
        status_header(404);
        if (!defined('DONOTCACHEPAGE')) define('DONOTCACHEPAGE', true);
        nocache_headers();
        return;
    }
    // A RENDERED company page is deliberately cacheable now. It used to set
    // DONOTCACHEPAGE + nocache_headers() unconditionally, which was invisible
    // while 29 URLs existed and is a different proposition once every employer
    // has one: it makes each of tens of thousands of crawlable URLs an origin
    // request on a shared host that has already returned 504 twice in a day.
    // It never bought freshness either, since the page's own data is held in a
    // 5-minute transient regardless. Ten minutes at the edge is shorter than
    // that transient, so nothing goes staler than it already was.
    if (!headers_sent()) header('Cache-Control: public, max-age=600');
}
add_action('template_redirect', 'alt_company_directory_prepare_request', 1);
function alt_company_directory_template($template) {
    if (!alt_company_directory_is_request() || !alt_company_directory_current()) return $template;
    $custom = ALT_PLUGIN_DIR . 'templates/page-company-directory.php';
    return file_exists($custom) ? $custom : $template;
}
add_filter('template_include', 'alt_company_directory_template');

function alt_company_directory_rewrite_flush_once() {
    if (!file_exists(ALT_PLUGIN_DIR . 'templates/page-company-directory.php')) return;
    if (get_option('alt_company_directory_rewrite_version') === ALT_VERSION) return;
    alt_request_rewrite_flush(); update_option('alt_company_directory_rewrite_version', ALT_VERSION, false);
}
add_action('init', 'alt_company_directory_rewrite_flush_once', 99);

function alt_company_directory_robots($robots) {
    $data = alt_company_directory_current();
    if ($data && !$data['indexable']) $robots['noindex'] = true;
    return $robots;
}
add_filter('wp_robots', 'alt_company_directory_robots');
function alt_company_directory_yoast_robots($robots) { $data = alt_company_directory_current(); return ($data && !$data['indexable']) ? 'noindex,follow' : $robots; }
add_filter('wpseo_robots', 'alt_company_directory_yoast_robots');
add_filter('rank_math/frontend/robots', function ($robots) { $data = alt_company_directory_current(); return ($data && !$data['indexable']) ? array('noindex', 'follow') : $robots; });
function alt_company_directory_canonical($canonical) { $data = alt_company_directory_current(); return $data ? ($data['indexable'] ? $data['url'] : false) : $canonical; }
add_filter('wpseo_canonical', 'alt_company_directory_canonical');
add_filter('rank_math/frontend/canonical', 'alt_company_directory_canonical');
/**
 * PURE. The SERP title (2.20.292, see includes/seo-titles.php): "<Company>
 * layoffs <this year>: N jobs cut, latest <Mon YYYY>" when the latest record
 * is this year, "<Company> layoffs: <year> and history" when it is older.
 */
function alt_company_directory_title_text($data, $now_ts = null) {
    return alt_seo_layoff_title(alt_company_directory_name($data), (string) $data['last_date'],
        (int) $data['total_jobs'], alt_company_directory_has_warn($data), $ts = ($now_ts === null ? time() : (int) $now_ts),
        alt_seo_year_jobs($data['timeline'] ?? array(), (int) gmdate('Y', $ts)), (string) $data['first_date']);
}
function alt_company_directory_title($parts) {
    $data = alt_company_directory_current();
    return $data ? array('title' => alt_company_directory_title_text($data)) : $parts;
}
add_filter('document_title_parts', 'alt_company_directory_title', 5);
function alt_company_directory_seo_title($title) { $data = alt_company_directory_current(); return $data ? alt_company_directory_title_text($data) : $title; }
add_filter('wpseo_title', 'alt_company_directory_seo_title', 5);
add_filter('rank_math/frontend/title', 'alt_company_directory_seo_title', 5);

/**
 * Meta description. Company pages had none at all (audit 2026-07-28, item 4),
 * so search engines wrote their own from whatever text came first. Repeated on
 * both SEO plugins' filters for the reason recorded in TECHLOG: a core hook
 * alone is silently replaced by whichever plugin is active.
 */
function alt_company_directory_seo_description($desc) {
    $data = alt_company_directory_current();
    return $data ? alt_seo_cap_description(alt_company_directory_description($data)) : $desc;
}
add_filter('wpseo_metadesc', 'alt_company_directory_seo_description', 5);
add_filter('rank_math/frontend/description', 'alt_company_directory_seo_description', 5);

/**
 * Fallback for an install with no SEO plugin: emit the canonical, the robots
 * meta and the description ourselves. Guarded so we never print a second
 * canonical or description alongside a plugin's own (same shape as
 * report-seo.php's fallback).
 */
function alt_company_directory_head_fallback() {
    $data = alt_company_directory_current();
    if (!$data) return;
    if (defined('WPSEO_VERSION') || class_exists('RankMath')) return;
    echo '<meta name="description" content="' . esc_attr(alt_company_directory_description($data)) . '" />' . "\n";
    if ($data['indexable']) {
        echo '<link rel="canonical" href="' . esc_url($data['url']) . '" />' . "\n";
    } else {
        echo '<meta name="robots" content="noindex, follow" />' . "\n";
    }
}
add_action('wp_head', 'alt_company_directory_head_fallback', 1);

/**
 * Dataset structured data for the pages we actually offer to the index.
 *
 * Honest on both counts. It is a Dataset because that is what the page is: a
 * bounded set of records with a temporal range, a publisher and a licence.
 * `about` is an Organization naming the EMPLOYER, which says the dataset is
 * about that company — it does not claim to be that company's own page, and it
 * carries no address, logo or contact detail we have not got. `isPartOf` points
 * at the tracker's dataset node so this reads as a slice of it rather than a
 * competing dataset with the same name, which is the mistake that put ~1,830
 * identical Dataset nodes on the site before 2.19.219.
 *
 * Not emitted below the floor: offering structured data for a page we are
 * telling Google to skip is a mixed signal, and there is nothing to gain.
 */
function alt_company_directory_dataset_schema() {
    $data = alt_company_directory_current();
    if (!$data || !$data['indexable']) return;
    $name = alt_company_directory_name($data);
    $node = array(
        '@context'      => 'https://schema.org',
        '@type'         => 'Dataset',
        '@id'           => $data['url'] . '#dataset',
        'name'          => $name . ' layoff records',
        'description'   => alt_company_directory_description($data),
        'url'           => $data['url'],
        'isPartOf'      => array('@id' => home_url('/ai-layoff-tracker/') . '#dataset'),
        'about'         => array_merge(array('@type' => 'Organization', 'name' => $name),
                                   function_exists('alt_company_lei_for_events')
                                       ? alt_company_lei_jsonld(alt_company_lei_for_events($data['events'])) : array()),
        'creator'       => array('@type' => 'Organization', 'name' => 'AskTheRecruiter'),
        'license'       => 'https://creativecommons.org/licenses/by/4.0/',
        'isAccessibleForFree' => true,
    );
    if ($data['first_date'] !== '' && $data['last_date'] !== '') {
        $node['temporalCoverage'] = $data['first_date'] . '/' . $data['last_date'];
    }
    if ($data['countries']) {
        $node['spatialCoverage'] = array_values($data['countries']);
    }
    if (function_exists('alt_page_dataset_freshness')) {
        $node += alt_page_dataset_freshness(alt_company_directory_content_date($data));
    }
    echo '<script type="application/ld+json">' . wp_json_encode($node, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG) . "</script>\n";
}
add_action('wp_head', 'alt_company_directory_dataset_schema', 22);

/** The company page's own content date ('Y-m-d' or ''), from its directory row's company_key. */
function alt_company_directory_content_date($data) {
    if (!function_exists('alt_company_content_date_for')) return '';
    $key = (string) ($data['company']['company_key'] ?? '');
    return $key === '' ? '' : alt_company_content_date_for($key);
}

/**
 * Indexable company URLs: approved mappings whose evidence support still
 * meets the two-event threshold at read time. Cached against the data
 * version so admissions and merges refresh the list.
 */
// Google breadcrumbs for company pages: Blog > AI Layoff Tracker > Companies > {Company}.
// Emitted only for directory requests; the trail mirrors the real link path.
function alt_company_directory_breadcrumbs() {
    $data = alt_company_directory_current();
    if (!$data) return;
    if (!function_exists('alt_breadcrumbs_company_trail')) return;
    // Same trail the page prints visibly (includes/breadcrumbs.php).
    echo alt_breadcrumbs_jsonld(alt_breadcrumbs_company_trail(alt_company_directory_name($data) . ' layoffs', $data['url']));
}
add_action('wp_head', 'alt_company_directory_breadcrumbs', 21);

/**
 * ONE definition of "a source-linked canonical event", as a grouped subquery
 * keyed by company_key. Admission, the sitemap and the coverage report all read
 * it, so the count that admits a page, the count that indexes it and the count
 * we publish can never be three different numbers.
 *
 * `superset_of = 0` is part of the definition: a rollup row and the per-site
 * rows it absorbed are ONE event, and counting both was how a page could clear
 * a two-event floor on the strength of a single reconciled announcement.
 */
function alt_company_directory_supported_events_sql() {
    $layoffs = alt_db_table(); $events = alt_events_table(); $reports = alt_source_reports_table();
    return "SELECT l.company_key, COUNT(*) AS supported
              FROM $layoffs l
              INNER JOIN $events e ON e.id = l.event_id AND e.canonical_layoff_id = l.id
             WHERE l.event_id > 0 AND l.company_key <> '' AND l.superset_of = 0
               AND EXISTS (SELECT 1 FROM $reports r2 WHERE r2.event_id = l.event_id AND r2.source_url <> '')
             GROUP BY l.company_key";
}

/** The same count for ONE key, used by the admission validator. */
function alt_company_directory_supported_count($company_key) {
    global $wpdb;
    $layoffs = alt_db_table(); $events = alt_events_table(); $reports = alt_source_reports_table();
    return (int) $wpdb->get_var($wpdb->prepare(
        "SELECT COUNT(*) FROM $layoffs l
           INNER JOIN $events e ON e.id = l.event_id AND e.canonical_layoff_id = l.id
          WHERE l.company_key = %s AND l.event_id > 0 AND l.superset_of = 0
            AND EXISTS (SELECT 1 FROM $reports r2 WHERE r2.event_id = l.event_id AND r2.source_url <> '')",
        (string) $company_key));
}

/**
 * Promote the autopilot's own `noindex` admissions that now clear the floor.
 *
 * Only rows with admitted_by = 'autopilot' (set since 2.20.210): a row an
 * editor marked noindex, or one admitted before provenance was recorded, has
 * admitted_by = '' and is left alone. Counts come from the same
 * supported-events SQL the sitemap and the page use, so a promoted page is
 * exactly one the sitemap will list. Returns the promoted slugs.
 */
function alt_company_directory_promote_autopilot($floor, $limit = 500) {
    global $wpdb;
    $directory = alt_company_directory_table();
    $supported = alt_company_directory_supported_events_sql();
    $rows = $wpdb->get_results($wpdb->prepare(
        "SELECT d.id, d.slug FROM $directory d
           INNER JOIN ($supported) s ON s.company_key = d.company_key AND s.supported >= %d
          WHERE d.review_status = 'noindex' AND d.admitted_by = 'autopilot'
          ORDER BY d.id ASC LIMIT %d", (int) $floor, (int) $limit), ARRAY_A) ?: array();
    $now = current_time('mysql', true);
    $promoted = array();
    foreach ($rows as $row) {
        $wpdb->update($directory,
            array('review_status' => 'approved', 'reviewed_at' => $now, 'updated_at' => $now),
            array('id' => (int) $row['id']));
        if (!$wpdb->last_error) $promoted[] = (string) $row['slug'];
    }
    return $promoted;
}

function alt_company_directory_indexable_urls() {
    return array_keys(alt_company_directory_indexable_lastmods());
}

/**
 * url => latest entry date ('' when unknown) for every indexable employer
 * page. The sitemap prints the date as <lastmod> (SEO audit 2026-10-12 #2).
 */
function alt_company_directory_indexable_lastmods() {
    global $wpdb;
    $cache_key = 'alt_company_dir_sitemap_lm_' . md5((string) get_option('alt_data_ver', 1));
    $cached = get_transient($cache_key);
    if (is_array($cached)) return $cached;
    $directory = alt_company_directory_table();
    $supported = alt_company_directory_supported_events_sql();
    $floor = alt_company_directory_indexable_floor();
    // JOINED against the grouped counts, not a correlated subquery per directory
    // row. The old shape re-counted the whole evidence set once per approved
    // company; at 29 companies that was invisible and at thousands it is a
    // sitemap that times out on shared hosting.
    //
    // GROUP BY company_key so an alias pair contributes ONE url. The picked
    // slug matches alt_company_directory_canonical_slug()'s ordering, so the
    // sitemap and the 301 target can never disagree.
    $rows = $wpdb->get_results($wpdb->prepare(
        "SELECT SUBSTRING_INDEX(GROUP_CONCAT(d.slug ORDER BY CHAR_LENGTH(d.slug) ASC, d.id ASC), ',', 1) AS canon_slug,
                d.company_key AS company_key, MAX(d.updated_at) AS directory_updated
           FROM $directory d
           INNER JOIN ($supported) s ON s.company_key = d.company_key AND s.supported >= %d
          WHERE d.review_status = 'approved'
          GROUP BY d.company_key ORDER BY canon_slug ASC", $floor), ARRAY_A) ?: array();
    // CONTENT dates, not row updated_at (includes/company-content-date.php): a
    // bulk updated_at touch with no displayed change must not tell crawlers the
    // page changed. Falls back to the old per-row dates only if that include is
    // missing (FTPS upload race), so the sitemap never goes dateless.
    if (function_exists('alt_company_content_dates')) {
        $dates = alt_company_content_dates();
        $legacy = false;
    } else {
        $dates = function_exists('alt_sitemap_lastmod_by') ? alt_sitemap_lastmod_by('company_key') : array();
        $legacy = true;
    }
    $out = array();
    foreach ($rows as $r) {
        $out[alt_company_directory_url((string) $r['canon_slug'])] = $legacy
            ? alt_sitemap_max_date(array($dates[(string) $r['company_key']] ?? '', $r['directory_updated'] ?? ''))
            : (string) ($dates[(string) $r['company_key']] ?? '');
    }
    set_transient($cache_key, $out, 15 * MINUTE_IN_SECONDS);
    return $out;
}

/**
 * How far the employer index actually reaches, as public numbers. Published on
 * /company-directory so the coverage claim is checkable from outside without a
 * key, and so a stalled indexer shows up as a number rather than as pages
 * nobody notices are missing.
 */
function alt_company_directory_coverage() {
    global $wpdb;
    $cache_key = 'alt_company_dir_coverage_' . md5((string) get_option('alt_data_ver', 1));
    $cached = get_transient($cache_key);
    if (is_array($cached)) return $cached;
    $directory = alt_company_directory_table();
    $supported = alt_company_directory_supported_events_sql();
    $floor = alt_company_directory_indexable_floor();
    $row = $wpdb->get_row($wpdb->prepare(
        "SELECT COUNT(*) AS employers,
                SUM(s.supported >= %d) AS above_floor,
                SUM(d.company_key IS NOT NULL) AS mapped,
                SUM(d.review_status = 'approved') AS approved,
                SUM(d.review_status = 'noindex') AS noindexed,
                SUM(d.review_status = 'pending') AS pending
           FROM ($supported) s
           LEFT JOIN $directory d ON d.company_key = s.company_key", $floor), ARRAY_A) ?: array();
    $out = array(
        'employers_with_sourced_events' => (int) ($row['employers'] ?? 0),
        'employers_above_index_floor'   => (int) ($row['above_floor'] ?? 0),
        'employers_with_a_page'         => (int) ($row['approved'] ?? 0) + (int) ($row['noindexed'] ?? 0),
        'pages_indexable'               => count(alt_company_directory_indexable_urls()),
        'pages_noindexed'               => (int) ($row['noindexed'] ?? 0),
        'held_for_identity_review'      => (int) ($row['pending'] ?? 0),
        'employers_not_yet_indexed'     => (int) ($row['employers'] ?? 0) - (int) ($row['mapped'] ?? 0),
        'index_floor_events'            => $floor,
    );
    set_transient($cache_key, $out, 15 * MINUTE_IN_SECONDS);
    return $out;
}

/**
 * Self-served company sitemap. The production site's SEO plugin disables WP
 * core sitemaps (wp-sitemap.xml is 404; sitemap_index.xml is the real index),
 * so a core-sitemaps provider would silently never render. Instead the plugin
 * serves /company-layoffs-sitemap.xml itself and appends that URL to whichever
 * SEO plugin's sitemap index is active — the same defensive dual-hook pattern
 * as the robots/canonical/title filters above.
 */
function alt_company_directory_sitemap_url() { return home_url('/company-layoffs-sitemap.xml'); }
function alt_company_directory_register_sitemap_route() {
    add_rewrite_rule('^company-layoffs-sitemap\.xml$', 'index.php?alt_company_sitemap=1', 'top');
}
add_action('init', 'alt_company_directory_register_sitemap_route', 1);
function alt_company_directory_sitemap_query_vars($vars) { $vars[] = 'alt_company_sitemap'; return $vars; }
add_filter('query_vars', 'alt_company_directory_sitemap_query_vars');
function alt_company_directory_render_sitemap() {
    if ((string) get_query_var('alt_company_sitemap') === '') return;
    // Filtered HERE and not inside alt_company_directory_indexable_urls(),
    // which is also the source of the published `pages_indexable` coverage
    // figure: the browse hub is a way IN to the employer pages, not one of
    // them, and folding it into that count would overstate coverage by one.
    $lastmods = alt_company_directory_indexable_lastmods();
    $urls = apply_filters('alt_company_sitemap_urls', array_keys($lastmods));
    // A URL the filter added (the browse hub) changes whenever any employer does.
    $newest = function_exists('alt_sitemap_max_date') ? alt_sitemap_max_date(array_values($lastmods)) : '';
    if (!defined('DONOTCACHEPAGE')) define('DONOTCACHEPAGE', true);
    status_header(200);
    header('Content-Type: application/xml; charset=UTF-8');
    header('X-Robots-Tag: noindex, follow');
    echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n";
    echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' . "\n";
    foreach ($urls as $url) { echo alt_sitemap_url_line($url, $lastmods[$url] ?? $newest); }
    echo '</urlset>';
    exit;
}
add_action('template_redirect', 'alt_company_directory_render_sitemap', 0);
function alt_company_directory_sitemap_index_entry($xml) {
    // The browse hub is listed even when no employer clears the index floor.
    if (!function_exists('alt_company_index_url') && !alt_company_directory_indexable_urls()) return $xml;
    return $xml . '<sitemap><loc>' . esc_url(alt_company_directory_sitemap_url()) . '</loc></sitemap>' . "\n";
}
add_filter('wpseo_sitemap_index', 'alt_company_directory_sitemap_index_entry');
add_filter('rank_math/sitemap/index', 'alt_company_directory_sitemap_index_entry');
