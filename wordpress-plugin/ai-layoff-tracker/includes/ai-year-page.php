<?php
/**
 * /ai-layoffs-2026/ : the one page for "AI layoffs <year>".
 *
 * WHY ONE PAGE AND NOT A FACET: the facet pages are one-per-place-or-sector and
 * their counts, floor and intro are built around that. "AI layoffs this year"
 * is a single cross-cut, so it is a small module of its own that reads the same
 * rows the yearly report reads.
 *
 * BASIS, stated on the page: effective date, documented entries only (announced=0),
 * and "AI" means the strict ai_explicit flag: the EMPLOYER attributed the cuts to
 * AI. That is the same population as the yearly report's AI figure, so the two
 * pages cannot disagree. The title and meta description carry no totals (owner
 * ruling 2026-12-13); the numbers live in the page body with their basis.
 */
if (!defined('ABSPATH')) exit;

/** PURE. The year the page is about. */
function alt_ai_year_value($now = null) { return (int) gmdate('Y', $now === null ? time() : $now); }

/** PURE. Query-led title, no totals. */
function alt_ai_year_title($year) { return 'AI Layoffs ' . (int) $year . ': Job Cuts by Company and Industry'; }

/** PURE. Meta description, no totals. */
function alt_ai_year_description($year) {
    return 'Layoffs in ' . (int) $year . ' that the tracker classifies as AI-related, by company and industry. '
         . 'Check the linked filings, notices and reports.';
}

/**
 * PURE. The years that have a page: 2026 (the first full record), every year
 * since, and the NEXT year, so the new year's page is live and linked before
 * 1 January and simply starts filling. Older years stay at their own address as
 * a year archive; none is ever redirected away.
 */
function alt_ai_years($now = null) {
    return range(2026, alt_ai_year_value($now) + 1);
}

/** PURE. 'archive' (year over), 'current', or 'upcoming' (not started). */
function alt_ai_year_status($year, $now = null) {
    $cur = alt_ai_year_value($now);
    return (int) $year < $cur ? 'archive' : ((int) $year > $cur ? 'upcoming' : 'current');
}

/** PURE. Canonical path piece; defaults to the current year. */
function alt_ai_year_url($year = null) {
    return home_url('/ai-layoffs-' . ($year === null ? alt_ai_year_value() : (int) $year) . '/');
}

/** PURE. Indexable only with a real list to show: ten AI-attributed entries. */
function alt_ai_year_indexable($entries) { return (int) $entries >= 10; }

/**
 * PURE. The lead paragraph, built from the figures. A zero drops its sentence.
 * $d keys: year, entries, jobs, verified_jobs.
 */
function alt_ai_year_intro(array $d) {
    $y = (int) $d['year'];
    $entries = (int) ($d['entries'] ?? 0);
    $jobs = (int) ($d['jobs'] ?? 0);
    $verified = (int) ($d['verified_jobs'] ?? 0);
    $out = array();
    if ($entries > 0 && $jobs > 0) {
        $out[] = 'The tracker classifies ' . number_format($entries) . ($entries === 1 ? ' documented layoff entry' : ' documented layoff entries')
            . ' as AI-attributed so far in ' . $y . ', covering ' . number_format($jobs) . ' jobs.';
    }
    if ($jobs > 0 && $verified > 0) {
        $share = 100 * $jobs / $verified;
        $out[] = 'That is ' . ($share < 1 ? 'less than 1' : round($share)) . '% of the ' . number_format($verified)
            . ' jobs in all documented ' . $y . ' entries.';
    }
    $out[] = 'Counts use effective dates and the tracker’s strict AI category. Check each linked source to see who cited AI or automation.';
    return implode(' ', $out);
}

/** The figures, from the same SQL basis as the yearly report. Cached per data version. */
function alt_ai_year_data($year = null) {
    $year = $year === null ? alt_ai_year_value() : (int) $year;
    $key = 'alt_ai_year_' . md5(ALT_VERSION . '|' . get_option('alt_data_ver', 1) . '|' . $year);
    $cached = get_transient($key);
    if (is_array($cached)) return $cached;
    global $wpdb;
    $t = alt_db_table();
    $from = sprintf('%04d-01-01', $year);
    // A finished year ends on 31 Dec; the running year on today; a year that has
    // not started has an empty window (its first day only).
    $status = alt_ai_year_status($year);
    $to = $status === 'archive' ? sprintf('%04d-12-31', $year) : ($status === 'upcoming' ? $from : gmdate('Y-m-d'));
    $base = "superset_of=0 AND announced=0 AND layoff_date BETWEEN %s AND %s";
    $tot = $wpdb->get_row($wpdb->prepare(
        "SELECT COUNT(*) entries, COALESCE(SUM(job_count),0) jobs, MAX(layoff_date) max_date
         FROM $t WHERE $base AND ai_explicit=1", $from, $to), ARRAY_A) ?: array();
    $all = (int) $wpdb->get_var($wpdb->prepare(
        "SELECT COALESCE(SUM(job_count),0) FROM $t WHERE $base", $from, $to));
    $rows = $wpdb->get_results($wpdb->prepare(
        "SELECT company, job_count, layoff_date, country, industry, source_url
         FROM $t WHERE $base AND ai_explicit=1 AND job_count > 0
         ORDER BY job_count DESC, id DESC LIMIT 25", $from, $to), ARRAY_A) ?: array();
    $inds = $wpdb->get_results($wpdb->prepare(
        "SELECT industry, COUNT(*) entries, SUM(job_count) jobs
         FROM $t WHERE $base AND ai_explicit=1 AND industry <> ''
         GROUP BY industry ORDER BY jobs DESC LIMIT 8", $from, $to), ARRAY_A) ?: array();
    $data = array(
        'year' => $year, 'from' => $from, 'to' => $to,
        'entries' => (int) ($tot['entries'] ?? 0), 'jobs' => (int) ($tot['jobs'] ?? 0),
        'verified_jobs' => $all, 'max_date' => (string) ($tot['max_date'] ?? ''),
        'rows' => $rows, 'industries' => $inds,
        'url' => alt_ai_year_url($year), 'status' => $status,
    );
    $data['indexable'] = alt_ai_year_indexable($data['entries']);
    set_transient($key, $data, 30 * MINUTE_IN_SECONDS);
    return $data;
}

function alt_ai_year_is_request() { return (string) get_query_var('alt_ai_year') !== ''; }

/** The year of a page request (the rewrite rule only matches listed years), or 0 for the sitemap. */
function alt_ai_year_requested() {
    $v = (string) get_query_var('alt_ai_year');
    return ctype_digit($v) && in_array((int) $v, alt_ai_years(), true) ? (int) $v : 0;
}

function alt_ai_year_current() {
    $year = alt_ai_year_requested();
    if (!$year) return null;
    if (!array_key_exists('alt_ai_year_current', $GLOBALS)) $GLOBALS['alt_ai_year_current'] = alt_ai_year_data($year);
    return $GLOBALS['alt_ai_year_current'];
}

add_action('init', function () {
    add_rewrite_rule('^ai-layoffs-(' . implode('|', alt_ai_years()) . ')/?$', 'index.php?alt_ai_year=$matches[1]', 'top');
    add_rewrite_rule('^layoff-ai-year-sitemap\.xml$', 'index.php?alt_ai_year=sitemap', 'top');
}, 1);
add_filter('query_vars', function ($vars) { $vars[] = 'alt_ai_year'; return $vars; });
add_action('init', function () {
    // Version AND year: the rule names the year, so New Year must re-register it.
    $mark = ALT_VERSION . '|' . alt_ai_year_value();
    if (get_option('alt_ai_year_rewrite_version') === $mark) return;
    alt_request_rewrite_flush();
    update_option('alt_ai_year_rewrite_version', $mark, false);
}, 99);

add_filter('template_include', function ($template) {
    if (!alt_ai_year_is_request() || (string) get_query_var('alt_ai_year') === 'sitemap') return $template;
    $custom = ALT_PLUGIN_DIR . 'templates/page-ai-year.php';
    return file_exists($custom) ? $custom : $template;
});

/* ---- SEO head ---- */
function alt_ai_year_title_filter($title) {
    return alt_ai_year_requested() ? alt_ai_year_title(alt_ai_year_requested()) : $title;
}
add_filter('wpseo_title', 'alt_ai_year_title_filter', 5);
add_filter('rank_math/frontend/title', 'alt_ai_year_title_filter', 5);
add_filter('document_title_parts', function ($parts) {
    return alt_ai_year_requested() ? array('title' => alt_ai_year_title(alt_ai_year_requested())) : $parts;
}, 5);
function alt_ai_year_desc_filter($desc) {
    return alt_ai_year_requested()
        ? alt_seo_cap_description(alt_ai_year_description(alt_ai_year_requested()), 154) : $desc;
}
add_filter('wpseo_metadesc', 'alt_ai_year_desc_filter', 5);
add_filter('rank_math/frontend/description', 'alt_ai_year_desc_filter', 5);

function alt_ai_year_noindex() {
    $d = alt_ai_year_current();
    return $d && !$d['indexable'];
}
add_filter('wp_robots', function ($robots) { if (alt_ai_year_noindex()) $robots['noindex'] = true; return $robots; });
add_filter('wpseo_robots', function ($r) { return alt_ai_year_noindex() ? 'noindex,follow' : $r; });
add_filter('rank_math/frontend/robots', function ($r) { return alt_ai_year_noindex() ? array('noindex', 'follow') : $r; });
function alt_ai_year_canonical($canonical) {
    $d = alt_ai_year_current();
    return $d ? ($d['indexable'] ? $d['url'] : false) : $canonical;
}
add_filter('wpseo_canonical', 'alt_ai_year_canonical');
add_filter('rank_math/frontend/canonical', 'alt_ai_year_canonical');
add_action('wp_head', function () {
    $d = alt_ai_year_current();
    if (!$d || defined('WPSEO_VERSION') || class_exists('RankMath')) return;
    echo '<meta name="description" content="' . esc_attr(alt_ai_year_description($d['year'])) . '" />' . "\n";
    echo $d['indexable'] ? '<link rel="canonical" href="' . esc_url($d['url']) . '" />' . "\n"
                         : '<meta name="robots" content="noindex, follow" />' . "\n";
}, 1);
add_action('wp_head', function () {
    $d = alt_ai_year_current();
    if (!$d || !function_exists('alt_breadcrumbs_jsonld')) return;
    echo alt_breadcrumbs_jsonld(alt_ai_year_trail($d));
}, 21);

/** PURE. Blog > AI Layoff Tracker > AI layoffs <year>. */
function alt_ai_year_trail(array $d) {
    return array_merge(alt_breadcrumbs_root(), array(
        array('name' => 'AI layoffs ' . (int) $d['year'], 'url' => (string) $d['url']),
    ));
}

/* ---- Sitemap (one URL, only when indexable) ---- */
function alt_ai_year_sitemap_url() { return home_url('/layoff-ai-year-sitemap.xml'); }
add_action('template_redirect', function () {
    if ((string) get_query_var('alt_ai_year') !== 'sitemap') return;
    if (!defined('DONOTCACHEPAGE')) define('DONOTCACHEPAGE', true);
    status_header(200);
    header('Content-Type: application/xml; charset=UTF-8');
    header('X-Robots-Tag: noindex, follow');
    echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n" . '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' . "\n";
    foreach (alt_ai_years() as $year) {
        $d = alt_ai_year_data($year);
        if ($d['indexable']) echo alt_sitemap_url_line($d['url'], $d['max_date']);
    }
    echo '</urlset>';
    exit;
}, 0);
function alt_ai_year_sitemap_index_entry($xml) {
    $any = false;
    foreach (alt_ai_years() as $year) { if (alt_ai_year_data($year)['indexable']) { $any = true; break; } }
    return $any ? $xml . '<sitemap><loc>' . esc_url(alt_ai_year_sitemap_url()) . '</loc></sitemap>' . "\n" : $xml;
}
add_filter('wpseo_sitemap_index', 'alt_ai_year_sitemap_index_entry');
add_filter('rank_math/sitemap/index', 'alt_ai_year_sitemap_index_entry');
