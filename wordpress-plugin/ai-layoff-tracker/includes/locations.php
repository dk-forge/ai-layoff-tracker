<?php
/**
 * One place hierarchy: city -> metro -> state or province -> country -> world region.
 * Source of truth: dk-forge/asktherecruiter-sandbox shared/locations/ (GeoNames, CC BY 4.0).
 * assets/locations.v1.json is a byte-identical copy; railway/tests pin its sha256.
 */
if (!defined('ABSPATH')) exit;

function alt_locations() {
    static $data;
    if ($data === null) {
        $file = dirname(__DIR__) . '/assets/locations.v1.json';
        $data = is_readable($file) ? json_decode(file_get_contents($file), true) : null;
        if (!is_array($data) || empty($data['cities'])) {
            $data = array('cities' => array(), 'metros' => array(), 'admin' => array(), 'countries' => array(), 'legacy' => array(), 'regions' => array());
        } else {
            $rows = array();
            foreach ($data['cities'] as $row) $rows[$row[0]] = $row;
            $data['cities'] = $rows;
        }
    }
    return $data;
}

/** City, metro, state, country and world region for a place ID, or null when unknown. */
function alt_locations_resolve($place) {
    if (!is_string($place) || $place === '') return null;
    $d = alt_locations();
    $place = $d['legacy'][$place] ?? $place;
    $out = array('place' => $place, 'city' => '', 'metro' => '', 'state' => '', 'country' => '', 'region' => '');
    if (isset($d['cities'][$place])) {
        $row = $d['cities'][$place];
        $out['city'] = $place; $out['metro'] = $row[5]; $out['state'] = $row[3]; $out['country'] = $row[2];
    } elseif (isset($d['metros'][$place])) {
        $out['metro'] = $place; $out['state'] = $d['metros'][$place]['a']; $out['country'] = $d['metros'][$place]['c'];
    } elseif (isset($d['admin'][$place])) {
        $out['state'] = $place; $out['country'] = $d['admin'][$place]['c'];
    } elseif (isset($d['countries'][$place])) {
        $out['country'] = $place;
    } else {
        return null;
    }
    $out['region'] = $d['countries'][$out['country']]['r'] ?? '';
    return $out;
}

function alt_locations_name($id) {
    $d = alt_locations();
    if (isset($d['cities'][$id])) return $d['cities'][$id][1];
    foreach (array('metros', 'admin', 'countries') as $set) {
        if (isset($d[$set][$id])) return $d[$set][$id]['n'];
    }
    return $d['regions'][$id] ?? '';
}

/** "City, State, Country" in the US, Canada and the UK; "City, Country" elsewhere. */
function alt_locations_label($place) {
    $r = alt_locations_resolve($place);
    if (!$r) return '';
    $first = $r['city'] ?: $r['metro'];
    $parts = $first ? array(alt_locations_name($first)) : array();
    if ($r['state'] && (in_array($r['country'], array('US', 'CA', 'GB'), true) || !$first)) $parts[] = alt_locations_name($r['state']);
    $parts[] = alt_locations_name($r['country']);
    return implode(', ', $parts);
}

/** Most specific first: the levels a digest may fall back through. */
function alt_locations_chain($place) {
    $r = alt_locations_resolve($place);
    return $r ? array_values(array_filter(array($r['city'], $r['metro'], $r['state'], $r['country'], $r['region']))) : array();
}

/** "the Netherlands", "the United States": place names that read with an article in a sentence. */
function alt_locations_spoken($id) {
    $name = alt_locations_name($id);
    $the = array('Netherlands', 'United States', 'United Kingdom', 'United Arab Emirates', 'Philippines', 'Bahamas', 'Gambia');
    return in_array($name, $the, true) ? 'the ' . $name : $name;
}

/**
 * The level a reader's digest or alert falls back to, so it is never empty.
 *
 * Walks city, metro, state, country, world region and stops at the first level
 * where $has_items(placeId) is true. Returns null when the place is unknown or
 * no level has anything. `note` is the labelled line to print above the items
 * when the reader's own place was empty ("Nothing new in Rotterdam this week,
 * here's the Netherlands."); it is '' when the reader's own place had items.
 */
function alt_locations_fallback($place, $has_items, $period = 'this week') {
    $chain = alt_locations_chain($place);
    if (!$chain) return null;
    foreach ($chain as $i => $level) {
        if (!call_user_func($has_items, $level)) continue;
        $note = $i === 0 ? '' : sprintf('Nothing new in %s %s, here\'s %s.',
            alt_locations_name($chain[0]), $period, alt_locations_spoken($level));
        return array('id' => $level, 'name' => alt_locations_name($level), 'requested' => $chain[0],
                     'fell_back' => $i > 0, 'note' => $note);
    }
    return null;
}
