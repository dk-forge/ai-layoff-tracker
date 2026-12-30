<?php
/**
 * Two short, dated blocks on the tracker hub (todo#3918, growth):
 *  1. "Layoffs this month": month-to-date entries and job cuts, effective-date basis.
 *  2. "Free layoff dataset": where to download, licence, citation line, columns, limits.
 *
 * Both answer questions people (and AI answer engines) ask, in plain sentences
 * with an as-of date. Figures come from the tracker's own table by the same
 * basis the press page uses (layoff_date, announced=0, superset_of=0).
 */
if (!defined('ABSPATH')) exit;

/** Month-to-date figures, cached for an hour and keyed on the data version. */
function alt_hub_month_figures() {
    global $wpdb;
    $tz = wp_timezone();
    $now = new DateTimeImmutable('now', $tz);
    $from = $now->format('Y-m-01');
    $to = $now->format('Y-m-d');
    $key = 'alt_hub_month_' . $from . '_' . (int) get_option('alt_data_ver', 1);
    $hit = get_transient($key);
    if (is_array($hit)) return $hit;
    $t = alt_db_table();
    $row = $wpdb->get_row($wpdb->prepare(
        "SELECT COUNT(CASE WHEN announced=0 THEN 1 END) n,
                COALESCE(SUM(CASE WHEN announced=0 THEN job_count END),0) cuts
         FROM $t WHERE superset_of=0 AND layoff_date BETWEEN %s AND %s", $from, $to));
    if (!$row) return null;
    $out = array(
        'month' => wp_date('F Y', $now->getTimestamp()),
        'entries' => (int) $row->n,
        'cuts' => (int) $row->cuts,
        'as_of' => $to,
    );
    set_transient($key, $out, HOUR_IN_SECONDS);
    return $out;
}

function alt_hub_month_html() {
    $f = alt_hub_month_figures();
    if (!$f) return '';
    $asof = wp_date('F j, Y', strtotime($f['as_of'] . ' 12:00:00 UTC'));
    $method = esc_url(home_url('/ai-layoff-tracker/methodology/'));
    return '<section class="alt-hub-block alt-hub-month" aria-labelledby="alt-hub-month-h">'
        . '<h2 id="alt-hub-month-h">Layoffs this month: ' . esc_html($f['month']) . '</h2>'
        . '<p>So far in ' . esc_html($f['month']) . ', the tracker lists <strong>' . esc_html(number_format_i18n($f['entries']))
        . ' documented layoff entries</strong> covering <strong>' . esc_html(number_format_i18n($f['cuts']))
        . ' job cuts</strong>, counted by the date each layoff takes effect. As of <time datetime="' . esc_attr($f['as_of']) . '">'
        . esc_html($asof) . '</time>.</p>'
        . '<p class="alt-hub-note">The month is not over, so these figures are partial and will grow as new filings and notices are verified. '
        . 'Entries come from primary sources such as SEC 8-K filings and US state WARN notices. '
        . '<a class="src-how" href="' . $method . '">How we count</a></p></section>';
}

function alt_hub_dataset_html() {
    $mod = function_exists('alt_data_date_modified') ? alt_data_date_modified() : null;
    $asof = $mod ? wp_date('F j, Y', strtotime($mod . ' 12:00:00 UTC')) : wp_date('F j, Y');
    $csv = admin_url('admin-post.php?action=alt_export_csv');
    $json = admin_url('admin-post.php?action=alt_export_json');
    $api = rest_url('layoffs/v1/query');
    $method = esc_url(home_url('/ai-layoff-tracker/methodology/'));
    $cols = 'company_name, ticker, job_count, layoff_date, announcement_date, industry, country, state, roles, role_categories, source_type, verification_level, source_url, source_list_url, ai_explicit, ai_language, reason_tags, excerpt, source_attribution';
    $cite = 'According to the AI Layoff Tracker by AskTheRecruiter.com (https://asktherecruiter.com/blog/ai-layoff-tracker/), data as of ' . $asof . ', CC BY 4.0.';
    return '<section class="alt-hub-block alt-hub-dataset" id="free-layoff-dataset" aria-labelledby="alt-hub-dataset-h">'
        . '<h2 id="alt-hub-dataset-h">Free layoff dataset</h2>'
        . '<p><strong>Is there a free layoff dataset I can cite?</strong> Yes. The full tracker is free to download and reuse under '
        . '<a href="https://creativecommons.org/licenses/by/4.0/" rel="license">CC BY 4.0</a>: share and adapt it, including commercially, as long as you credit AskTheRecruiter.com and say what you changed.</p>'
        . '<ul>'
        . '<li><strong>Download:</strong> <a href="' . esc_url($csv) . '" rel="nofollow">CSV</a>, <a href="' . esc_url($json) . '" rel="nofollow">JSON</a>, or the paginated API <code>' . esc_html($api) . '</code>. With no filter you get the whole dataset.</li>'
        . '<li><strong>Cite as:</strong> <code>' . esc_html($cite) . '</code></li>'
        . '<li><strong>Columns:</strong> ' . esc_html($cols) . '.</li>'
        . '<li><strong>Source types:</strong> SEC 8-K filings, US state WARN notices, and news reports. Each row links to its source.</li>'
        . '<li><strong>What it does not cover:</strong> it is a verifiable floor, not a census. Layoffs that were never filed, noticed or reported are not in it, and a missing country or sector means no verified entry, not no layoffs. '
        . '<a href="' . $method . '">Read the method</a>.</li>'
        . '</ul></section>';
}
