<?php
/**
 * Industry-in-place pages: /industry-layoffs/{industry}/in/{place}/
 *
 *   /industry-layoffs/technology/in/california/
 *   /industry-layoffs/manufacturing/in/germany/
 *
 * These answer the searches the single-dimension pages cannot ("healthcare
 * layoffs California", "manufacturing layoffs Germany"). They extend the
 * facet pages (includes/facet-pages.php) rather than start a second route
 * family: the same catalogue resolves the industry and the place, the same
 * query parameters build the population (sourced events, supersets folded),
 * the same SEO filters and templates' helpers are reused.
 *
 * A page exists only where the data can carry one:
 *  - at least alt_facet_combo_floor() source-linked events in the cell, read
 *    from ONE grouped query (the `combo_counts` block of the aggregate);
 *  - an intro of 21+ words built from two distinct positive job figures cited
 *    from the visible entries (same bar as the country pages).
 * Below that there is no page, the URL is a 404, and the cell is not in the
 * sitemap or in any link. The cells below the bar are listed by
 * alt_facet_combo_gaps() for the editors, never published.
 *
 * NO RANKINGS. Nothing on these pages orders places or industries against each
 * other by tracker totals, and every count is worded as what the tracker
 * recorded, never as the size of the real-world layoff wave, because coverage
 * differs by place and sector.
 *
 * The place is a US state (a two-letter stored code) or a country. A slug that
 * names both is a state: no country name in the catalogue is also a US state
 * name.
 */

if (!defined('ABSPATH') && !function_exists('add_action')) { exit; }

/** Minimum source-linked events in an industry x place cell to publish it. */
function alt_facet_combo_floor() { return 25; }

/** Events listed on the page, newest first. */
function alt_facet_combo_visible_rows() { return 25; }

/** Safety cap on one link block; the list is alphabetical, never a top-N. */
function alt_facet_combo_links_max() { return 60; }

/* ------------------------------------------------------------------ */
/* Cells                                                               */
/* ------------------------------------------------------------------ */

/**
 * Every industry x place cell with its event count, from one grouped query,
 * cached against the data version. Shape:
 *   list of {industry, kind: state|country, place (stored value), events}
 * Only the catalogue's own industries, states and countries; the "Multiple
 * countries" bucket is not a place.
 */
function alt_facet_combo_cells() {
    static $memo = null;
    if ($memo !== null) return $memo;
    $cache_key = 'alt_facet_combo_cells_' . md5((string) get_option('alt_data_ver', 1));
    $cached = get_transient($cache_key);
    if (is_array($cached)) { $memo = $cached; return $memo; }

    $r = new WP_REST_Request('GET');
    $r->set_query_params(array('sourced' => '1', 'exclude_supersets' => '1', 'include' => 'facet_counts'));
    $agg = alt_api_aggregate_compute($r);
    $combo = isset($agg['combo_counts']) && is_array($agg['combo_counts']) ? $agg['combo_counts'] : array();
    $catalogue = alt_facet_catalogue();
    $cells = array();
    foreach (array('industry_state' => 'state', 'industry_country' => 'country') as $key => $kind) {
        foreach ((array) ($combo[$key] ?? array()) as $pair => $n) {
            $parts = explode('|', (string) $pair, 2);
            if (count($parts) !== 2) continue;
            list($industry, $place) = $parts;
            if (!isset($catalogue['industry'][$industry]) || !isset($catalogue[$kind][$place])) continue;
            $cells[] = array('industry' => $industry, 'kind' => $kind, 'place' => $place, 'events' => (int) $n);
        }
    }
    usort($cells, function ($a, $b) {
        if ($a['events'] === $b['events']) return strcmp($a['industry'] . $a['place'], $b['industry'] . $b['place']);
        return $b['events'] - $a['events'];
    });
    set_transient($cache_key, $cells, 6 * HOUR_IN_SECONDS);
    $memo = $cells;
    return $memo;
}

/** Event count of one cell from the cached grouped query; 0 when unknown. No aggregate. */
function alt_facet_combo_count(array $cell) {
    $want = $cell['industry'] . '|' . $cell['place'];
    foreach (alt_facet_combo_cells() as $c) {
        if ($c['kind'] === $cell['kind'] && $c['industry'] . '|' . $c['place'] === $want) return (int) $c['events'];
    }
    return 0;
}

/** Cells that clear the event floor (count only), each with its page URL and display names. */
function alt_facet_combo_floor_cells() {
    $catalogue = alt_facet_catalogue();
    $floor = alt_facet_combo_floor();
    $out = array();
    foreach (alt_facet_combo_cells() as $c) {
        if ($c['events'] < $floor) continue;
        $industry_display = (string) $catalogue['industry'][$c['industry']];
        $place_display = (string) $catalogue[$c['kind']][$c['place']];
        $c['industry_display'] = $industry_display;
        $c['place_display'] = $place_display;
        $c['url'] = alt_facet_combo_url($industry_display, $place_display);
        $out[] = $c;
    }
    return $out;
}

/**
 * Seconds one request or cron run may spend building indexability flags.
 * One flag costs one cached page-data build (two queries). The build stops at
 * the budget and the rest waits for the next run, so a slow database can never
 * time a request out. $GLOBALS['alt_combo_budget'] overrides it in tests.
 */
function alt_facet_combo_build_budget() {
    return isset($GLOBALS['alt_combo_budget']) ? (float) $GLOBALS['alt_combo_budget'] : 8.0;
}

function alt_facet_combo_cell_key(array $c) { return $c['kind'] . '|' . $c['industry'] . '|' . $c['place']; }

/**
 * Cells whose page is INDEXABLE: at the event floor and with an intro that
 * clears the prose bar, so the sitemap and the link blocks never point at a
 * page that serves noindex.
 *
 * STALE-WHILE-REVALIDATE. The per-cell flags live in a persistent option, not
 * a transient: when the data version moves, the previous flags keep serving
 * (links and sitemap never go empty) while alt_facet_combo_refresh() re-checks
 * cells in budgeted slices, oldest first, and reschedules itself until every
 * flag is current. A cell that falls below the floor drops out at once, because
 * the list is always intersected with the current floor cells.
 *
 * $compute = false only reads. Page renders use that and, when no flag has ever
 * been built, schedule one warm-up run and print no combo links meanwhile.
 */
function alt_facet_combo_published($compute = true) {
    $state = get_option('alt_facet_combo_state', false);
    if ($compute) {
        alt_facet_combo_refresh();
        $state = get_option('alt_facet_combo_state', false);
    } elseif (!is_array($state)) {
        if (function_exists('wp_next_scheduled') && !wp_next_scheduled('alt_facet_combo_warm')) {
            wp_schedule_single_event(time() + 60, 'alt_facet_combo_warm');
        }
        return array();
    }
    if (!is_array($state)) return array();
    $out = array();
    foreach (alt_facet_combo_floor_cells() as $c) {
        $row = $state[alt_facet_combo_cell_key($c)] ?? null;
        if (is_array($row) && !empty($row['ok'])) $out[] = $c;
    }
    return $out;
}

/** Re-check cells whose flag is missing or from an older data version, within the time budget. */
function alt_facet_combo_refresh() {
    $ver = md5(ALT_VERSION . '|' . get_option('alt_data_ver', 1));
    $state = get_option('alt_facet_combo_state', array());
    if (!is_array($state)) $state = array();
    $t0 = microtime(true);
    $budget = alt_facet_combo_build_budget();
    $pending = 0;
    $changed = false;
    foreach (alt_facet_combo_floor_cells() as $c) {
        $key = alt_facet_combo_cell_key($c);
        if (isset($state[$key]['v']) && $state[$key]['v'] === $ver) continue;
        if ($changed && (microtime(true) - $t0) >= $budget) { $pending++; continue; }
        $d = alt_facet_combo_data(alt_facet_slug($c['industry_display']), alt_facet_slug($c['place_display']));
        // 'd' = the newest entry date the page shows; the sitemap lastmod. Never a deploy or edit day.
        $state[$key] = array('v' => $ver, 'ok' => (bool) ($d && $d['indexable']),
                             'd' => $d ? substr((string) ($d['max_date'] ?? ''), 0, 10) : '');
        $changed = true;
    }
    if ($changed) update_option('alt_facet_combo_state', $state, false);
    if ($pending > 0 && function_exists('wp_next_scheduled') && !wp_next_scheduled('alt_facet_combo_warm')) {
        wp_schedule_single_event(time() + 30, 'alt_facet_combo_warm');
    }
    return $pending;
}

/** The published cells; the sitemap path, which may build them. */
function alt_facet_combo_index() {
    return (array) alt_facet_combo_published(true);
}

/** Cells below the floor that have at least 5 events: the editors' list, never linked. */
function alt_facet_combo_gaps() {
    $floor = alt_facet_combo_floor();
    return array_values(array_filter(alt_facet_combo_cells(), function ($c) use ($floor) {
        return $c['events'] >= 5 && $c['events'] < $floor;
    }));
}

function alt_facet_combo_url($industry_display, $place_display) {
    return home_url('/industry-layoffs/' . rawurlencode(alt_facet_slug($industry_display))
        . '/in/' . rawurlencode(alt_facet_slug($place_display)) . '/');
}

/**
 * Indexed cells for one industry, or for one place, ALPHABETICAL by the label
 * the list shows. Never ordered by tracker counts: coverage differs by place
 * and sector, so an order by count would read as a ranking.
 */
function alt_facet_combo_links($by, $value, $limit = 0) {
    $limit = $limit > 0 ? $limit : alt_facet_combo_links_max();
    $rows = array();
    // Page renders never build the published list; until the sitemap or a
    // warm-up has, a page prints no combo links rather than a slow first hit.
    $published = alt_facet_combo_published(false);
    foreach ($published as $c) {
        if ($by === 'industry' && $c['industry'] !== $value) continue;
        if ($by === 'state' && !($c['kind'] === 'state' && $c['place'] === $value)) continue;
        if ($by === 'country' && !($c['kind'] === 'country' && $c['place'] === $value)) continue;
        $rows[] = $c;
    }
    $label = $by === 'industry' ? 'place_display' : 'industry_display';
    usort($rows, function ($a, $b) use ($label) { return strcmp($a[$label], $b[$label]); });
    return array_slice($rows, 0, $limit);
}

/* ------------------------------------------------------------------ */
/* Resolution and data                                                 */
/* ------------------------------------------------------------------ */

/** Two slugs -> {industry, kind, place, industry_display, place_display}, or null. */
function alt_facet_combo_resolve($industry_slug, $place_slug) {
    $ind = alt_facet_resolve('industry', $industry_slug);
    if (!$ind) return null;
    $place = alt_facet_resolve('state', $place_slug);
    $kind = 'state';
    if (!$place) { $place = alt_facet_resolve('country', $place_slug); $kind = 'country'; }
    if (!$place) return null;
    return array(
        'industry' => $ind['value'], 'industry_display' => $ind['display'],
        'kind' => $kind, 'place' => $place['value'], 'place_display' => $place['display'],
    );
}

function alt_facet_combo_query_params(array $cell) {
    return array(
        'industry'          => (string) $cell['industry'],
        $cell['kind']       => (string) $cell['place'],
        'sourced'           => '1',
        'exclude_supersets' => '1',
    );
}

/**
 * The intro, built only from the visible entries, with the reader-facing basis
 * stated once. Pure given its inputs. Returns {intro, indexable}.
 */
function alt_facet_combo_summary($industry_display, $place_phrase, array $events, $entries, $companies) {
    $sentences = array();
    $figures = array();
    foreach ($events as $row) {
        $name = trim((string) ($row['company_name'] ?? ''));
        $jobs = (int) ($row['job_count'] ?? 0);
        if ($name === '' || strcasecmp($name, 'Unknown Company') === 0 || $jobs <= 0 || isset($figures[$jobs])) continue;
        $date = (string) ($row['layoff_date'] ?? '');
        $lead = $sentences ? 'A separate entry for ' : 'The most recent record for ';
        $sentences[] = $lead . $name . ' lists ' . number_format($jobs) . ($jobs === 1 ? ' job' : ' jobs')
            . ($date !== '' ? ' and is dated ' . $date : '') . '.';
        $figures[$jobs] = true;
        if (count($figures) === 2) break;
    }
    $head = 'The tracker holds ' . number_format((int) $entries) . ' source-linked '
        . ((int) $entries === 1 ? 'entry' : 'entries') . ' for the ' . $industry_display . ' sector in '
        . $place_phrase . ', across ' . number_format((int) $companies) . ' '
        . ((int) $companies === 1 ? 'employer' : 'employers') . '.';
    $intro = trim($head . ' ' . implode(' ', $sentences));
    $words = preg_match_all('/\p{L}+/u', $sentences ? implode(' ', $sentences) : '');
    return array(
        'intro'     => $intro,
        'indexable' => count($events) >= alt_facet_combo_floor() && $words >= 21 && count($figures) >= 2,
    );
}

/**
 * Everything one page renders, or null (404) when the cell is not a published
 * one. The count gate is applied here, from the same grouped query the sitemap
 * reads, so a URL typed by hand cannot reach a thin cell.
 */
function alt_facet_combo_data($industry_slug, $place_slug) {
    $cell = alt_facet_combo_resolve($industry_slug, $place_slug);
    if (!$cell) return null;
    // The cached grouped count decides first: a thin cell is a 404 without an
    // aggregate, so a hit on any of the hundreds of thin URLs is cheap.
    if (alt_facet_combo_count($cell) < alt_facet_combo_floor()) return null;
    $key = $cell['industry'] . '|' . $cell['place'];
    $cache_key = 'alt_facet_combo_' . md5(ALT_VERSION . '|' . get_option('alt_data_ver', 1) . '|' . $cell['kind'] . '|' . $key);
    $cached = get_transient($cache_key);
    if (is_array($cached)) return $cached;

    $base = alt_facet_combo_query_params($cell);
    $ar = new WP_REST_Request('GET');
    $ar->set_query_params(array_merge($base, array('include' => 'repeat_companies,series')));
    $agg = alt_api_aggregate_compute($ar);
    $totals = isset($agg['totals']) && is_array($agg['totals']) ? $agg['totals'] : array();
    $entries = (int) ($totals['entries'] ?? 0);
    if ($entries < alt_facet_combo_floor()) return null;

    $qr = new WP_REST_Request('GET');
    $qr->set_query_params(array_merge($base, array(
        'sort' => 'layoff_date', 'dir' => 'desc',
        'per_page' => (string) alt_facet_combo_visible_rows(), 'page' => '1',
    )));
    $q = alt_api_query_compute($qr);
    $events = array();
    foreach ((array) ($q['data'] ?? array()) as $row) {
        $sources = function_exists('alt_company_directory_row_sources') ? alt_company_directory_row_sources($row) : array();
        if (!$sources) continue;
        $row['sources'] = $sources;
        $row['company_url'] = function_exists('alt_company_directory_url_for_company')
            ? alt_company_directory_url_for_company((string) ($row['company_name'] ?? '')) : '';
        $events[] = $row;
    }

    $employers = array();
    foreach ((array) ($agg['repeat_companies'] ?? array()) as $entry) {
        $name = (string) ($entry[0] ?? '');
        if ($name === '') continue;
        $url = function_exists('alt_company_directory_url_for_company') ? alt_company_directory_url_for_company($name) : '';
        if ($url === '') continue;
        $employers[] = array('name' => $name, 'rounds' => (int) ($entry[1] ?? 0), 'url' => $url);
        if (count($employers) >= 8) break;
    }

    $place_phrase = alt_facet_phrase($cell['kind'], $cell['place_display']);
    $summary = alt_facet_combo_summary($cell['industry_display'], $place_phrase, $events, $entries, (int) ($totals['companies'] ?? 0));
    $data = array(
        'dim'          => 'combo',
        'cell'         => $cell,
        'industry'     => $cell['industry_display'],
        'place'        => $cell['place_display'],
        'place_phrase' => $place_phrase,
        'url'          => alt_facet_combo_url($cell['industry_display'], $cell['place_display']),
        'industry_url' => alt_facet_url('industry', $cell['industry_display']),
        'place_url'    => alt_facet_url($cell['kind'], $cell['place_display']),
        'entries'      => $entries,
        'jobs'         => (int) ($totals['jobs'] ?? 0),
        'ai_entries'   => (int) ($totals['ai_entries'] ?? 0),
        'companies'    => (int) ($totals['companies'] ?? 0),
        'min_date'     => (string) ($totals['min_date'] ?? ''),
        'max_date'     => alt_facet_clamp_today((string) ($totals['max_date'] ?? '')),
        'events'       => $events,
        'shown'        => count($events),
        'employers'    => $employers,
        'intro'        => $summary['intro'],
        'indexable'    => $summary['indexable'],
        'timeline'     => alt_timeline_by_year(array_map(function ($m) {
            $m = (array) $m;
            $m['date'] = (string) ($m['month'] ?? '');
            return $m;
        }, (array) ($agg['series'] ?? array())), (int) gmdate('Y')),
        'tracker_url'  => add_query_arg(array('industry' => $cell['industry'], $cell['kind'] => $cell['place']),
                                        home_url('/ai-layoff-tracker/')),
    );
    set_transient($cache_key, $data, 30 * MINUTE_IN_SECONDS);
    return $data;
}

/* ------------------------------------------------------------------ */
/* Request plumbing                                                    */
/* ------------------------------------------------------------------ */

function alt_facet_combo_register_routes() {
    add_rewrite_rule('^industry-layoffs/([^/]+)/in/([^/]+)/?$',
        'index.php?alt_combo_ind=$matches[1]&alt_combo_place=$matches[2]', 'top');
    add_rewrite_rule('^layoff-facet-combos-sitemap\.xml$', 'index.php?alt_combo_sitemap=1', 'top');
}
add_action('init', 'alt_facet_combo_register_routes', 1);

function alt_facet_combo_query_vars($vars) {
    $vars[] = 'alt_combo_ind'; $vars[] = 'alt_combo_place'; $vars[] = 'alt_combo_sitemap';
    return $vars;
}
add_filter('query_vars', 'alt_facet_combo_query_vars');

function alt_facet_combo_is_request() {
    return (string) get_query_var('alt_combo_ind') !== '' && (string) get_query_var('alt_combo_place') !== '';
}

function alt_facet_combo_current() {
    if (!alt_facet_combo_is_request()) return null;
    if (array_key_exists('alt_facet_combo_current', $GLOBALS)) return $GLOBALS['alt_facet_combo_current'];
    $GLOBALS['alt_facet_combo_current'] = alt_facet_combo_data(
        (string) get_query_var('alt_combo_ind'), (string) get_query_var('alt_combo_place'));
    return $GLOBALS['alt_facet_combo_current'];
}

/** Alias slugs (`/in/ca/`, `/in/usa/`) 301 to the canonical page; same loop guard as the facet pages. */
function alt_facet_combo_redirect_aliases() {
    if (!alt_facet_combo_is_request()) return;
    $ind_slug = sanitize_title((string) get_query_var('alt_combo_ind'));
    $place_slug = sanitize_title((string) get_query_var('alt_combo_place'));
    $cell = alt_facet_combo_resolve($ind_slug, $place_slug);
    if (!$cell) return;
    $c_ind = alt_facet_slug($cell['industry_display']);
    $c_place = alt_facet_slug($cell['place_display']);
    if ($c_ind === '' || $c_place === '' || $c_ind !== sanitize_title($c_ind) || $c_place !== sanitize_title($c_place)) return;
    if ($c_ind === $ind_slug && $c_place === $place_slug) return;
    $target = alt_facet_combo_url($cell['industry_display'], $cell['place_display']);
    if (!empty($_SERVER['QUERY_STRING'])) $target .= '?' . sanitize_text_field(wp_unslash($_SERVER['QUERY_STRING']));
    wp_safe_redirect($target, 301);
    exit;
}
add_action('template_redirect', 'alt_facet_combo_redirect_aliases', 1);

function alt_facet_combo_prepare_request() {
    if (!alt_facet_combo_is_request()) return;
    if (!alt_facet_combo_current()) {
        global $wp_query;
        $wp_query->set_404();
        status_header(404);
        if (!defined('DONOTCACHEPAGE')) define('DONOTCACHEPAGE', true);
        nocache_headers();
        return;
    }
    if (!headers_sent()) header('Cache-Control: public, max-age=600');
}
add_action('template_redirect', 'alt_facet_combo_prepare_request', 1);

function alt_facet_combo_template($template) {
    if (!alt_facet_combo_is_request() || !alt_facet_combo_current()) return $template;
    $custom = ALT_PLUGIN_DIR . 'templates/page-facet-combo.php';
    return file_exists($custom) ? $custom : $template;
}
add_filter('template_include', 'alt_facet_combo_template');

/* ------------------------------------------------------------------ */
/* SEO head                                                            */
/* ------------------------------------------------------------------ */

function alt_facet_combo_heading($data) {
    return $data['industry'] . ' layoffs in ' . $data['place_phrase'];
}

/** Query-led, no live totals in titles (owner rule 2026-12-13). */
function alt_facet_combo_title($data) {
    $now_year = (int) gmdate('Y');
    $latest = (int) substr((string) $data['max_date'], 0, 4);
    $heading = alt_facet_combo_heading($data);
    $title = $latest >= $now_year
        ? $heading . ' ' . $now_year . ': dates and sources'
        : $heading . ': ' . ($latest > 0 ? $latest . ' and history' : 'dates and sources');
    return mb_strlen($title, 'UTF-8') < 60 ? $title : $heading;
}

function alt_facet_combo_description($data) {
    $bits = 'Recorded ' . $data['industry'] . ' layoffs in ' . $data['place_phrase'];
    if ($data['min_date'] !== '' && $data['max_date'] !== '') {
        $from = substr($data['min_date'], 0, 4);
        $to = substr($data['max_date'], 0, 4);
        $bits .= ($from === $to) ? ', ' . $from : ', ' . $from . ' to ' . $to;
    }
    $bits .= ', by employer and month. ';
    if ((int) $data['ai_entries'] > 0) $bits .= 'Cases the employer attributed to AI are flagged. ';
    return $bits . 'Every entry links to the filing, WARN notice or report behind it.';
}

function alt_facet_combo_robots($robots) {
    $data = alt_facet_combo_current();
    if ($data && !$data['indexable']) $robots['noindex'] = true;
    return $robots;
}
add_filter('wp_robots', 'alt_facet_combo_robots');
add_filter('wpseo_robots', function ($robots) {
    $data = alt_facet_combo_current();
    return ($data && !$data['indexable']) ? 'noindex,follow' : $robots;
});
add_filter('rank_math/frontend/robots', function ($robots) {
    $data = alt_facet_combo_current();
    return ($data && !$data['indexable']) ? array('noindex', 'follow') : $robots;
});

function alt_facet_combo_canonical_filter($canonical) {
    $data = alt_facet_combo_current();
    return $data ? ($data['indexable'] ? $data['url'] : false) : $canonical;
}
add_filter('wpseo_canonical', 'alt_facet_combo_canonical_filter');
add_filter('rank_math/frontend/canonical', 'alt_facet_combo_canonical_filter');

add_filter('document_title_parts', function ($parts) {
    $data = alt_facet_combo_current();
    return $data ? array('title' => alt_facet_combo_title($data)) : $parts;
}, 5);
function alt_facet_combo_seo_title($title) {
    $data = alt_facet_combo_current();
    return $data ? alt_facet_combo_title($data) : $title;
}
add_filter('wpseo_title', 'alt_facet_combo_seo_title', 5);
add_filter('rank_math/frontend/title', 'alt_facet_combo_seo_title', 5);

function alt_facet_combo_seo_description($desc) {
    $data = alt_facet_combo_current();
    return $data ? alt_seo_cap_description(alt_facet_combo_description($data), 154) : $desc;
}
add_filter('wpseo_metadesc', 'alt_facet_combo_seo_description', 5);
add_filter('rank_math/frontend/description', 'alt_facet_combo_seo_description', 5);

function alt_facet_combo_head_fallback() {
    $data = alt_facet_combo_current();
    if (!$data) return;
    if (defined('WPSEO_VERSION') || class_exists('RankMath')) return;
    echo '<meta name="description" content="' . esc_attr(alt_facet_combo_seo_description('')) . '" />' . "\n";
    if ($data['indexable']) {
        echo '<link rel="canonical" href="' . esc_url($data['url']) . '" />' . "\n";
    } else {
        echo '<meta name="robots" content="noindex, follow" />' . "\n";
    }
}
add_action('wp_head', 'alt_facet_combo_head_fallback', 1);

/** Blog > AI Layoff Tracker > Industry > Industry layoffs > In place. */
function alt_facet_combo_trail($data) {
    return array_merge(alt_breadcrumbs_root(), array(
        array('name' => 'Industries', 'url' => home_url('/ai-layoff-tracker/')),
        array('name' => $data['industry'] . ' layoffs', 'url' => (string) $data['industry_url']),
        array('name' => 'In ' . $data['place_phrase'], 'url' => (string) $data['url']),
    ));
}

function alt_facet_combo_breadcrumbs() {
    $data = alt_facet_combo_current();
    if (!$data || !function_exists('alt_breadcrumbs_jsonld')) return;
    echo alt_breadcrumbs_jsonld(alt_facet_combo_trail($data));
}
add_action('wp_head', 'alt_facet_combo_breadcrumbs', 21);

/** Dataset node, indexable pages only, a slice of the tracker's own dataset. */
function alt_facet_combo_dataset_schema() {
    $data = alt_facet_combo_current();
    if (!$data || !$data['indexable']) return;
    $node = array(
        '@context'    => 'https://schema.org',
        '@type'       => 'Dataset',
        '@id'         => $data['url'] . '#dataset',
        'name'        => alt_facet_combo_heading($data) . ': recorded entries',
        'description' => alt_facet_combo_description($data),
        'url'         => $data['url'],
        'isPartOf'    => array('@id' => home_url('/ai-layoff-tracker/') . '#dataset'),
        'creator'     => array('@type' => 'Organization', 'name' => 'AskTheRecruiter'),
        'license'     => 'https://creativecommons.org/licenses/by/4.0/',
        'isAccessibleForFree' => true,
        'spatialCoverage' => $data['cell']['kind'] === 'state' ? $data['place'] . ', United States' : $data['place'],
    );
    if ($data['min_date'] !== '' && $data['max_date'] !== '') {
        $node['temporalCoverage'] = $data['min_date'] . '/' . $data['max_date'];
    }
    if (function_exists('alt_page_dataset_freshness')) $node += alt_page_dataset_freshness();
    echo '<script type="application/ld+json">' . wp_json_encode($node, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG) . "</script>\n";
}
add_action('wp_head', 'alt_facet_combo_dataset_schema', 22);

/* ------------------------------------------------------------------ */
/* Sitemap                                                             */
/* ------------------------------------------------------------------ */

function alt_facet_combo_sitemap_url() { return home_url('/layoff-facet-combos-sitemap.xml'); }

function alt_facet_combo_render_sitemap() {
    if ((string) get_query_var('alt_combo_sitemap') === '') return;
    if (!defined('DONOTCACHEPAGE')) define('DONOTCACHEPAGE', true);
    status_header(200);
    header('Content-Type: application/xml; charset=UTF-8');
    header('X-Robots-Tag: noindex, follow');
    echo '<?xml version="1.0" encoding="UTF-8"?>' . "\n";
    echo '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' . "\n";
    // Build the index first: it refreshes the per-cell state, and the dates must come from that same snapshot.
    $cells = alt_facet_combo_index();
    $state = get_option('alt_facet_combo_state', array());
    $state = is_array($state) ? $state : array();
    foreach ($cells as $c) {
        $mod = (string) ($state[alt_facet_combo_cell_key($c)]['d'] ?? '');
        echo alt_sitemap_url_line($c['url'], $mod);
    }
    echo '</urlset>';
    exit;
}
add_action('template_redirect', 'alt_facet_combo_render_sitemap', 0);

function alt_facet_combo_sitemap_index_entry($xml) {
    foreach (alt_facet_combo_floor_cells() as $c) {
        return $xml . '<sitemap><loc>' . esc_url(alt_facet_combo_sitemap_url()) . '</loc></sitemap>' . "\n";
    }
    return $xml;
}
add_filter('wpseo_sitemap_index', 'alt_facet_combo_sitemap_index_entry');
add_filter('rank_math/sitemap/index', 'alt_facet_combo_sitemap_index_entry');

add_action('alt_facet_combo_warm', 'alt_facet_combo_refresh');

/* ------------------------------------------------------------------ */
/* Hub links, rendered by the facet template                           */
/* ------------------------------------------------------------------ */

/**
 * "{Industry} layoffs by place" on an industry page, "Layoffs by sector in
 * {place}" on a state or country page. Only cells that are published pages, so
 * a link can never be a 404. Alphabetical, no counts, no ranking language.
 */
function alt_facet_combo_links_html($dim, $value, $display) {
    if (!in_array($dim, array('industry', 'state', 'country'), true)) return '';
    $rows = alt_facet_combo_links($dim, (string) $value);
    if (count($rows) < 1) return '';
    $h = $dim === 'industry'
        ? esc_html($display) . ' layoffs by place'
        : 'Layoffs by sector in ' . esc_html(alt_facet_phrase($dim, $display));
    $out = '<h2>' . $h . '</h2><ul class="alt-facet-links">';
    foreach ($rows as $c) {
        $label = $dim === 'industry' ? $c['place_display'] : $c['industry_display'];
        $out .= '<li><a href="' . esc_url($c['url']) . '">' . esc_html($label) . '</a>'
            . '</li>';
    }
    return $out . '</ul>';
}
