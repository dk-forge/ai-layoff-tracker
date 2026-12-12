<?php
/** Public inventory of the tracker's generated landing pages. */
if (!defined('ABSPATH')) exit;

function alt_daily_scorecard_unavailable() {
    return new WP_Error('alt_scorecard_unavailable', 'Scorecard data is temporarily unavailable.', array('status' => 503));
}

function alt_daily_scorecard_compute($last_month) {
    global $wpdb;
    $directory = alt_company_directory_table();
    $supported = alt_company_directory_supported_events_sql();
    // Use the canonical company URL ordering, including when both approved and
    // noindex aliases exist. A pending mapping cannot contribute a page.
    $companies = $wpdb->get_results(
        "SELECT SUBSTRING_INDEX(GROUP_CONCAT(d.slug ORDER BY (d.review_status = 'approved') DESC,
                    CHAR_LENGTH(d.slug) ASC, d.id ASC), ',', 1) AS canon_slug,
                MAX(s.supported) AS entries, MAX(d.review_status = 'approved') AS approved
           FROM $directory d
           INNER JOIN ($supported) s ON s.company_key = d.company_key
          WHERE d.review_status IN ('approved', 'noindex')
          GROUP BY d.company_key", ARRAY_A);
    if (!is_array($companies) || $wpdb->last_error) return alt_daily_scorecard_unavailable();

    $layoffs = alt_db_table();
    // Monthly report totals use effective dates and exclude absorbed rows.
    $months = $wpdb->get_results($wpdb->prepare(
        "SELECT DATE_FORMAT(layoff_date, '%%Y-%%m') AS month, COUNT(*) AS entries
           FROM $layoffs WHERE superset_of = 0 AND layoff_date BETWEEN %s AND %s
          GROUP BY month", '2023-01-01', gmdate('Y-m-t', strtotime($last_month . '-01 UTC'))), ARRAY_A);
    if (!is_array($months) || $wpdb->last_error) return alt_daily_scorecard_unavailable();

    $catalogue = alt_facet_catalogue();
    if ($wpdb->last_error) return alt_daily_scorecard_unavailable();
    $facet_counts = alt_facet_counts();
    if ($wpdb->last_error) return alt_daily_scorecard_unavailable();
    $month_lastmods = alt_sitemap_lastmod_by('month');
    if ($wpdb->last_error) return alt_daily_scorecard_unavailable();

    $pages = array('company' => count($companies), 'country' => 0, 'state' => 0, 'industry' => 0,
        // Calendar slots exposed by the report archive, including empty months.
        'month' => ((int) substr($last_month, 0, 4) - 2023) * 12 + (int) substr($last_month, 5, 2));
    $indexable = array();
    foreach ($companies as $company) {
        $entries = (int) $company['entries'];
        if (!$company['approved'] || $entries < alt_company_directory_indexable_floor()) continue;
        $indexable[] = array('type' => 'company', 'url' => alt_company_directory_url($company['canon_slug']), 'entries' => $entries);
    }
    foreach ($catalogue as $type => $values) {
        foreach ($values as $value => $display) {
            $entries = (int) ($facet_counts[$type][$value] ?? 0);
            if ($entries < 1) continue;
            $pages[$type]++;
            if ($entries < alt_facet_indexable_floor()) continue;
            if ($type === 'country') {
                // Same content gate as the page and the sitemap.
                $events = alt_facet_events(alt_facet_query_params('country', $value));
                if (!alt_facet_country_summary($display, $events)['indexable']) continue;
            }
            $indexable[] = array('type' => $type, 'url' => alt_facet_url($type, $display), 'entries' => $entries);
        }
    }
    foreach ($months as $month) {
        $slug = $month['month'];
        if (alt_report_is_noindex(array('kind' => 'month', 'slug' => $slug), $month_lastmods)) continue;
        $indexable[] = array('type' => 'month', 'url' => alt_report_clean_url('month', $slug), 'entries' => (int) $month['entries']);
    }
    usort($indexable, function ($a, $b) {
        return ($b['entries'] <=> $a['entries']) ?: strcmp($a['url'], $b['url']);
    });
    $last_write = (int) get_option('alt_last_write', 0);
    return array(
        'pages_per_type' => $pages,
        'indexable_pages' => count($indexable),
        'newest_data_date' => $last_write > 0 ? gmdate('Y-m-d', $last_write) : null,
        'top_pages_by_entries' => array_slice($indexable, 0, 10),
    );
}

function alt_api_daily_scorecard(WP_REST_Request $request) {
    $month = gmdate('Y-m');
    // Fixed key per snapshot. Request parameters cannot trigger new queries.
    $key = 'alt_daily_scorecard_' . md5(ALT_VERSION . '|' . get_option('alt_data_ver', 1) . '|' . $month);
    $feed = alt_cold_compute_guard($key, function () use ($key, $month) {
        $cached = get_transient($key);
        if (is_array($cached)) return $cached;
        $fresh = alt_daily_scorecard_compute($month);
        if (!is_wp_error($fresh)) set_transient($key, $fresh, 15 * MINUTE_IN_SECONDS);
        return $fresh;
    }, alt_is_outer_rest_call($request));
    if (is_wp_error($feed) || $feed instanceof WP_REST_Response) return $feed;

    $response = rest_ensure_response($feed);
    $response->header('Cache-Control', 'public, max-age=300, s-maxage=300');
    return $response;
}

add_action('rest_api_init', function () {
    register_rest_route('layoffs/v1', '/daily-scorecard', array(
        'methods' => 'GET',
        'callback' => 'alt_api_daily_scorecard',
        'permission_callback' => '__return_true',
    ));
});
