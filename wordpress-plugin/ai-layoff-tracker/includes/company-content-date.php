<?php
/**
 * HONEST DATES FOR COMPANY PAGES: lastmod, "Last updated" and dateModified
 * all come from one place, and a bulk `updated_at` touch does not move them.
 *
 * WHY THIS EXISTS (SEO and GEO thread, 2026-12-25). The company sitemap told
 * Google and Bing that 3,391 of 8,035 pages changed on 2026-12-25 and 1,869 on
 * 2026-12-23. The corrections log recorded about 18 and 70 changed rows those
 * days, and nine sampled pages showed newest events from 2020 to 2024 while
 * printing dateModified 2026-12-25. Two causes:
 *   1. the sitemap's lastmod read wp_alt_layoffs.updated_at (and the directory
 *      row's updated_at), which bulk jobs touch without any displayed change;
 *   2. the page's "Last updated" and Dataset dateModified read ONE site-wide
 *      stamp (alt_last_write), so every company page claimed "today".
 * Bing's guidance is that lastmod must be the true content-change time.
 *
 * THE RULE. A company page changed when what it DISPLAYS changed. For each
 * company this keeps a signature of the displayed fields (the row fields the
 * page prints, the page's source URLs, the directory display name and
 * aliases) and the date that signature last changed:
 *   - first sighting: the date is the newest honest content date (first-listed
 *     date, announcement date or layoff date, capped at today), never "now";
 *   - the signature is unchanged: the date does not move, whatever touched
 *     updated_at;
 *   - the signature changed (a correction, an enrichment that shows on the
 *     page, a new row or a new source): the date is today (UTC).
 * `updated_at` is deliberately not in the signature.
 */

/** The displayed row fields, as one SQL expression per row. No updated_at. */
function alt_company_content_sig_expr($alias = 'l') {
    $a = preg_replace('/[^a-z_]/', '', (string) $alias);
    $cols = array('company', 'layoff_date', 'announcement_date', 'job_count', 'state', 'country', 'industry',
        'source_type', 'source_url', 'ai_causation', 'ai_explicit', 'ai_language', 'reason_tags', 'roles', 'role_categories');
    $parts = array();
    foreach ($cols as $c) $parts[] = "IFNULL($a.$c, '')";
    return 'CRC32(CONCAT_WS(\'|\', ' . implode(', ', $parts) . '))';
}

/**
 * PURE. Fold freshly computed signatures into the stored state.
 *
 * $state    key => array('s' => signature, 'd' => 'Y-m-d')
 * $computed key => array('s' => signature, 'base' => 'Y-m-d' honest first date)
 * Returns array(new state, key => date, changed?).
 */
function alt_company_content_dates_apply(array $state, array $computed, $today) {
    $dates = array();
    $changed = false;
    foreach ($computed as $key => $c) {
        $sig = (string) ($c['s'] ?? '');
        if ($sig === '') continue;
        if (!isset($state[$key]) || !is_array($state[$key])) {
            $state[$key] = array('s' => $sig, 'd' => (string) ($c['base'] ?? ''));
            $changed = true;
        } elseif ((string) ($state[$key]['s'] ?? '') !== $sig) {
            $state[$key] = array('s' => $sig, 'd' => (string) $today);
            $changed = true;
        }
        $d = (string) ($state[$key]['d'] ?? '');
        if (preg_match('/^\d{4}-\d{2}-\d{2}$/', $d) && $d !== '1000-01-01') $dates[$key] = $d;
    }
    return array($state, $dates, $changed);
}

/** key => array(s, base) for the given company keys, or every approved/noindex directory key. */
function alt_company_content_signatures($keys = null) {
    global $wpdb;
    $layoffs = alt_db_table(); $events = alt_events_table(); $reports = alt_source_reports_table();
    $directory = alt_company_directory_table();
    if ($keys === null) {
        $scope = "l.company_key IN (SELECT company_key FROM $directory WHERE review_status IN ('approved','noindex'))";
        $dscope = "review_status IN ('approved','noindex')";
        $rscope = "l.company_key IN (SELECT company_key FROM $directory WHERE review_status IN ('approved','noindex'))";
    } else {
        $keys = array_values(array_filter(array_map('strval', (array) $keys), 'strlen'));
        if (!$keys) return array();
        $in = implode(',', array_fill(0, count($keys), '%s'));
        $scope = $wpdb->prepare("l.company_key IN ($in)", $keys);
        $dscope = $wpdb->prepare("company_key IN ($in)", $keys);
        $rscope = $scope;
    }
    $expr = alt_company_content_sig_expr('l');
    // Any failed read voids the whole answer (array()), never a partial signature:
    // a partial one would look like a content change and move the stored date.
    $wpdb->last_error = '';
    $rows = $wpdb->get_results(
        "SELECT l.company_key AS k, COUNT(*) AS n, SUM($expr) AS sig,
                MAX(LEAST(UTC_DATE(), GREATEST(IFNULL(DATE(l.created_at), '1000-01-01'),
                    IFNULL(l.announcement_date, '1000-01-01'), IFNULL(l.layoff_date, '1000-01-01')))) AS base
           FROM $layoffs l
          WHERE l.superset_of = 0 AND $scope
          GROUP BY l.company_key", ARRAY_A);
    if (!is_array($rows) || $wpdb->last_error !== '') return array();
    $src = array();
    $srows = $wpdb->get_results(
        "SELECT l.company_key AS k, COUNT(*) AS n, SUM(CRC32(r.source_url)) AS sig
           FROM $layoffs l INNER JOIN $reports r ON r.event_id = l.event_id
          WHERE l.event_id > 0 AND l.superset_of = 0 AND r.source_url <> '' AND $rscope
          GROUP BY l.company_key", ARRAY_A);
    if (!is_array($srows) || $wpdb->last_error !== '') return array();
    foreach ($srows as $r) {
        $src[(string) $r['k']] = $r['n'] . ':' . $r['sig'];
    }
    $dir = array();
    $drows = $wpdb->get_results(
        "SELECT company_key AS k, CRC32(CONCAT_WS('|', display_name, IFNULL(aliases, ''))) AS sig
           FROM $directory WHERE $dscope", ARRAY_A);
    if (!is_array($drows) || $wpdb->last_error !== '') return array();
    foreach ($drows as $r) {
        $dir[(string) $r['k']] = (string) $r['sig'];
    }
    $out = array();
    foreach ($rows as $r) {
        $k = (string) $r['k'];
        $sig = substr(md5($r['n'] . ':' . $r['sig'] . '|' . ($src[$k] ?? '') . '|' . ($dir[$k] ?? '')), 0, 12);
        $out[$k] = array('s' => $sig, 'base' => (string) $r['base']);
    }
    return $out;
}

/**
 * key => 'Y-m-d' content date. $keys = null reads every indexable directory
 * company (the sitemap); an array reads just those (one page).
 */
function alt_company_content_dates($keys = null) {
    // The sitemap scan (all keys) is cached across requests by data revision, so a
    // crawler pass costs one scan per revision. Only a non-empty result is stored,
    // so a failed read is never kept as "no dates".
    $ckey = '';
    if ($keys === null) {
        $ckey = 'alt_company_content_dates_' . md5((string) get_option('alt_data_ver', 1));
        $cached = get_transient($ckey);
        if (is_array($cached) && $cached) return $cached;
    }
    $computed = alt_company_content_signatures($keys);
    $state = get_option('alt_company_content_state');
    $state = is_array($state) ? $state : array();
    list($state, $dates, $changed) = alt_company_content_dates_apply($state, $computed, gmdate('Y-m-d'));
    if ($changed) update_option('alt_company_content_state', $state, false);
    if ($ckey !== '' && $dates) set_transient($ckey, $dates, 6 * HOUR_IN_SECONDS);
    return $dates;
}

/** One company's content date, or '' when it cannot be evidenced. */
function alt_company_content_date_for($company_key) {
    $company_key = (string) $company_key;
    if ($company_key === '') return '';
    $d = alt_company_content_dates(array($company_key));
    return (string) ($d[$company_key] ?? '');
}
