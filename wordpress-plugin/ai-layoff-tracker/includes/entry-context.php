<?php
/**
 * Context block for a single layoff entry page (/layoff/{company}-{date}/).
 *
 * Measured 27 Dec 2026: about 95% of the words on an entry page are shared
 * page furniture (sign-up form, country lists, consent text). The entry's own
 * text is a few lines, so thousands of near-identical pages competed with the
 * pages that do carry the story. This block adds what a searcher would want
 * and that only our data has: the employer's other recorded events, how many
 * sourced events the tracker holds for the same sector and place in the same
 * year, what the source type means, and links up to the pages that hold the
 * wider picture. Every figure is a count of sourced events read live from the
 * query layer. It never ranks a place or a sector; coverage differs by both.
 */
if (!defined('ABSPATH')) exit;

/** Query-layer read; returns array('total' => int, 'rows' => array) or null on a failed read. */
function alt_entry_context_query(array $params, $per_page) {
    if (!function_exists('alt_api_query_compute') || !class_exists('WP_REST_Request')) return null;
    global $wpdb;
    $r = new WP_REST_Request('GET');
    $r->set_query_params(array_merge($params, array(
        'sourced' => '1', 'exclude_supersets' => '1',
        'sort' => 'layoff_date', 'dir' => 'desc', 'per_page' => (string) $per_page,
    )));
    $out = alt_api_query_compute($r);
    if (!is_array($out) || !isset($out['total']) || (isset($wpdb) && (string) $wpdb->last_error !== '')) return null;
    return array('total' => (int) $out['total'], 'rows' => (array) ($out['data'] ?? array()));
}

/**
 * What the source is, chosen from source_type (the tier comes from the type; the
 * verification level can only downgrade it, see alt_trust_tier). Unknown types
 * get a neutral line rather than a guess.
 */
function alt_entry_context_source_sentence($source_type, $verification_level = '') {
    $t = strtolower(trim((string) $source_type));
    $official = array(
        '8k'          => 'This entry rests on an SEC filing (Form 8-K), a document the employer filed itself.',
        'warn'        => 'This entry rests on a WARN notice, an official layoff notice filed with a government labour agency.',
        'federal_rif' => 'This entry rests on a US federal government reduction-in-force record.',
        'filing'      => 'This entry rests on an official filing.',
    );
    if (isset($official[$t])) {
        $s = $official[$t];
        if (function_exists('alt_trust_tier') && alt_trust_tier($t, $verification_level) !== 'verified') {
            $s .= ' The tracker lists it as reported, not verified.';
        }
        return $s;
    }
    if ($t === 'press_release') return 'This entry rests on a statement published by the employer.';
    if ($t === 'erm') return 'This entry rests on a European Restructuring Monitor record (Eurofound), which compiles press and official sources.';
    if ($t === 'news') return 'This entry rests on a news report, which is a secondary source; the link above goes to it.';
    return 'The source for this entry is linked above.';
}

/** Pure: assemble the HTML from already-read facts. */
function alt_entry_context_render(array $f) {
    $h = '<section class="alt-single-block alt-entry-context"><span class="alt-detail-h">Context from the tracker</span>';
    $name = esc_html($f['company']);
    $h .= '<p>' . esc_html($f['source_sentence']) . '</p>';

    if ($f['employer_total'] !== null && $f['employer_total'] > 1) {
        $h .= '<p>' . $name . ' has ' . (int) $f['employer_total'] . ' sourced events in the tracker.';
        if ($f['employer_others']) {
            $h .= ' The other most recent ones:</p><ul>';
            foreach ($f['employer_others'] as $o) {
                $when = esc_html($o['date'] !== '' ? $o['date'] : 'date unknown');
                $h .= '<li>' . ($o['url'] !== '' ? '<a href="' . esc_url($o['url']) . '">' . $when . '</a>' : $when)
                    . ': ' . esc_html(number_format_i18n((int) $o['jobs'])) . ' jobs</li>';
            }
            $h .= '</ul>';
        } else {
            $h .= '</p>';
        }
    }

    if ($f['cell_total'] !== null && $f['cell_total'] > 0 && $f['industry'] !== '' && $f['place'] !== '' && $f['year'] > 0) {
        $h .= '<p>In ' . (int) $f['year'] . ' the tracker holds ' . (int) $f['cell_total'] . ' sourced '
            . ($f['cell_total'] === 1 ? 'event' : 'events') . ' in ' . esc_html($f['industry']) . ' in ' . esc_html($f['place'])
            . '. That is a count of what is recorded, not a measure of how many cuts happened; coverage differs by place and sector.</p>';
    }

    $links = array();
    foreach ((array) $f['links'] as $l) {
        $links[] = '<li><a href="' . esc_url($l['url']) . '">' . esc_html($l['label']) . '</a></li>';
    }
    if ($links) $h .= '<p>Keep reading:</p><ul>' . implode('', $links) . '</ul>';

    return $h . '</section>';
}

/** Gather the facts for one entry array (alt_entry_to_array shape) and render. */
function alt_entry_context_html(array $e) {
    $name = trim((string) ($e['company_name'] ?? ''));
    if ($name === '') return '';
    $date = (string) ($e['layoff_date'] ?? '');
    $year = preg_match('/^(\d{4})-\d{2}-\d{2}$/', $date, $m) ? (int) $m[1] : 0;
    $industry = trim((string) ($e['industry'] ?? ''));
    $country = trim((string) ($e['country'] ?? ''));
    // Not places: a sentence or a link about "Multiple countries" would say nothing.
    if (in_array(strtolower($country), array('multiple countries', 'global', 'worldwide', 'unknown', 'other'), true)) $country = '';
    $state = trim((string) ($e['state'] ?? ''));
    $self_url = (string) ($e['permalink'] ?? '');
    $cache_key = 'alt_entry_context_' . (int) ($e['id'] ?? 0) . '_' . md5((string) get_option('alt_data_ver', 1) . '|' . ALT_VERSION);
    if (!empty($e['id'])) {
        $hit = get_transient($cache_key);
        if (is_string($hit) && $hit !== '') return $hit;
    }
    $reads_ok = true;

    $f = array('company' => $name, 'source_sentence' => alt_entry_context_source_sentence((string) ($e['source_type'] ?? ''), (string) ($e['verification_level'] ?? '')),
        'employer_total' => null, 'employer_others' => array(), 'cell_total' => null,
        'industry' => $industry, 'place' => $country, 'year' => $year, 'links' => array());

    // The employer's other events.
    if (function_exists('alt_company_key')) {
        $norm = function_exists('alt_normalize_company_ws') ? alt_normalize_company_ws($name) : $name;
        $key = alt_company_key($norm);
        if ($key !== '') {
            $q = alt_entry_context_query(array('company_key' => $key), 7);
            if ($q === null) $reads_ok = false;
            if ($q !== null) {
                $f['employer_total'] = $q['total'];
                foreach ($q['rows'] as $row) {
                    $row = (array) $row;
                    $url = (string) ($row['permalink'] ?? '');
                    if ($url !== '' && $url === $self_url) continue;
                    // A row with no page of its own is this entry only when date, count and source all match.
                    if ($url === '' && (string) ($row['layoff_date'] ?? '') === $date && (int) ($row['job_count'] ?? 0) === (int) ($e['job_count'] ?? -1)
                        && (string) ($row['source_url'] ?? '') === (string) ($e['source_url'] ?? '')) continue;
                    $f['employer_others'][] = array('url' => $url, 'date' => (string) ($row['layoff_date'] ?? ''), 'jobs' => (int) ($row['job_count'] ?? 0));
                    if (count($f['employer_others']) >= 5) break;
                }
            }
        }
    }

    // Same sector, same place, same year.
    if ($industry !== '' && $country !== '' && $year > 0) {
        $q = alt_entry_context_query(array('industry' => $industry, 'country' => $country, 'years' => (string) $year), 1);
        if ($q === null) $reads_ok = false;
        if ($q !== null) $f['cell_total'] = $q['total'];
    }

    // Links up: only to pages that exist and are indexable.
    $floor = function_exists('alt_facet_indexable_floor') ? alt_facet_indexable_floor() : 10;
    $has = function ($dim, $val) use ($floor) {
        return $val !== '' && function_exists('alt_facet_count') && function_exists('alt_facet_url') && alt_facet_count($dim, $val) >= $floor;
    };
    if ($has('industry', $industry)) $f['links'][] = array('url' => alt_facet_url('industry', $industry), 'label' => $industry . ' layoffs in the tracker');
    if ($has('country', $country)) $f['links'][] = array('url' => alt_facet_url('country', $country), 'label' => 'Layoffs recorded in ' . $country);
    if ($has('state', $state)) $f['links'][] = array('url' => alt_facet_url('state', $state), 'label' => 'Layoffs recorded in ' . $state);
    if ($industry !== '' && function_exists('alt_facet_combo_published') && function_exists('alt_facet_combo_url')) {
        foreach (alt_facet_combo_published(false) as $c) {
            if (($c['industry'] ?? '') === $industry && in_array(($c['place'] ?? ''), array($country, $state), true)) {
                $f['links'][] = array('url' => alt_facet_combo_url($c['industry_display'] ?? $industry, $c['place_display'] ?? $c['place']),
                    'label' => $industry . ' layoffs in ' . ($c['place_display'] ?? $c['place']));
                break;
            }
        }
    }
    if ($year > 0 && function_exists('alt_report_months_lastmod')) {
        $ym = substr($date, 0, 7);
        $months = alt_report_months_lastmod();
        if (is_array($months) && isset($months[$ym])) {
            $f['links'][] = array('url' => home_url('/ai-layoff-tracker/report/' . $ym . '/'), 'label' => 'The ' . gmdate('F Y', strtotime($date)) . ' layoffs report');
        }
    }
    $f['links'][] = array('url' => home_url('/ai-layoff-tracker/'), 'label' => 'The AI Layoff Tracker: all documented layoffs');

    $html = alt_entry_context_render($f);
    // Only a fully successful read is stored; a failed one is retried on the next view.
    if ($reads_ok && !empty($e['id'])) set_transient($cache_key, $html, 6 * HOUR_IN_SECONDS);
    return $html;
}
