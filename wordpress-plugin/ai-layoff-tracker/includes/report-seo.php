<?php
if (!defined('ABSPATH')) exit;

/**
 * SEO identity for the dated report pages.
 *
 * Every period report renders from ONE WordPress page via ?period=..., so the
 * SEO plugin canonicalised all of them to the bare /report/ URL: it told Google
 * that ~60 distinct, individually citable reports were duplicates of a single
 * page, and the only report URL in any sitemap was that base page. Net effect
 * before this file (audit 2026-07-28): the whole report archive was invisible
 * to search, including the evergreen "<Month> <Year> layoffs report" pages that
 * are the natural landing point for a reporter searching a past period.
 *
 * What this file does:
 *   - gives each month / quarter / year report a canonical URL of ITS OWN;
 *   - keeps weekly pulses out of the index (52 thin pages a year is exactly the
 *     mass-generated-doorway pattern that costs a domain its standing);
 *   - points the ?scope=us variant at its worldwide twin, so the same period
 *     never competes with itself;
 *   - publishes /layoff-reports-sitemap.xml and appends it to the active SEO
 *     plugin's sitemap index.
 *
 * The dual wpseo_/rank_math_ hooks mirror the company-directory file: whichever
 * SEO plugin is active, one of them is the live one and the other is inert.
 */

/** True only on the page that renders the [alt_report] shortcode. */
function alt_report_is_report_page() {
    if (!is_page()) return false;
    $id = get_queried_object_id();
    if (!$id) return false;
    // Compare permalinks rather than asking has_shortcode(): a shortcode that
    // arrives via a block, pattern or template part is invisible to a
    // post_content scan, and the page would silently lose its canonical.
    return trailingslashit(get_permalink($id))
        === trailingslashit(home_url('/ai-layoff-tracker/report/'));
}

/**
 * Classify the requested period.
 *
 * Returns array(kind, slug) where kind is one of:
 *   'archive'  the report index          -> indexable
 *   'year' | 'quarter' | 'month'         -> indexable, self-canonical
 *   'week'                               -> NOINDEX (thin, 52 a year)
 *   'current'                            -> the bare /report/ URL
 *   'invalid'                            -> NOINDEX (junk or future period)
 */
function alt_report_period_identity() {
    $view = isset($_GET['view']) ? sanitize_text_field(wp_unslash($_GET['view'])) : '';
    if ($view === 'archive') return array('kind' => 'archive', 'slug' => '');

    $raw = isset($_GET['period']) ? sanitize_text_field(wp_unslash($_GET['period'])) : '';
    if ($raw === '') return array('kind' => 'current', 'slug' => '');

    $now_y = (int) gmdate('Y');
    // Nothing beyond the current year can be a real report, and a crawler that
    // finds ?period=2031 must not mint an indexable empty page from it.
    if (preg_match('/^(\d{4})$/', $raw, $m)) {
        $y = (int) $m[1];
        return ($y >= 2015 && $y <= $now_y)
            ? array('kind' => 'year', 'slug' => $raw)
            : array('kind' => 'invalid', 'slug' => '');
    }
    if (preg_match('/^(\d{4})-(0[1-9]|1[0-2])$/', $raw, $m)) {
        $y = (int) $m[1]; $mo = (int) $m[2];
        $future = ($y > $now_y) || ($y === $now_y && $mo > (int) gmdate('n'));
        return ($y >= 2015 && !$future)
            ? array('kind' => 'month', 'slug' => $raw)
            : array('kind' => 'invalid', 'slug' => '');
    }
    if (preg_match('/^(\d{4})-Q([1-4])$/', $raw, $m)) {
        // Same rule as the month: a quarter that has not begun is not a report
        // (?period=2026-Q4 in September must not get a self-canonical).
        $y = (int) $m[1]; $q = (int) $m[2];
        $now_q = (int) ceil(((int) gmdate('n')) / 3);
        $future = ($y > $now_y) || ($y === $now_y && $q > $now_q);
        return ($y >= 2015 && !$future)
            ? array('kind' => 'quarter', 'slug' => $raw)
            : array('kind' => 'invalid', 'slug' => '');
    }
    if (preg_match('/^(\d{4})-W(0[1-9]|[1-4]\d|5[0-3])$/', $raw, $m)) {
        // ISO week-year/week, compared against the current ISO week.
        $y = (int) $m[1]; $w = (int) $m[2];
        $now_iy = (int) gmdate('o'); $now_w = (int) gmdate('W');
        $future = ($y > $now_iy) || ($y === $now_iy && $w > $now_w);
        return ($y >= 2015 && !$future)
            ? array('kind' => 'week', 'slug' => $raw)
            : array('kind' => 'invalid', 'slug' => '');
    }
    return array('kind' => 'invalid', 'slug' => '');
}

/** The canonical URL for the current report request (worldwide scope always). */
function alt_report_canonical_url() {
    $base = home_url('/ai-layoff-tracker/report/');
    $id = alt_report_period_identity();
    // ?scope=us is deliberately dropped: the US cut of a period is a filtered
    // view of the same report, so it consolidates into the worldwide URL rather
    // than competing with it for the same query.
    switch ($id['kind']) {
        case 'archive':
        case 'year':
        case 'quarter':
        case 'month':   return alt_report_clean_url($id['kind'], $id['slug']);
        case 'current': return alt_report_clean_url('month', alt_report_default_month());
        default:        return $base;   // week, invalid
    }
}

function alt_report_default_month() {
    return gmdate('Y-m', strtotime(gmdate('Y-m-01') . ' -1 day UTC'));
}

/**
 * PURE apart from home_url. The clean path for an indexable report:
 * /report/archive/, /report/2023/, /report/2023-Q1/, /report/2023-01/.
 *
 * SEO audit 2026-10-12 #4: the sitemap listed ?period= and ?view= URLs, which
 * search engines crawl and index poorly. The old query URLs 301 here
 * (alt_report_redirect_query_url) and the canonical names this path.
 */
function alt_report_clean_url($kind, $slug = '') {
    $base = home_url('/ai-layoff-tracker/report/');
    if ($kind === 'archive') return $base . 'archive/';
    if (!alt_report_clean_slug_ok((string) $slug)) return $base;
    return $base . $slug . '/';
}

/** PURE. A slug the clean-path route accepts: YYYY, YYYY-QN or YYYY-MM. */
function alt_report_clean_slug_ok($slug) {
    return (bool) preg_match('/^\d{4}(?:-Q[1-4]|-(?:0[1-9]|1[0-2]))?$/', (string) $slug);
}

/**
 * The clean paths route to the same WordPress page and hand the period to the
 * template through $_GET, which is what the template and every SEO filter in
 * this file already read. One source of truth, no second parser.
 */
add_action('init', function () {
    add_rewrite_rule('^ai-layoff-tracker/report/(archive|\d{4}(?:-Q[1-4]|-(?:0[1-9]|1[0-2]))?)/?$',
        'index.php?pagename=ai-layoff-tracker/report&alt_rpath=$matches[1]', 'top');
}, 1);
add_filter('query_vars', function ($vars) { $vars[] = 'alt_rpath'; return $vars; });
add_action('parse_request', function ($wp) {
    $p = isset($wp->query_vars['alt_rpath']) ? (string) $wp->query_vars['alt_rpath'] : '';
    if ($p === '') return;
    if ($p === 'archive') { $_GET['view'] = 'archive'; unset($_GET['period']); }
    elseif (alt_report_clean_slug_ok($p)) { $_GET['period'] = $p; unset($_GET['view']); }
});
// WordPress would otherwise "correct" /report/2023/ back to the page's permalink.
add_filter('redirect_canonical', function ($redirect) {
    return ((string) get_query_var('alt_rpath') !== '') ? false : $redirect;
});

/**
 * PURE. Where a query-string report URL should 301 to, or '' to leave it.
 * Only the bare ?period= / ?view=archive forms move; anything with another
 * key (?scope=us, utm tags) stays put and canonicalises to the clean path.
 */
function alt_report_query_redirect_target($get, $kind, $slug) {
    if (!is_array($get) || !$get) return '';
    $keys = array_keys($get);
    sort($keys);
    if ($keys !== array('period') && $keys !== array('view')) return '';
    if (!in_array($kind, array('archive', 'year', 'quarter', 'month'), true)) return '';
    return alt_report_clean_url($kind, $slug);
}

function alt_report_redirect_query_url() {
    if ((string) get_query_var('alt_rpath') !== '' || !alt_report_is_report_page()) return;
    $id = alt_report_period_identity();
    $to = alt_report_query_redirect_target($_GET, $id['kind'], $id['slug']);
    if ($to === '') return;
    wp_safe_redirect($to, 301);
    exit;
}
add_action('template_redirect', 'alt_report_redirect_query_url', 1);

function alt_report_filter_canonical($canonical) {
    if (!alt_report_is_report_page()) return $canonical;
    return alt_report_canonical_url();
}
add_filter('wpseo_canonical', 'alt_report_filter_canonical');
add_filter('rank_math/frontend/canonical', 'alt_report_filter_canonical');
add_filter('get_canonical_url', function ($canonical, $post) {
    return (int) $post->ID === (int) get_queried_object_id()
        ? alt_report_filter_canonical($canonical) : $canonical;
}, 10, 2);

/** A calendar slot needs at least one dated event before it can enter the index. */
function alt_report_is_noindex($id, $months = null) {
    if ($id['kind'] === 'week' || $id['kind'] === 'invalid') return true;
    if ($id['kind'] === 'archive') return false;
    $months = $months ?? (function_exists('alt_report_months_lastmod') ? alt_report_months_lastmod() : alt_sitemap_lastmod_by('month'));
    if ($id['kind'] === 'month' || $id['kind'] === 'current') {
        $slug = $id['kind'] === 'current' ? alt_report_default_month() : $id['slug'];
        return !isset($months[$slug]);
    }
    $year = substr($id['slug'], 0, 4);
    $first = $id['kind'] === 'quarter' ? ((int) substr($id['slug'], -1) - 1) * 3 + 1 : 1;
    $last = $id['kind'] === 'quarter' ? $first + 2 : 12;
    for ($month = $first; $month <= $last; $month++) {
        if (isset($months[sprintf('%s-%02d', $year, $month)])) return false;
    }
    return true;
}

/** The bare report page canonicalizes to a dated report in our sitemap. */
function alt_report_native_sitemap_entry($entry) {
    if (($entry['loc'] ?? '') === home_url('/ai-layoff-tracker/report/')) return false;
    return $entry;
}
add_filter('wpseo_sitemap_entry', 'alt_report_native_sitemap_entry');
add_filter('rank_math/sitemap/entry', 'alt_report_native_sitemap_entry');

function alt_report_filter_robots($robots) {
    if (!alt_report_is_report_page()) return $robots;
    if (alt_report_is_noindex(alt_report_period_identity())) {
        return array('noindex' => 'noindex', 'follow' => 'follow');
    }
    return $robots;
}
add_filter('rank_math/frontend/robots', 'alt_report_filter_robots');
// Yoast passes a plain string here, not Rank Math's keyed array.
add_filter('wpseo_robots', function ($robots) {
    if (!alt_report_is_report_page()) return $robots;
    return alt_report_is_noindex(alt_report_period_identity()) ? 'noindex, follow' : $robots;
});
add_filter('wp_robots', function ($robots) {
    if (!alt_report_is_report_page() || !alt_report_is_noindex(alt_report_period_identity())) return $robots;
    unset($robots['index'], $robots['nofollow']);
    $robots['noindex'] = true;
    $robots['follow'] = true;
    return $robots;
});

/**
 * Core owns the canonical and robots tags. Supply the missing description
 * when neither supported SEO plugin owns the head.
 */
function alt_report_head_fallback() {
    if (!alt_report_is_report_page()) return;
    if (defined('WPSEO_VERSION') || class_exists('RankMath')) return;
    $desc = alt_report_seo_description('');
    if ($desc !== '') echo '<meta name="description" content="' . esc_attr($desc) . '" />' . "\n";
}
add_action('wp_head', 'alt_report_head_fallback', 1);

/** Human label for a period slug: "June 2026", "Q2 2026", "2025". */
function alt_report_period_label($id) {
    static $months = array(1=>'January','February','March','April','May','June',
        'July','August','September','October','November','December');
    $slug = $id['slug'];
    switch ($id['kind']) {
        case 'year':    return $slug;
        case 'quarter': return substr($slug, 5) . ' ' . substr($slug, 0, 4);
        case 'month':   return $months[(int) substr($slug, 5, 2)] . ' ' . substr($slug, 0, 4);
        case 'week':    return 'Week ' . substr($slug, 6) . ', ' . substr($slug, 0, 4);
    }
    return '';
}

/**
 * Per-period title and description.
 *
 * Every dated report used to serve the SAME title, "Monthly Job Cuts Report" —
 * wrong on the quarterly and yearly ones, and identical across ~60 URLs, which
 * is the fastest way to have a whole archive filed as duplicates. Making those
 * URLs indexable without fixing this would have made the problem bigger, not
 * smaller.
 */
function alt_report_seo_title($title) {
    if (!alt_report_is_report_page()) return $title;
    $id = alt_report_period_identity();
    if ($id['kind'] === 'current') $id = array('kind' => 'month', 'slug' => alt_report_default_month());
    $us = (isset($_GET['scope']) && $_GET['scope'] === 'us') ? 'US ' : '';
    $label = alt_report_period_label($id);
    switch ($id['kind']) {
        case 'archive':
            return 'Layoff Reports Archive: Every Month, Quarter and Year';
        case 'year':
            // Query-led (SEO probe 2026-12-13: "layoffs 2026" sat on page 2).
            // Starts with the words people type; the H1 is the text before ': '.
            return $us . 'Layoffs ' . $label . ': Verified Job Cuts by Company';
        case 'quarter':
        case 'month':
            return $label . ' ' . $us . 'Layoffs Report: Verified Job Cuts';
        case 'week':
            return $label . ' ' . $us . 'Layoffs: Weekly Pulse';
    }
    return $title;
}
add_filter('rank_math/frontend/title', 'alt_report_seo_title', 5);
add_filter('wpseo_title', 'alt_report_seo_title', 5);
add_filter('document_title_parts', function ($parts) {
    $title = alt_report_seo_title('');
    return $title === '' ? $parts : array('title' => $title);
}, 5);

function alt_report_seo_description($desc) {
    if (!alt_report_is_report_page()) return $desc;
    $id = alt_report_period_identity();
    if ($id['kind'] === 'current') $id = array('kind' => 'month', 'slug' => alt_report_default_month());
    $label = alt_report_period_label($id);
    if ($id['kind'] === 'archive') {
        return 'Every AskTheRecruiter job cuts report by month, quarter and year: '
             . 'citable pages built from documented layoffs, each figure linked to its source.';
    }
    if ($label === '') return $desc;
    $scope = (($_GET['scope'] ?? '') === 'us') ? 'US ' : '';
    return alt_seo_cap_description('Verified ' . $scope . 'job cuts in ' . $label
         . ' by company and industry, plus AI-attributed layoffs. Follow each figure to the records behind it.', 154);
}
add_filter('rank_math/frontend/description', 'alt_report_seo_description', 5);
add_filter('wpseo_metadesc', 'alt_report_seo_description', 5);

/**
 * PURE (given the clock). The last $n COMPLETE months as [url, label], newest
 * first (2.20.265). Search Console, 2026-10-15: /report/2026-09/ was "URL is
 * unknown to Google" a fortnight after the month closed, although it sat in
 * the reports sitemap. Nothing on the hub linked to a dated report, so the
 * hub (the page Google crawls most) now links the latest months, and the same
 * list goes into the daily IndexNow submission.
 */
function alt_report_latest_months($n = 3, $now = null) {
    $now = ($now === null) ? time() : (int) $now;
    $y = (int) gmdate('Y', $now);
    $m = (int) gmdate('n', $now);
    $out = array();
    for ($i = 0; $i < $n; $i++) {
        $m--;
        if ($m < 1) { $m = 12; $y--; }
        if ($y < 2023) break;
        $slug = sprintf('%04d-%02d', $y, $m);
        $out[] = array(alt_report_clean_url('month', $slug),
                       alt_report_period_label(array('kind' => 'month', 'slug' => $slug)));
    }
    return $out;
}

/**
 * The archive hub and every routable calendar period with data. The archive
 * UI starts at 2023, but the canonical report routes accept dates from 2015.
 */
function alt_report_indexable_urls($months) {
    $urls = array(alt_report_clean_url('archive'));
    $now_y = (int) gmdate('Y');
    $now_m = (int) gmdate('n');
    for ($y = 2015; $y <= $now_y; $y++) {
        if (!alt_report_is_noindex(array('kind' => 'year', 'slug' => (string) $y), $months)) {
            $urls[] = alt_report_clean_url('year', (string) $y);
        }
        $m_hi = ($y === $now_y) ? $now_m : 12;
        for ($q = 1; $q <= (int) ceil($m_hi / 3); $q++) {
            $slug = sprintf('%04d-Q%d', $y, $q);
            if (!alt_report_is_noindex(array('kind' => 'quarter', 'slug' => $slug), $months)) {
                $urls[] = alt_report_clean_url('quarter', $slug);
            }
        }
        for ($m = 1; $m <= $m_hi; $m++) {
            $slug = sprintf('%04d-%02d', $y, $m);
            if (!alt_report_is_noindex(array('kind' => 'month', 'slug' => $slug), $months)) {
                $urls[] = alt_report_clean_url('month', $slug);
            }
        }
    }
    return $urls;
}

/**
 * PURE. A report URL's lastmod: the latest entry date among the months it
 * covers ($months is 'YYYY-MM' => date). The archive hub covers every month.
 */
function alt_report_url_lastmod($url, $months) {
    if (!preg_match('#/report/([^/]+)/$#', (string) $url, $m)) return '';
    $slug = $m[1];
    $pick = array();
    foreach ((array) $months as $ym => $d) {
        $ym = (string) $ym;
        if ($slug === 'archive' || $ym === $slug || substr($ym, 0, 4) === $slug) { $pick[] = $d; continue; }
        if (preg_match('/^(\d{4})-Q([1-4])$/', $slug, $q) && substr($ym, 0, 4) === $q[1]) {
            $mo = (int) substr($ym, 5, 2);
            if ((int) ceil($mo / 3) === (int) $q[2]) $pick[] = $d;
        }
    }
    return alt_sitemap_max_date($pick);
}

function alt_report_sitemap_url() { return home_url('/layoff-reports-sitemap.xml'); }
add_action('init', function () {
    add_rewrite_rule('^layoff-reports-sitemap\.xml$', 'index.php?alt_report_sitemap=1', 'top');
}, 1);
add_filter('query_vars', function ($vars) { $vars[] = 'alt_report_sitemap'; return $vars; });

// FTP deploys never fire an activation hook, so a brand-new rewrite rule would
// 404 until something else happened to flush. Flush once per version, guarded
// by its own option so this does not depend on another module doing it.
add_action('init', function () {
    if (get_option('alt_report_rewrite_version') === ALT_VERSION) return;
    alt_request_rewrite_flush();
    update_option('alt_report_rewrite_version', ALT_VERSION, false);
}, 99);

function alt_report_render_sitemap() {
    if ((string) get_query_var('alt_report_sitemap') === '') return;
    if (!defined('DONOTCACHEPAGE')) define('DONOTCACHEPAGE', true);
    status_header(200);
    header('Content-Type: application/xml; charset=UTF-8');
    header('X-Robots-Tag: noindex, follow');
    echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n";
    echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' . "\n";
    $months = function_exists('alt_report_months_lastmod') ? alt_report_months_lastmod() : alt_sitemap_lastmod_by('month');
    foreach (alt_report_indexable_urls($months) as $url) {
        echo alt_sitemap_url_line($url, alt_report_url_lastmod($url, $months));
    }
    echo '</urlset>';
    exit;
}
add_action('template_redirect', 'alt_report_render_sitemap', 0);

function alt_report_sitemap_index_entry($xml) {
    return $xml . '<sitemap><loc>' . esc_url(alt_report_sitemap_url()) . '</loc></sitemap>' . "\n";
}
add_filter('wpseo_sitemap_index', 'alt_report_sitemap_index_entry');
add_filter('rank_math/sitemap/index', 'alt_report_sitemap_index_entry');

/**
 * Visible H1 for dated reports. The theme's post-title block printed the page
 * name "Monthly Job Cuts Report" as the H1 on every archive, year, quarter,
 * month and week URL while each <title> named its own period (2026-10-13). The
 * H1 is now the head of that period's title ("Q1 2026 Layoffs Report"), only
 * for the queried report page itself, so menus and other posts are untouched.
 */
function alt_report_heading_text() {
    $title = alt_report_seo_title('');
    if ($title === '') return '';
    $cut = strpos($title, ': ');
    return $cut === false ? $title : substr($title, 0, $cut);
}
function alt_report_filter_post_title($title, $post_id = 0) {
    if (is_admin() || !$post_id || (int) $post_id !== (int) get_queried_object_id()) return $title;
    if (!alt_report_is_report_page()) return $title;
    $h = alt_report_heading_text();
    return $h === '' ? $title : esc_html($h);
}
add_filter('the_title', 'alt_report_filter_post_title', 10, 2);

/**
 * PURE. Key points and a short FAQ for one report period, from the figures the
 * report card already prints (effective-date basis, named in the copy). A figure
 * that is 0 or missing drops its sentence; it is never printed as 0. $d keys:
 * label, kind, us (bool), jobs, entries, countries, ai_jobs, ai_pct, delta
 * (int or null), prev_label, top_company, top_jobs, top_industry.
 */
function alt_report_key_points($d) {
    $nf = function ($v) { return number_format((float) $v); };
    $label = (string) ($d['label'] ?? '');
    $scope = !empty($d['us']) ? 'US' : 'worldwide';
    $jobs = (int) ($d['jobs'] ?? 0); $entries = (int) ($d['entries'] ?? 0);
    if ($label === '' || $jobs <= 0 || $entries <= 0) return null;
    $ai = (int) ($d['ai_jobs'] ?? 0);
    $points = array();
    $points[] = $nf($jobs) . ' documented job cuts across ' . $nf($entries) . ' layoff entries, ' . $scope . ', in ' . $label . ', counted by effective date.';
    if (!empty($d['countries']) && empty($d['us'])) $points[] = 'Entries come from ' . $nf($d['countries']) . ' countries.';
    if ($ai > 0) $points[] = $nf($ai) . ' of those job cuts (' . (int) ($d['ai_pct'] ?? 0) . '%) were attributed to AI or automation in the cited sources.';
    else $points[] = 'No documented cut in this period was attributed to AI or automation.';
    if (($d['delta'] ?? null) !== null && !empty($d['prev_label'])) {
        $dl = (int) $d['delta'];
        $points[] = ($dl === 0 ? 'Level with ' : abs($dl) . '% ' . ($dl > 0 ? 'above ' : 'below ')) . $d['prev_label'] . '.';
    }
    if (!empty($d['top_company']) && (int) ($d['top_jobs'] ?? 0) > 0)
        $points[] = 'Largest single cut: ' . $d['top_company'] . ', ' . $nf($d['top_jobs']) . ' jobs.';
    if (!empty($d['top_industry'])) $points[] = 'Most affected industry by jobs cut: ' . $d['top_industry'] . '.';

    $faq = array(
        array('How many layoffs were there in ' . $label . '?',
            'The tracker records ' . $nf($jobs) . ' documented job cuts across ' . $nf($entries) . ' entries ' . ($scope === 'US' ? 'in the United States' : 'worldwide') . ' for ' . $label . ', counted by effective date. Each entry links to the filing, WARN notice or report behind it.'),
        array('How many job cuts in ' . $label . ' did the tracker attribute to AI?',
            ($ai > 0
                ? $nf($ai) . ' job cuts in ' . $label . ' were attributed to AI or automation in the cited sources. '
                : 'No documented cut in ' . $label . ' was attributed to AI or automation. ')
            . 'We count a cut as AI-attributed only when the company, its filing or a named report gives AI or automation as a reason. That records what the source said, not that AI caused the cut.'),
        array('Where does this data come from?',
            'SEC 8-K filings, US state WARN notices, the European Restructuring Monitor and named news reports. The methodology page explains how each entry is checked and counted.'),
    );
    return array('points' => $points, 'faq' => $faq);
}

/** PURE. The visible block and its FAQPage JSON-LD, from the same strings. */
function alt_report_key_points_html($c) {
    if (!$c) return '';
    $li = '';
    foreach ($c['points'] as $p) $li .= '<li>' . esc_html($p) . '</li>';
    $qa = '';
    $main = array();
    foreach ($c['faq'] as $f) {
        $qa .= '<h3 style="font-size:1.05em;margin:16px 0 4px">' . esc_html($f[0]) . '</h3><p style="margin:0">' . esc_html($f[1]) . '</p>';
        $main[] = array('@type' => 'Question', 'name' => $f[0], 'acceptedAnswer' => array('@type' => 'Answer', 'text' => $f[1]));
    }
    $ld = array('@context' => 'https://schema.org', '@type' => 'FAQPage', 'mainEntity' => $main);
    return '<section class="alt-report-keypoints" aria-label="Key points" style="margin:24px 0 8px">'
        . '<h2>Key points</h2><ul>' . $li . '</ul>'
        . '<h2>Common questions</h2>' . $qa
        . '<script type="application/ld+json">' . wp_json_encode($ld, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG) . '</script>'
        . '</section>';
}
