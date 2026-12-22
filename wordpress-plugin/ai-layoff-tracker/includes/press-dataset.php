<?php
/**
 * Dataset JSON-LD for the press kit page, the page that holds the ready-to-cite
 * figures. A dated slice of the hub dataset (isPartOf), never a rival with the
 * same name, with the verified aggregate API as its distribution.
 */

/** PURE apart from home_url and rest_url. */
function alt_press_dataset_node($modified = '') {
    $url = home_url('/ai-layoff-tracker/press/');
    $node = array(
        '@context'            => 'https://schema.org',
        '@type'               => 'Dataset',
        '@id'                 => $url . '#dataset',
        'name'                => 'AI Layoff Tracker: ready-to-cite figures',
        'description'         => 'Verified layoff totals and AI-attributed cuts for recent periods, each linked to the tracker rows behind it, for journalists and researchers to cite.',
        'url'                 => $url,
        'isPartOf'            => array('@id' => home_url('/ai-layoff-tracker/') . '#dataset'),
        'creator'             => array('@type' => 'Organization', 'name' => 'AskTheRecruiter'),
        'license'             => 'https://creativecommons.org/licenses/by/4.0/',
        'isAccessibleForFree' => true,
        'distribution'        => array(array(
            '@type'          => 'DataDownload',
            'encodingFormat' => 'application/json',
            'contentUrl'     => rest_url('layoffs/v1/aggregate') . '?stage=verified',
        )),
    );
    if (is_string($modified) && preg_match('/^\\d{4}-\\d{2}-\\d{2}$/', $modified)) $node['dateModified'] = $modified;
    return $node;
}

function alt_press_dataset_schema() {
    if (!is_page()) return;
    $id = get_queried_object_id();
    if (!$id || trailingslashit(get_permalink($id)) !== trailingslashit(home_url('/ai-layoff-tracker/press/'))) return;
    $mod = function_exists('alt_page_dataset_freshness') ? (alt_page_dataset_freshness()['dateModified'] ?? '') : '';
    echo '<script type="application/ld+json">' . wp_json_encode(alt_press_dataset_node($mod), JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG) . "</script>\n";
}
add_action('wp_head', 'alt_press_dataset_schema', 22);
