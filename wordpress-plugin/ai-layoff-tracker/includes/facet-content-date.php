<?php
/**
 * HONEST DATES FOR COUNTRY, STATE AND INDUSTRY PAGES: the facets sitemap lastmod,
 * the visible "Last updated" line and the Dataset dateModified read one date per
 * page, and a bulk `updated_at` touch does not move it.
 *
 * WHY (SEO and GEO thread, 2026-12-26). /layoff-facets-sitemap.xml dated 67 of
 * its 110 URLs 2026-12-25 (the sitemap read MAX(updated_at-first) per value),
 * while the pages printed the site-wide write stamp, so three sources named
 * three dates. Same fix as company pages (includes/company-content-date.php)
 * and report pages (includes/report-content-date.php): per page a signature of
 * the displayed row fields plus whether each row is announced, and the date
 * that signature last changed. The first sighting uses the newest honest
 * content date, never "now". updated_at is deliberately not in the signature.
 *
 * Industry x place pages (facet-combo-pages.php) keep the site-wide stamp and
 * carry no sitemap lastmod; they are not read here.
 *
 * STATE KEY IS VERSIONED (_v2): the signature format changed in 2.20.508 (sourced
 * population plus retained sources). Reusing the 2.20.507 option would read every
 * old signature as a content change and re-date every page to the deploy day, so
 * the new format starts from its own state, whose first sighting is the honest
 * content date. Change the suffix whenever the signature format changes.
 *
 * FAILURE: an unreadable query returns array() and is not stored. Callers then
 * print no lastmod and fall back to the site-wide stamp, never an empty
 * "noindex" style answer.
 */

/** dimension => stored column. Fixed list: nothing user-supplied reaches SQL. */
function alt_facet_content_columns() {
    return array('country' => 'country', 'state' => 'state', 'industry' => 'industry');
}

/** 'dim:value' => 'Y-m-d' for every country, state and industry value that has rows. */
function alt_facet_content_dates_all() {
    static $memo = null;
    if ($memo !== null) return $memo;
    if (!function_exists('alt_company_content_sig_expr') || !function_exists('alt_company_content_dates_apply')) {
        return $memo = array();
    }
    global $wpdb;
    $ckey = 'alt_facet_content_dates_' . md5((string) get_option('alt_data_ver', 1));
    $cached = get_transient($ckey);
    if (is_array($cached) && $cached) return $memo = $cached;
    $table = alt_db_table();
    $events = alt_events_table();
    $reports = alt_source_reports_table();
    $expr = alt_company_content_sig_expr('l');
    // The page's own population: alt_facet_query_params() asks for sourced=1 and
    // exclude_supersets=1 (see the sourced gate in alt_api_query's where builder).
    $scope = "l.superset_of = 0 AND l.event_id > 0"
        . " AND EXISTS (SELECT 1 FROM $events alt_e WHERE alt_e.id = l.event_id AND alt_e.canonical_layoff_id = l.id)"
        . " AND EXISTS (SELECT 1 FROM $reports alt_r WHERE alt_r.event_id = l.event_id AND alt_r.source_url <> '')";
    $computed = array();
    foreach (alt_facet_content_columns() as $dim => $col) {
        $wpdb->last_error = '';
        $rows = $wpdb->get_results(
            "SELECT l.$col AS k, COUNT(*) AS n, SUM($expr) AS sig,
                    SUM(CRC32(CONCAT(l.id, ':', IFNULL(l.announced, 0)))) AS asig,
                    MAX(LEAST(UTC_DATE(), GREATEST(IFNULL(DATE(l.created_at), '1000-01-01'),
                        IFNULL(l.announcement_date, '1000-01-01'), IFNULL(l.layoff_date, '1000-01-01')))) AS base
               FROM $table l
              WHERE $scope AND l.$col IS NOT NULL AND l.$col <> ''
              GROUP BY k", ARRAY_A);
        if (!is_array($rows) || $wpdb->last_error !== '') return $memo = array();
        // The retained source reports the page links and counts: a corroborating
        // source added or dropped without a row change still changes the page.
        $wpdb->last_error = '';
        $src = $wpdb->get_results(
            "SELECT l.$col AS k, COUNT(*) AS n, SUM(CRC32(r.source_url)) AS sig
               FROM $table l INNER JOIN $reports r ON r.event_id = l.event_id
              WHERE $scope AND r.source_url <> '' AND l.$col IS NOT NULL AND l.$col <> ''
              GROUP BY k", ARRAY_A);
        if (!is_array($src) || $wpdb->last_error !== '') return $memo = array();
        $by = array();
        foreach ($src as $r) $by[(string) $r['k']] = $r['n'] . ':' . $r['sig'];
        foreach ($rows as $r) {
            $computed[$dim . ':' . $r['k']] = array(
                's' => substr(md5($r['n'] . ':' . $r['sig'] . ':' . $r['asig'] . '|' . ($by[(string) $r['k']] ?? '')), 0, 12),
                'base' => (string) $r['base'],
            );
        }
    }
    $state = get_option('alt_facet_content_state_v2');
    $state = is_array($state) ? $state : array();
    list($state, $dates, $changed) = alt_company_content_dates_apply($state, $computed, gmdate('Y-m-d'));
    if ($changed) update_option('alt_facet_content_state_v2', $state, false);
    if ($dates) set_transient($ckey, $dates, 6 * HOUR_IN_SECONDS);
    return $memo = $dates;
}

/** One page's content date, or '' when it cannot be evidenced. */
function alt_facet_content_date($dim, $value) {
    $all = alt_facet_content_dates_all();
    return (string) ($all[(string) $dim . ':' . (string) $value] ?? '');
}
