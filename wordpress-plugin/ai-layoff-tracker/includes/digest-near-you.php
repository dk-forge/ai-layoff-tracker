<?php
/**
 * "NEAR YOU": a per-recipient digest section from the place a reader chose at
 * sign-up (todo#3738, owner ask 2026-12-25: local news and jobs, not the world).
 *
 * The place lives in subscribers.signup_places (includes/signup-places.php).
 * A layoff row carries a US state code and a country NAME, no city, so the
 * narrowest honest scope for a city or metro is its state; the heading says
 * which level matched. Fallback chain: state (US) -> country -> nothing, and
 * "nothing" means no section: the shared World sections still carry the mail.
 *
 * Rows are read, never invented: every line is a stored row with its own
 * figure and date. PURE where it can be: alt_near_you_scopes() and
 * alt_near_you_section() take plain arrays; only alt_near_you_rows() queries.
 * Tests: railway/tests/test_digest_near_you.py (php CLI).
 */
if (!defined('ABSPATH')) exit;

/**
 * Ordered scopes (narrowest first) for a reader's choices, or array().
 * Each: array('level' => 'state'|'country', 'state' => 'NY', 'country' => 'United States', 'name' => 'New York').
 * Pure given the location data passed in.
 */
function alt_near_you_scopes($signup_places, array $loc) {
    $choices = is_string($signup_places) ? json_decode($signup_places, true) : $signup_places;
    if (!is_array($choices)) return array();
    $values = array();
    if (!empty($choices['place']['value'])) $values[] = (string) $choices['place']['value'];
    foreach ((array) ($choices['other'] ?? array()) as $o) {
        if (!empty($o['value'])) $values[] = (string) $o['value'];
    }
    $out = array();
    foreach (array_slice($values, 0, 3) as $pi => $v) {
        $seen = array(); // per place: every place keeps its own full fallback chain; picks are de-duplicated later
        $r = function_exists('alt_locations_resolve') ? alt_locations_resolve($v) : null;
        if (!$r) continue;
        $cname = $loc['countries'][$r['country']]['n'] ?? '';
        $state = (strpos((string) $r['state'], 'US-') === 0) ? substr($r['state'], 3) : '';
        // The reader's own choice, kept apart from the scope that happens to have rows: the footer must
        // say what they chose, not the wider list a fallback landed on.
        $chosen = function_exists('alt_locations_name') ? (string) alt_locations_name($v) : '';
        if ($chosen === '') $chosen = (string) ($loc['admin'][$r['state']]['n'] ?? $cname);
        if ($state !== '' && !isset($seen['s' . $state])) {
            $seen['s' . $state] = true;
            $out[] = array('level' => 'state', 'state' => $state, 'country' => $cname, 'place' => $pi, 'chosen' => $chosen,
                           'name' => (string) ($loc['admin'][$r['state']]['n'] ?? $state));
        }
        if ($cname !== '' && !isset($seen['c' . $cname])) {
            $seen['c' . $cname] = true;
            $out[] = array('level' => 'country', 'state' => '', 'country' => $cname, 'place' => $pi, 'chosen' => $chosen, 'name' => $cname);
        }
    }
    return $out;
}

/**
 * The section for the first scope that has rows. $fetch(scope) returns rows
 * (company, job_count, d, url). Pure. null when nothing matches.
 */
function alt_near_you_pick(array $scopes, callable $fetch) {
    foreach ($scopes as $scope) {
        $rows = $fetch($scope);
        if ($rows) return array('scope' => $scope, 'rows' => $rows);
    }
    return null;
}

/**
 * One pick per chosen place (todo#3738: a reader with two places gets both, not only the first
 * that has rows). Scopes are grouped by their 'place' tag; each group keeps the narrowest-first
 * rule of alt_near_you_pick(). Returns a list of picks, possibly empty. Pure.
 */
function alt_near_you_pick_each(array $scopes, callable $fetch) {
    $groups = array();
    foreach ($scopes as $s) $groups[(int) ($s['place'] ?? 0)][] = $s;
    ksort($groups);
    $picks = array(); $shown = array();
    foreach ($groups as $g) {
        $p = alt_near_you_pick($g, $fetch);
        if (!$p) continue;
        $sc = $p['scope'];
        $key = $sc['level'] . '|' . $sc['state'] . '|' . $sc['country'];
        if (isset($shown[$key])) continue; // two places that land on the same scope show it once
        $shown[$key] = true;
        $picks[] = $p;
    }
    return $picks;
}

/** Joins the sections of several picks into one array('html','text') or null. Pure. */
function alt_near_you_sections(array $picks) {
    $html = ''; $text = array();
    foreach ($picks as $p) {
        $sec = alt_near_you_section($p);
        if (!$sec) continue;
        $html .= $sec['html'];
        $text[] = $sec['text'];
    }
    return $html === '' ? null : array('html' => $html, 'text' => implode("\n\n", $text));
}

/** array('html','text') or null. Pure. */
function alt_near_you_section(array $pick = null) {
    if (!$pick || empty($pick['rows'])) return null;
    $name = (string) $pick['scope']['name'];
    $head = 'Near you: ' . $name;
    $html = '<h2>' . esc_html($head) . '</h2><ul>';
    $text = $head . "\n";
    foreach ($pick['rows'] as $r) {
        $bits = array((string) $r['company']);
        if ((int) ($r['job_count'] ?? 0) > 0) $bits[] = number_format((int) $r['job_count']) . ' jobs';
        // "takes effect" is said only when a WARN row carries two different dates: some collectors
        // (Texas, DC) store the notice date in layoff_date when no effective date is filed, and the
        // table has no column that tells the two apart. A single WARN date therefore gets the
        // neutral "dated", a news row "reported", and a row without a source type the plain date.
        $st = strtolower((string) ($r['st'] ?? ''));
        $ts = !empty($r['d']) ? strtotime((string) $r['d'] . ' 00:00:00 UTC') : false;
        $eff = !empty($r['eff']) ? strtotime((string) $r['eff'] . ' 00:00:00 UTC') : false;
        $ann = !empty($r['ann']) ? strtotime((string) $r['ann'] . ' 00:00:00 UTC') : false;
        if ($st === 'warn' && $eff && $ann && $ann !== $eff) {
            $bits[] = 'takes effect ' . gmdate('j M Y', $eff);
            $bits[] = 'announced ' . gmdate('j M Y', $ann);
        } elseif ($ts) {
            $bits[] = ($st === 'news' ? 'reported ' : ($st !== '' ? 'dated ' : '')) . gmdate('j M Y', $ts);
        }
        $line = implode(', ', $bits);
        $url = (string) ($r['url'] ?? '');
        $html .= '<li>' . ($url !== '' ? '<a href="' . esc_url($url) . '">' . esc_html($line) . '</a>' : esc_html($line)) . '</li>';
        $text .= '- ' . $line . ($url !== '' ? ': ' . $url : '') . "\n";
    }
    $chosen = (string) ($pick['scope']['chosen'] ?? '');
    if ($chosen === '') $chosen = $name;
    $wider = $chosen !== $name ? ' This is the ' . $name . ' list for that place.' : '';
    $html .= '</ul><p style="font-size:13px;">Shown because you chose ' . esc_html($chosen)
           . ' when you subscribed.' . esc_html($wider) . ' Change it under Manage subscriptions.</p>';
    return array('html' => $html, 'text' => rtrim($text) . "\nShown because you chose " . $chosen . ' when you subscribed.' . $wider);
}

/** Stored rows for one scope in the send window. Only called per recipient with a place. */
function alt_near_you_rows($scope, $from, $to) {
    global $wpdb;
    $t = alt_db_table();
    $col = $scope['level'] === 'state' ? 'state' : 'country';
    $val = $scope['level'] === 'state' ? $scope['state'] : $scope['country'];
    if ($val === '') return array();
    $rows = $wpdb->get_results($wpdb->prepare(
        "SELECT id, company, job_count, COALESCE(announcement_date, layoff_date) d, layoff_date eff, announcement_date ann, source_type st, source_url FROM $t
          WHERE superset_of = 0 AND $col = %s
            AND (updated_at BETWEEN %s AND %s OR COALESCE(announcement_date, layoff_date) BETWEEN %s AND %s)
          ORDER BY job_count DESC, id DESC LIMIT 5",
        $val, $from . ' 00:00:00', $to . ' 23:59:59', $from, $to), ARRAY_A) ?: array();
    foreach ($rows as &$r) $r['url'] = (string) ($r['source_url'] ?? '');
    return $rows;
}

/** The one-line prompt for a reader with no saved place. Pure. */
function alt_near_you_prompt($manage_url) {
    $manage_url = (string) $manage_url;
    if ($manage_url === '') return null;
    $line = 'Want news and jobs for your own city? Pick your place';
    return array(
        'html' => '<p style="margin:0;">' . esc_html($line) . ': <a href="' . esc_url($manage_url) . '">choose your city</a>.</p>',
        'text' => $line . ': ' . $manage_url,
    );
}

/**
 * Per-recipient entry point for layoff-list readers. A reader with a saved
 * place gets "Near you" when rows match; a reader with none gets the one-line
 * prompt. null when neither applies. Never a reason to send on its own.
 */
function alt_near_you_section_for($row, $from, $to) {
    if (!function_exists('alt_locations')) return null;
    if (empty($row['signup_places'])) {
        return alt_near_you_prompt(function_exists('alt_prefs_url') ? alt_prefs_url($row) : '');
    }
    $scopes = alt_near_you_scopes((string) $row['signup_places'], alt_locations());
    if (!$scopes) return null;
    return alt_near_you_sections(alt_near_you_pick_each($scopes, function ($s) use ($from, $to) {
        return alt_near_you_rows($s, $from, $to);
    }));
}

/** ISO2 country of the reader's saved place, or ''. Used as the open-roles default. */
function alt_near_you_country($row) {
    if (empty($row['signup_places']) || !function_exists('alt_locations_resolve')) return '';
    $c = json_decode((string) $row['signup_places'], true);
    $r = alt_locations_resolve((string) ($c['place']['value'] ?? ''));
    return $r ? strtoupper((string) $r['country']) : '';
}
