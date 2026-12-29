<?php
/**
 * Article JSON-LD for the indexable dated reports (month, quarter, year), so the
 * monthly roundup is read as an article built on the tracker's dataset. The
 * headline repeats the page title (alt_report_seo_title) because the report
 * covers every verified job cut, not only AI-attributed ones. Only canonical
 * worldwide reports with indexable periods emit this schema.
 *
 * Dates are honest: datePublished is the first day the period covers (the page
 * exists and fills from then), dateModified is the latest entry date inside the
 * period, read from the same per-month lastmods the report sitemap uses.
 */

/** PURE apart from home_url. The node, or null for a kind we do not mark up. */
function alt_report_article_node($kind, $slug, $label, $url, $modified) {
    if ($kind === 'month')        $start = $slug . '-01';
    elseif ($kind === 'quarter')  $start = substr($slug, 0, 4) . '-' . sprintf('%02d', ((int) substr($slug, 6, 1) - 1) * 3 + 1) . '-01';
    elseif ($kind === 'year')     $start = $slug . '-01-01';
    else return null;
    $org = array('@type' => 'Organization', 'name' => 'AskTheRecruiter', 'url' => home_url('/'));
    $node = array(
        '@context'         => 'https://schema.org',
        '@type'            => 'Article',
        'headline'         => ($kind === 'year' ? 'Layoffs ' . $label . ': Verified Job Cuts by Company' : $label . ' Layoffs Report: Verified Job Cuts'),
        'datePublished'    => $start,
        'mainEntityOfPage' => $url,
        'url'              => $url,
        'author'           => $org,
        'publisher'        => $org,
        'isBasedOn'        => array('@id' => home_url('/ai-layoff-tracker/') . '#dataset'),
        'license'          => 'https://creativecommons.org/licenses/by/4.0/',
    );
    if (is_string($modified) && preg_match('/^\d{4}-\d{2}-\d{2}$/', $modified)) $node['dateModified'] = $modified;
    return $node;
}

/** PURE. First and last day a period covers, as Y-m-d, the end capped at $today. Null for other kinds. */
function alt_report_period_range($kind, $slug, $today) {
    if ($kind === 'month') {
        $start = $slug . '-01';
        $end = gmdate('Y-m-t', strtotime($start));
    } elseif ($kind === 'quarter') {
        $m = ((int) substr($slug, 6, 1) - 1) * 3 + 1;
        $start = substr($slug, 0, 4) . '-' . sprintf('%02d', $m) . '-01';
        $end = gmdate('Y-m-t', strtotime(substr($slug, 0, 4) . '-' . sprintf('%02d', $m + 2) . '-01'));
    } elseif ($kind === 'year') {
        $start = $slug . '-01-01';
        $end = $slug . '-12-31';
    } else {
        return null;
    }
    return array($start, $end > $today ? $today : $end);
}

/**
 * PURE apart from home_url and rest_url. A Dataset node for one indexable report
 * period: a dated slice of the tracker's dataset (isPartOf, never a rival with
 * the same name), with the live JSON query for exactly that window as its
 * distribution so an AI answer can cite the figure and a reader can fetch rows.
 * Null for kinds we do not mark up.
 */
function alt_report_dataset_node($kind, $slug, $label, $url, $today, $modified = '') {
    $range = alt_report_period_range($kind, $slug, $today);
    if (!$range) return null;
    list($from, $to) = $range;
    $node = array(
        '@context'            => 'https://schema.org',
        '@type'               => 'Dataset',
        '@id'                 => $url . '#dataset',
        'name'                => 'Documented layoffs, ' . $label . ': recorded entries',
        'description'         => 'Layoffs the AI Layoff Tracker verified from SEC filings, state WARN notices and reviewed news for ' . $label
                               . ', each with a source link, counted by the date the cut takes effect.',
        'url'                 => $url,
        'isPartOf'            => array('@id' => home_url('/ai-layoff-tracker/') . '#dataset'),
        'creator'             => array('@type' => 'Organization', 'name' => 'AskTheRecruiter'),
        'license'             => 'https://creativecommons.org/licenses/by/4.0/',
        'isAccessibleForFree' => true,
        'temporalCoverage'    => $from . '/' . $to,
        'distribution'        => array(array(
            '@type'          => 'DataDownload',
            'encodingFormat' => 'application/json',
            'contentUrl'     => rest_url('layoffs/v1/query') . '?stage=verified&from=' . $from . '&to=' . $to,
        )),
    );
    if (is_string($modified) && preg_match('/^\d{4}-\d{2}-\d{2}$/', $modified)) $node['dateModified'] = $modified;
    return $node;
}

function alt_report_article_schema() {
    if (!function_exists('alt_report_is_report_page') || !alt_report_is_report_page()) return;
    if (($_GET['scope'] ?? '') === 'us') return;
    $id = alt_report_period_identity();
    if (!in_array($id['kind'], array('month', 'quarter', 'year'), true)) return;
    if (function_exists('alt_report_is_noindex') && alt_report_is_noindex($id)) return;
    $url = alt_report_canonical_url();
    $mod = '';
    if (function_exists('alt_report_months_lastmod') && function_exists('alt_report_url_lastmod')) {
        $mod = (string) alt_report_url_lastmod($url, alt_report_months_lastmod());
    }
    $node = alt_report_article_node($id['kind'], $id['slug'], alt_report_period_label($id), $url, $mod);
    if (!$node) return;
    echo '<script type="application/ld+json">' . wp_json_encode($node, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG) . "</script>\n";
    $ds = alt_report_dataset_node($id['kind'], $id['slug'], alt_report_period_label($id), $url, gmdate('Y-m-d'), $mod);
    if ($ds) echo '<script type="application/ld+json">' . wp_json_encode($ds, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG) . "</script>\n";
}
add_action('wp_head', 'alt_report_article_schema', 22);
