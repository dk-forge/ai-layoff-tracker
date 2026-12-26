<?php
/**
 * HONEST DATES FOR REPORT PAGES: the report sitemap's lastmod and the report
 * Article/Dataset dateModified move only when what a report counts changes.
 *
 * WHY (SEO and GEO thread, 2026-12-26). /layoff-reports-sitemap.xml dated 201 of
 * its 205 URLs 2026-12-25, the same bulk-touch pattern fixed for company pages.
 * The old per-month date was MAX(updated_at) over the month's rows, and every
 * year, quarter and archive report took the newest of its months, so one bulk
 * touch aged every report to "today".
 *
 * THE RULE is the company rule (includes/company-content-date.php): per month,
 * a signature of the displayed row fields and the date it last changed. The
 * first sighting dates a month by its newest honest content date, never "now".
 * updated_at is deliberately not in the signature. A year, quarter or archive
 * takes the newest content date of the months it covers (alt_report_url_lastmod).
 * A month with rows but no evidenced date keeps an empty date, so it can still
 * be indexed (alt_report_is_noindex only needs the key).
 */

/** 'YYYY-MM' => 'Y-m-d' (or '' when no date is evidenced), the shape alt_sitemap_lastmod_by('month') had. */
function alt_report_months_lastmod() {
    static $memo = null;
    if ($memo !== null) return $memo;
    if (!function_exists('alt_company_content_sig_expr') || !function_exists('alt_company_content_dates_apply')) {
        return $memo = (function_exists('alt_sitemap_lastmod_by') ? alt_sitemap_lastmod_by('month') : array());
    }
    global $wpdb;
    $table = alt_db_table();
    $expr = alt_company_content_sig_expr('l');
    $rows = $wpdb->get_results(
        "SELECT DATE_FORMAT(l.layoff_date, '%Y-%m') AS k, COUNT(*) AS n, SUM($expr) AS sig,
                MAX(LEAST(UTC_DATE(), GREATEST(IFNULL(DATE(l.created_at), '1000-01-01'),
                    IFNULL(l.announcement_date, '1000-01-01'), IFNULL(l.layoff_date, '1000-01-01')))) AS base
           FROM $table l
          WHERE l.superset_of = 0 AND l.layoff_date IS NOT NULL
          GROUP BY k", ARRAY_A) ?: array();
    $computed = array();
    $all = array();
    foreach ($rows as $r) {
        $k = (string) $r['k'];
        if ($k === '') continue;
        $all[$k] = '';
        $computed[$k] = array('s' => substr(md5($r['n'] . ':' . $r['sig']), 0, 12), 'base' => (string) $r['base']);
    }
    $state = get_option('alt_report_content_state');
    $state = is_array($state) ? $state : array();
    list($state, $dates, $changed) = alt_company_content_dates_apply($state, $computed, gmdate('Y-m-d'));
    if ($changed) update_option('alt_report_content_state', $state, false);
    return $memo = array_merge($all, $dates);
}
