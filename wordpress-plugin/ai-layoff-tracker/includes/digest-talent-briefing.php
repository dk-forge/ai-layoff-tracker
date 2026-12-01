<?php
/**
 * THE TALENT BRIEFING ("Who's hiring"), the same shape as the layoff briefing
 * (digest-briefing.php) for the talent section: an opening sentence, at a
 * glance by region, three things worth knowing, biggest hiring this period
 * grouped Around the world, an 8-week trend with a plain summary, top
 * industries and countries, and explore links. Daily, weekly and monthly
 * lengths come from the same parts.
 *
 * THE UNIT IS A SIGNAL, NOT A JOB. Talent rows are published indications
 * (mostly unverified reports), so every figure here counts signals and the
 * noun comes from alt_digest_talent_signal_noun, never "jobs".
 *
 * WHY THE ROWS ARE READ, NOT ONLY /talent/v1/aggregate. Its by_country list is
 * capped (40 entries in Week 44 2026 summed to 542 of 921 signals), so a
 * "not recorded" bucket computed from it would absorb the capped tail and
 * be wrong. Regions, countries and industries are counted from every row of
 * the window instead, and the row count must equal the aggregate total: if
 * it does not, those claims are HELD (omitted and logged), never estimated.
 *
 * Rule-based text only. Switch: option `alt_digest_talent_briefing_tiers`
 * (default all three tiers; `none` restores alt_digest_compose_talent).
 */

if (!defined('ABSPATH')) exit;

function alt_talent_briefing_enabled($freq) {
    $freq = strtolower(trim((string) $freq));
    $tiers = function_exists('get_option')
        ? (string) get_option('alt_digest_talent_briefing_tiers', 'daily,weekly,monthly')
        : 'daily,weekly,monthly';
    return in_array($freq, array_map('trim', explode(',', strtolower($tiers))), true);
}

function alt_talent_industry_label($slug) {
    $map = array('energy_utilities' => 'Energy & Utilities', 'retail_ecommerce' => 'Retail & E-commerce',
                 'food_beverage' => 'Food & Beverage', 'financial_services' => 'Financial Services',
                 'media_entertainment' => 'Media & Entertainment', 'real_estate' => 'Real Estate',
                 'travel_hospitality' => 'Travel & Hospitality');
    $slug = strtolower(trim((string) $slug));
    if ($slug === '') return '';
    return $map[$slug] ?? ucwords(str_replace('_', ' ', $slug));
}

function alt_talent_country_name($code) {
    $code = strtoupper(trim((string) $code));
    if ($code === 'GB') return 'United Kingdom';
    if ($code === 'US') return 'United States';
    if ($code === 'AE') return 'United Arab Emirates';
    $n = function_exists('alt_digest_iso2_country_name') ? alt_digest_iso2_country_name($code) : '';
    return $n !== '' ? $n : $code;
}

function alt_talent_fetch($from, $to, $kind) {
    $agg = alt_briefing_get('/talent/v1/aggregate', array('since' => $from, 'until' => $to));
    $rows = array();
    $complete = false;
    for ($page = 1; $page <= 40; $page++) {
        $q = alt_briefing_get('/talent/v1/query', array('since' => $from, 'until' => $to,
                                                       'per_page' => 200, 'page' => $page));
        if (!is_array($q) || !isset($q['rows'])) break;
        foreach ((array) $q['rows'] as $r) $rows[] = (array) $r;
        if (count($rows) >= (int) ($q['total'] ?? 0) || !$q['rows']) { $complete = true; break; }
    }
    $weeks = array();
    if ($kind !== 'daily') {
        $ft = strtotime(alt_briefing_monday($to) . ' 00:00:00 UTC');
        for ($k = 7; $k >= 0; $k--) {
            $w_from = gmdate('Y-m-d', $ft - 7 * $k * DAY_IN_SECONDS);
            $w_to = gmdate('Y-m-d', $ft - 7 * $k * DAY_IN_SECONDS + 6 * DAY_IN_SECONDS);
            $w = ($kind === 'weekly' && $k === 0) ? $agg
                : alt_briefing_get('/talent/v1/aggregate', array('since' => $w_from, 'until' => $w_to));
            $weeks[] = array('from' => $w_from, 'to' => $w_to,
                             'n' => (is_array($w) && isset($w['total'])) ? (int) $w['total'] : null);
        }
    }
    $wtd = null;
    if ($kind === 'daily') {
        $w = alt_briefing_get('/talent/v1/aggregate', array('since' => alt_briefing_monday($to), 'until' => $to));
        $wtd = (is_array($w) && isset($w['total'])) ? (int) $w['total'] : null;
    }
    return array('from' => $from, 'to' => $to, 'kind' => $kind, 'agg' => $agg,
                 'rows' => $complete ? $rows : null, 'weeks' => $weeks, 'wtd' => $wtd,
                 'late_raw' => $kind === 'daily' ? alt_talent_fetch_late($from) : null);
}

/**
 * LATE-ARRIVING SIGNALS (owner, todo#3364). The window is the source's own
 * published_date (the talent API falls back to the capture date only when a
 * row has none), so a signal we captured today from a story published four
 * days ago sits in a window that already went out and reached no email: 46 of
 * 131 hiring signals in 14 days (1 to 13 days late). This reads the hiring
 * rows published in the 30 days BEFORE the window; alt_talent_late_rows()
 * then keeps the ones captured since the last edition. Null when the read
 * failed or was cut short, so the block is omitted, never estimated.
 */
function alt_talent_late_lookback_days() {
    return 30;
}

/**
 * THE CUTOFF IS STORED, NOT RECOMPUTED (Codex review of #733). "Now minus 24h"
 * repeats or skips signals whenever two editions are not exactly 24 hours apart
 * (the 06:07 Eastern slot is 23 or 25 hours from the last across a DST change;
 * a runner can be late). So the span a daily owns is (previous edition's own
 * cutoff, this edition's cutoff], where a cutoff is the time the edition was
 * composed, stored the moment it is delivered (alt_talent_late_commit). Two
 * consecutive editions share one boundary, so no signal falls in both or in
 * neither, whatever the gap. Option `alt_talent_late_cutoff`:
 * array('cutoff' => unix time of the last delivered daily, 'pending' => send id => compose time).
 */
function alt_talent_late_state() {
    $st = function_exists('get_option') ? get_option('alt_talent_late_cutoff', array()) : array();
    if (!is_array($st)) $st = array();
    return array('cutoff' => (int) ($st['cutoff'] ?? 0),
                 'pending' => is_array($st['pending'] ?? null) ? $st['pending'] : array());
}

/** Largest gap a stored cutoff is trusted across; older, or in the future, falls back to 24 hours. */
function alt_talent_late_max_gap_days() {
    return 14;
}

/** The start (exclusive) of this edition's capture span. */
function alt_talent_late_lower($now) {
    $c = alt_talent_late_state()['cutoff'];
    if ($c > 0 && $c < $now && ($now - $c) <= alt_talent_late_max_gap_days() * DAY_IN_SECONDS) return $c;
    return $now - 24 * HOUR_IN_SECONDS;   // first edition, or a cutoff we cannot trust
}

/** Remember a SENT-LIST edition's compose time until it is delivered (send id above 0 only). */
function alt_talent_late_note_pending($send_id, $now) {
    $send_id = (int) $send_id;
    if ($send_id <= 0 || !function_exists('update_option')) return;
    $st = alt_talent_late_state();
    $st['pending'][$send_id] = (int) $now;
    $st['pending'] = array_slice($st['pending'], -5, null, true);
    update_option('alt_talent_late_cutoff', $st, false);
}

/**
 * The daily was delivered: its compose time is now the committed cutoff. Called
 * by both senders after a message really went out; a preview, a dry run or an
 * undelivered run never calls it, so they cannot consume a signal.
 */
function alt_talent_late_commit($send_id, $freq = 'daily') {
    $send_id = (int) $send_id;
    if ($send_id <= 0 || strtolower(trim((string) $freq)) !== 'daily' || !function_exists('update_option')) return;
    $st = alt_talent_late_state();
    $at = (int) ($st['pending'][$send_id] ?? 0);
    unset($st['pending'][$send_id]);
    if ($at > $st['cutoff']) $st['cutoff'] = $at;
    update_option('alt_talent_late_cutoff', $st, false);
}

function alt_talent_fetch_late($from) {
    $t = strtotime($from . ' 00:00:00 UTC');
    if ($t === false) return null;
    $since = gmdate('Y-m-d', $t - alt_talent_late_lookback_days() * DAY_IN_SECONDS);
    $until = gmdate('Y-m-d', $t - DAY_IN_SECONDS);
    $rows = array();
    for ($page = 1; $page <= 10; $page++) {
        $q = alt_briefing_get('/talent/v1/query', array('since' => $since, 'until' => $until,
            'direction' => 'hiring', 'sort' => 'newest', 'per_page' => 200, 'page' => $page));
        if (!is_array($q) || !isset($q['rows'])) return null;
        foreach ((array) $q['rows'] as $r) $rows[] = (array) $r;
        if (count($rows) >= (int) ($q['total'] ?? 0) || !$q['rows']) return $rows;
    }
    return null;
}

/**
 * The late rows this edition owns: hiring, an announced plan (a job-board
 * reading is dated by its scan, so it is never late), published before the
 * window, CAPTURED after the previous delivered edition's cutoff and up to this
 * one's, and not already a row of the window. Consecutive editions share one
 * cutoff, so a row's capture time falls in exactly one edition's span: it is listed once, and the
 * published-date window of every edition is untouched (report totals do not
 * change). Ranked by stated roles, like the window's own plans.
 */
function alt_talent_late_rows($raw, $from, $now, $window_rows, $lo = null) {
    if (!is_array($raw)) return null;
    if ($lo === null) $lo = alt_talent_late_lower($now);
    $seen = array();
    foreach ((array) $window_rows as $r) $seen[(string) ($r['signal_id'] ?? '')] = true;
    $out = array();
    foreach ($raw as $r) {
        $id = (string) ($r['signal_id'] ?? '');
        if ($id === '' || isset($seen[$id])) continue;
        if (($r['signal_direction'] ?? '') !== 'hiring' || alt_talent_hiring_type($r) !== 'plan') continue;
        $pub = trim((string) ($r['published_date'] ?? ''));
        if (!preg_match('/^\d{4}-\d{2}-\d{2}/', $pub) || substr($pub, 0, 10) >= $from) continue;
        $cap = strtotime(trim((string) ($r['captured_at'] ?? '')) . ' UTC');
        if ($cap === false || $cap <= $lo || $cap > $now) continue;
        $seen[$id] = true;
        $out[] = $r;
    }
    usort($out, function ($a, $c) {
        return alt_talent_headcount($c) - alt_talent_headcount($a)
            ?: strcmp((string) ($c['materiality'] ?? ''), (string) ($a['materiality'] ?? ''));
    });
    return alt_talent_merge_employer_lines($out);
}

function alt_talent_headcount($r) {
    return (int) preg_replace('/\D.*$/', '', (string) ($r['headcount'] ?? ''));
}

function alt_talent_model($b, $now = null) {
    $now = ($now === null) ? time() : (int) $now;
    $agg = $b['agg'];
    if (!is_array($agg) || !isset($agg['total'])) return null;
    $total = (int) $agg['total'];
    if ($total <= 0) return null;
    $hiring_n = null;
    foreach ((array) ($agg['by_direction'] ?? array()) as $d) {
        if (($d['k'] ?? '') === 'hiring') $hiring_n = (int) $d['n'];
    }
    $m = array('from' => $b['from'], 'to' => $b['to'], 'kind' => $b['kind'], 'now' => $now,
               'range' => alt_digest_date_range($b['from'], $b['to']),
               'short' => alt_digest_short_range($b['from'], $b['to']),
               'edition' => alt_digest_edition_label($b['from'], $b['to']),
               'total' => $total, 'hiring' => (int) $hiring_n,
               'companies' => (int) ($agg['companies'] ?? 0),
               'headcount_n' => (int) ($agg['stated_headcount'] ?? 0),
               'noun' => alt_digest_talent_signal_noun($total, $hiring_n),
               'wtd' => $b['wtd'], 'held' => array(), 'checks' => array());
    $rows = $b['rows'];
    $m['rows'] = $rows;
    $countries = array();
    $industries = array();
    if ($rows !== null) {
        foreach ($rows as $r) {
            // Where the signal is, else the employer's HQ: the same COALESCE
            // /talent/v1/aggregate's by_country uses (checked below).
            $c = trim((string) ($r['country'] ?? ''));
            if ($c === '') $c = trim((string) ($r['hq_country'] ?? ''));
            if ($c !== '') {
                $name = alt_talent_country_name($c);
                $countries[$name] = ($countries[$name] ?? 0) + 1;
            }
            $i = alt_talent_industry_label($r['industry'] ?? '');
            if ($i !== '') $industries[$i] = ($industries[$i] ?? 0) + 1;
        }
        arsort($countries);
        arsort($industries);
    }
    $m['countries'] = $countries;
    $m['agg_countries'] = array();
    foreach ((array) ($agg['by_country'] ?? array()) as $c) {
        $m['agg_countries'][alt_talent_country_name($c['k'] ?? '')] = (int) ($c['n'] ?? 0);
    }
    $m['industries'] = $industries;
    list($m['regions'], $m['unplaced']) = alt_briefing_regions($countries, $total);
    $hire = array();
    foreach ((array) $rows as $r) {
        if (($r['signal_direction'] ?? '') !== 'hiring') continue;
        $hire[] = $r;
    }
    usort($hire, function ($a, $c) {
        return alt_talent_headcount($c) - alt_talent_headcount($a)
            ?: strcmp((string) ($c['materiality'] ?? ''), (string) ($a['materiality'] ?? ''));
    });
    $m['hire'] = $hire;
    // Signals published before the window and captured since the last edition
    // (daily only). Kept apart from the window's rows: totals reconcile to the
    // aggregate, which counts by published date.
    $m['late'] = array();
    $m['late_ok'] = true;
    if (($b['late_raw'] ?? null) !== null || $b['kind'] === 'daily') {
        $late = alt_talent_late_rows($b['late_raw'] ?? null, $b['from'], $now, $rows);
        if ($late === null) { $m['late_ok'] = false; } else { $m['late'] = $late; }
    }
    $m['weeks'] = array();
    foreach ((array) $b['weeks'] as $w) {
        $settle = (int) floor(($now - strtotime($w['to'] . ' 23:59:59 UTC')) / DAY_IN_SECONDS) + 1;
        $w['provisional'] = $settle < alt_briefing_settle_days();
        $m['weeks'][] = $w;
    }
    $settled = array();
    foreach ($m['weeks'] as $i => $w) {
        if ($i === count($m['weeks']) - 1 && $w['provisional']) continue;
        if ($w['n'] !== null) $settled[] = $w['n'];
    }
    $m['avg'] = $settled ? array_sum($settled) / count($settled) : null;
    $m['median'] = alt_briefing_median(array_column($m['weeks'], 'n'));
    $m['outliers'] = array();
    if ($m['median']) {
        foreach ($m['weeks'] as $w) {
            if ($w['n'] !== null && $w['n'] > alt_briefing_outlier_factor() * $m['median']) $m['outliers'][] = $w;
        }
    }
    $m['provisional'] = ((int) floor(($now - strtotime($b['to'] . ' 23:59:59 UTC')) / DAY_IN_SECONDS) + 1) < alt_briefing_settle_days();
    alt_talent_checks($m);
    $m['findings'] = alt_talent_findings($m);
    foreach ($m['held'] as $h) {
        if (function_exists('error_log')) error_log('[alt-talent-briefing] held ' . $h['claim'] . ': ' . $h['why']);
    }
    return $m;
}

/** Pre-send checks, same contract as alt_briefing_checks: a FAIL holds the claim. */
function alt_talent_checks(&$m) {
    $hold = function ($claim, $why) use (&$m) { $m['held'][] = array('claim' => $claim, 'why' => $why); };
    if ($m['rows'] === null) {
        $m['checks']['rows_reconcile'] = 'UNKNOWN';
        $hold('geography', 'row list unavailable or incomplete');
    } elseif (count($m['rows']) !== $m['total']) {
        $m['checks']['rows_reconcile'] = 'FAIL';
        $hold('geography', count($m['rows']) . ' rows read, aggregate says ' . $m['total']);
    } else {
        $m['checks']['rows_reconcile'] = 'PASS';
    }
    // The row-derived country counts must match the aggregate's own list for
    // every country it names (that list is capped, so only its entries).
    if ($m['checks']['rows_reconcile'] === 'PASS') {
        $off = array();
        foreach ($m['agg_countries'] as $c => $n) {
            if ((int) ($m['countries'][$c] ?? 0) !== $n) $off[] = $c;
        }
        $m['checks']['countries_match_aggregate'] = $off ? 'FAIL' : 'PASS';
        if ($off) {
            $m['checks']['rows_reconcile'] = 'FAIL';
            $hold('geography', 'country counts differ from the aggregate for ' . implode(', ', array_slice($off, 0, 5)));
        }
    }
    if ($m['checks']['rows_reconcile'] !== 'PASS') {
        $m['regions'] = array(); $m['countries'] = array(); $m['industries'] = array(); $m['hire'] = array();
    }
    $sum = array_sum(array_column($m['regions'], 'jobs'));
    $ok = !$m['regions'] || $sum === $m['total'];
    foreach ($m['regions'] as $r) {
        if ($r['sub'] && array_sum(array_column($r['sub'], 1)) !== $r['jobs']) $ok = false;
    }
    $m['checks']['regions_reconcile'] = $ok ? 'PASS' : 'FAIL';
    if (!$ok) { $hold('regions', "region rows sum to $sum, total is {$m['total']}"); $m['regions'] = array(); }
    $ids = array();
    $dups = array();
    foreach ((array) $m['rows'] as $r) {
        $id = (string) ($r['signal_id'] ?? '');
        if ($id !== '' && isset($ids[$id])) $dups[] = $id;
        $ids[$id] = true;
    }
    $m['checks']['duplicates'] = $dups ? 'FAIL' : 'PASS';
    if ($dups) {
        $hold('hiring list', 'duplicate signal ids ' . implode(',', array_slice($dups, 0, 5)));
        $seen = array();
        $m['hire'] = array_values(array_filter($m['hire'], function ($r) use (&$seen) {
            $id = (string) ($r['signal_id'] ?? '');
            if (isset($seen[$id])) return false;
            $seen[$id] = true;
            return true;
        }));
    }
    if ($m['kind'] === 'daily') {
        if (!$m['late_ok']) {
            $m['checks']['late_arrivals'] = 'UNKNOWN';
            $hold('late arrivals', 'earlier-dated rows unavailable or incomplete');
        } else {
            // Every late row is new to this edition: none is a row of the
            // window, none repeats, and each was published before it.
            $bad = array(); $lids = array();
            $win = array();
            foreach ((array) $m['rows'] as $r) $win[(string) ($r['signal_id'] ?? '')] = true;
            foreach ($m['late'] as $r) {
                $id = (string) ($r['signal_id'] ?? '');
                if (isset($win[$id]) || isset($lids[$id]) || substr((string) ($r['published_date'] ?? ''), 0, 10) >= $m['from']) $bad[] = $id;
                $lids[$id] = true;
            }
            $m['checks']['late_arrivals'] = $bad ? 'FAIL' : 'PASS';
            if ($bad) { $hold('late arrivals', 'rows repeat or sit inside the window: ' . implode(',', array_slice($bad, 0, 5))); $m['late'] = array(); }
        }
    }
    $gap = $m['weeks'] && in_array(null, array_column($m['weeks'], 'n'), true);
    $m['checks']['weeks_complete'] = $gap ? 'FAIL' : 'PASS';
    if ($gap) { $hold('trend', 'a week did not load'); $m['weeks'] = array(); $m['outliers'] = array(); }
    $m['checks']['outlier'] = $m['outliers'] ? 'NOTE' : 'PASS';
}

function alt_talent_findings($m) {
    $f = array();
    $t = $m['total'];
    if ($m['hiring'] > 0) {
        $f[] = alt_digest_count($m['hiring'], 'signal') . ' (' . alt_briefing_pct($m['hiring'], $t)
             . ') pointed to employers adding roles' . ($m['headcount_n'] > 0
                 ? ', and ' . alt_digest_count($m['headcount_n'], 'signal') . ' stated a headcount' : '') . '.';
    }
    if ($m['countries']) {
        $c = array_key_first($m['countries']);
        $f[] = $c . ' had the most signals, ' . alt_digest_number($m['countries'][$c]) . ' ('
             . alt_briefing_pct($m['countries'][$c], $t) . ').';
    }
    if ($m['hire']) {
        $top = $m['hire'][0];
        $hc = alt_talent_headcount($top);
        if ($hc > 0) {
            $f[] = 'The largest stated hiring plan was ' . alt_digest_clean_employer($top['company'])
                 . ', ' . alt_digest_number($hc) . ' roles' . (($top['city'] ?? '') !== '' ? ' in ' . $top['city'] : '') . '.';
        }
    }
    if (count($f) < 3 && $m['industries']) {
        $i = array_key_first($m['industries']);
        $f[] = $i . ' led the industries with ' . alt_digest_count($m['industries'][$i], 'signal') . '.';
    }
    return array_slice($f, 0, 3);
}

function alt_talent_opening($m) {
    $n = alt_digest_count($m['total'], $m['noun']);
    $lead = '';
    if ($m['hire']) {
        $top = $m['hire'][0];
        $where = ($top['city'] ?? '') !== '' ? $top['city'] : alt_talent_country_name($top['country'] ?? '');
        $lead = ', led by ' . alt_digest_clean_employer($top['company']) . ($where !== '' ? ' in ' . $where : '');
    }
    $hiring = $m['hiring'] > 0 ? ', ' . alt_digest_number($m['hiring']) . ' of them about adding roles' : '';
    if ($m['kind'] === 'daily') return 'On ' . $m['range'] . ', we recorded ' . $n . $hiring . $lead . '.';
    if ($m['kind'] === 'monthly') {
        return 'In ' . gmdate('F Y', strtotime($m['from'] . ' 00:00:00 UTC')) . ', we recorded ' . $n . $hiring . $lead . '.';
    }
    $tone = 'This week';
    if ($m['avg']) {
        $tone = ($m['total'] < 0.75 * $m['avg']) ? 'A quieter week'
              : (($m['total'] > 1.25 * $m['avg']) ? 'A busier week' : 'A typical week');
    }
    if ($m['provisional']) $tone .= ' so far';
    return $tone . ': ' . $n . $hiring . $lead . '.';
}

/**
 * THE TWO KINDS OF HIRING NUMBER, NEVER RANKED TOGETHER (owner, 2026-11-03).
 *
 * The Nov 3 daily ranked "Cohere 1,500 roles" (a plan an employer announced,
 * read from press) beside "ZipRecruiter 8 roles" (open listings counted on a
 * Greenhouse or Ashby board). They measure different things, so a reader
 * comparing them compares nothing. Each hiring row is labelled by type and
 * ranked only against rows of its own type. alt_digest_talent_is_scan is the
 * one test for "a job-board reading", shared with the rest of the digest.
 */
function alt_talent_hiring_type($r) {
    return alt_digest_talent_is_scan($r) ? 'listings' : 'plan';
}

/** Hiring rows split by type, each ranked by stated roles (largest first). */
function alt_talent_hiring_by_type($hire) {
    $out = array('plan' => array(), 'listings' => array());
    foreach ((array) $hire as $r) $out[alt_talent_hiring_type($r)][] = $r;
    foreach ($out as $k => $rows) {
        usort($rows, function ($a, $c) {
            return alt_talent_headcount($c) - alt_talent_headcount($a)
                ?: strcmp((string) ($c['materiality'] ?? ''), (string) ($a['materiality'] ?? ''));
        });
        $out[$k] = $k === 'plan' ? alt_talent_merge_employer_lines($rows) : $rows;
    }
    return $out;
}

/** "plans 1,500 roles" / "lists 8 open roles" / "plans to hire", for one row. */
function alt_talent_hiring_phrase($r) {
    $hc = alt_talent_headcount($r);
    if (alt_talent_hiring_type($r) === 'listings') {
        return $hc > 0 ? 'adds ' . alt_digest_count($hc, 'open role') . ' on its job board' : 'lists open roles';
    }
    return $hc > 0 ? 'plans ' . alt_digest_count($hc, 'role') : 'plans to hire';
}

/**
 * THE FEATURE BAR (owner review of the 2026-11-12 daily). "Universidad para la
 * Paz: 7 roles" and "Real Value Supermarket: roles not stated" sat in the
 * featured list beside 12,000- and 1,000-role plans. An announced plan is
 * featured on its own line only when it states at least this many roles;
 * smaller and unstated plans are still counted, and reached by "See all".
 */
function alt_talent_min_featured_roles() {
    return 25;
}

/** Host of a source URL without "www.", or ''. */
function alt_talent_source_host($r) {
    $h = strtolower((string) parse_url((string) ($r['source_url'] ?? ''), PHP_URL_HOST));
    return preg_replace('/^www\./', '', $h);
}

/**
 * MAY THIS PLAN'S NUMBER LEAD THE SUBJECT? (owner, 2026-11-12: "never lead the
 * subject with an unverified number"). The 12 Nov edition led with "Salute
 * plans 12,000 roles": a three-year goal, one video page, a figure Salute's
 * own release put at 10,000. A number leads only when it is
 *   - from a filed document (tier verified), or
 *   - corroborated: the same employer reported by two or more different
 *     publishers in the window.
 * Anything else is still listed, labelled with its single source.
 */
function alt_talent_plan_corroborated($r, $rows) {
    $tier = strtolower(trim((string) ($r['tier'] ?? ($r['confidence'] ?? ''))));
    if ($tier === 'verified') return true;
    $k = alt_talent_employer_key($r);
    if ($k === '') return false;
    $hosts = array();
    foreach ((array) $rows as $o) {
        $o = (array) $o;
        if (alt_talent_employer_key($o) !== $k || alt_digest_talent_is_scan($o)) continue;
        $h = alt_talent_source_host($o);
        if ($h !== '') $hosts[$h] = true;
    }
    return count($hosts) >= 2;
}

/**
 * A job-board row's figure is the NET CHANGE since our last scan, not the
 * board's size (the 12 Nov edition printed Cloudflare "12 roles, open
 * listings" for a board of 473). The board total is read from the row's own
 * headline, "(job board: 461 to 473)", and omitted when absent.
 */
function alt_talent_board_total($r) {
    if (preg_match('/job board:\s*[\d,]+\s+to\s+([\d,]+)/i', (string) ($r['headline'] ?? ''), $mm)) {
        return (int) str_replace(',', '', $mm[1]);
    }
    return 0;
}

/** "+12 open roles since our last scan, 473 listed" for a job-board row. */
function alt_talent_listing_figure($r) {
    $hc = alt_talent_headcount($r);
    $total = alt_talent_board_total($r);
    $s = $hc > 0 ? '+' . alt_digest_count($hc, 'open role') . ' since our last scan' : 'open roles changed';
    return $total > 0 ? $s . ', ' . alt_digest_number($total) . ' listed' : $s;
}

/**
 * The daily subject: the top hiring development, never a raw signal count.
 * Its number is shown only when alt_talent_plan_corroborated() allows it;
 * otherwise the subject names the employers and carries no figure.
 */
function alt_talent_daily_subject($m, $types, $n = null) {
    if ($n === null) $n = count($m['hire']);
    $top = $types['plan'][0] ?? null;
    if ($top !== null && alt_talent_plan_corroborated($top, $m['rows'])) {
        $where = trim((string) ($top['city'] ?? ''));
        if ($where === '') $where = alt_talent_country_name($top['country'] ?? '');
        $s = "Who's hiring: " . alt_digest_clean_employer($top['company']) . ' ' . alt_talent_hiring_phrase($top)
           . ($where !== '' ? ' in ' . $where : '');
        if ($n > 1) $s .= ' + ' . alt_digest_number($n - 1) . ' more';
        return $s;
    }
    $names = array();
    foreach (array_merge($types['plan'], $types['listings']) as $r) {
        $nm = alt_digest_clean_employer($r['company']);
        if ($nm !== '' && !in_array($nm, $names, true)) $names[] = $nm;
        if (count($names) === 3) break;
    }
    if (!$names) return '';
    $s = "Who's hiring: " . implode(', ', $names);
    if ($n > count($names)) $s .= ' + ' . alt_digest_number($n - count($names)) . ' more';
    return $s;
}

function alt_talent_employer_key($r) {
    $k = strtolower(trim((string) (($r['company_key'] ?? '') ?: ($r['company'] ?? ''))));
    $k = trim(preg_replace('/[.,]+/', ' ', $k));
    do {
        $before = $k;
        $k = trim(preg_replace('/\s+(incorporated|inc|limited|ltd|corporation|corp|llc|plc)$/i', '', $k));
    } while ($k !== $before);
    $k = preg_replace('/\s+/', ' ', $k);
    // AI is part of many distinct brands; only the confirmed alias is folded.
    return str_replace(' ', '', $k) === 'mistralai' ? 'mistral' : $k;
}

/** Presentation grouping only: distinct sizes, places and measures stay separate. */
function alt_talent_merge_employer_lines($rows) {
    $out = array(); $at = array();
    foreach ($rows as $r) {
        $employer = alt_talent_employer_key($r);
        $key = json_encode(array($employer, alt_talent_hiring_type($r), alt_talent_headcount($r),
            strtolower(trim((string) ($r['country'] ?? ''))), strtolower(trim((string) ($r['city'] ?? '')))));
        if ($employer === '') $key .= count($out);
        $source = array('name' => (string) ($r['source_name'] ?? ''), 'url' => (string) ($r['source_url'] ?? ''));
        if (isset($at[$key])) {
            $i = $at[$key];
            if (!in_array($source, $out[$i]['_email_sources'], true)) $out[$i]['_email_sources'][] = $source;
        } else {
            $at[$key] = count($out);
            $r['_email_sources'] = array($source);
            $out[] = $r;
        }
    }
    return $out;
}

/**
 * Employer -> verified job board URL, read only from the window's own
 * job-board rows (collector ats_boards: the board the collector itself read
 * open roles from). Nothing is guessed: an employer with no such row gets no
 * board link (owner feedback 2026-11-05).
 */
function alt_talent_job_boards($rows) {
    $out = array();
    foreach ((array) $rows as $r) {
        $r = (array) $r;
        if (strtolower(trim((string) ($r['collector'] ?? ''))) !== 'ats_boards') continue;
        $u = trim((string) ($r['source_url'] ?? ''));
        if ($u === '' || !preg_match('#^https://#i', $u)) continue;
        if (function_exists('alt_digest_external_link_ok') && !alt_digest_external_link_ok($u)) continue;
        $k = alt_talent_employer_key($r);
        if ($k !== '' && !isset($out[$k])) $out[$k] = $u;
    }
    return $out;
}

/**
 * "Europe led with 32 signals, followed by North America with 30." The
 * largest placed region by the SAME counts Notes prints; "Not recorded" and
 * the catch-all never lead. A tie names every tied region. The old line took
 * the first region of the fixed display order (owner feedback 2026-11-05).
 */
function alt_talent_region_lead($regions, $unplaced = 0) {
    $placed = array();
    foreach ((array) $regions as $r) {
        if ($r['region'] === 'Not recorded' || in_array($r['region'], array('Multiple countries', 'Other countries'), true)) continue;
        if ((int) $r['jobs'] > 0) $placed[] = $r;
    }
    if (!$placed) return '';
    usort($placed, function ($a, $c) { return (int) $c['jobs'] - (int) $a['jobs']; });
    $top = (int) $placed[0]['jobs'];
    // No region "leads" when signals with no country outnumber it (owner
    // review 2026-11-11): the unrecorded share is stated in the glance.
    if ((int) $unplaced >= $top) return '';
    $lead = array(); $rest = array();
    foreach ($placed as $r) { if ((int) $r['jobs'] === $top) $lead[] = $r['region']; else $rest[] = $r; }
    $names = count($lead) > 1
        ? implode(', ', array_slice($lead, 0, -1)) . ' and ' . end($lead)
        : $lead[0];
    $s = 'By region, ' . $names . ' led with ' . alt_digest_count($top, 'signal') . (count($lead) > 1 ? ' each' : '');
    if ($rest) $s .= ', followed by ' . $rest[0]['region'] . ' with ' . alt_digest_number((int) $rest[0]['jobs']);
    return $s . '.';
}

/**
 * One compact bullet per employer: flag, employer, number + type, place, source.
 * $opts: 'grouped' (the line sits under a country heading, so it names neither
 * flag nor country), 'published' (append the source's publication date, for
 * the late-arrival block).
 */
function alt_talent_daily_line($r, $send_id, $boards = array(), $opts = array()) {
    $grouped = !empty($opts['grouped']);
    $country = alt_talent_country_name($r['country'] ?? '');
    $flag = function_exists('alt_digest_iso2_flag') ? alt_digest_iso2_flag($r['country'] ?? '') : '';
    if ($flag === '' && function_exists('alt_digest_country_flag')) $flag = alt_digest_country_flag($country);
    // ONE neutral marker for every line with no recorded country (owner
    // review 2026-11-11), so a missing flag never reads as a rendering gap.
    if ($flag === '') { $flag = "\xf0\x9f\x8c\x90"; if ($country === '') $country = 'country not recorded'; }
    $hc = alt_talent_headcount($r);
    if (alt_talent_hiring_type($r) === 'listings') {
        $fig = alt_talent_listing_figure($r);
    } else {
        $fig = ($hc > 0 ? alt_digest_count($hc, 'role') : 'roles not stated') . ', announced plan';
    }
    $place = !empty($opts['by_city']) ? '' : ($grouped ? trim((string) ($r['city'] ?? ''))
                      : implode(', ', array_filter(array(trim((string) ($r['city'] ?? '')), $country))));
    if (!empty($opts['published']) && preg_match('/^\d{4}-\d{2}-\d{2}/', (string) ($r['published_date'] ?? ''))) {
        $place = trim($place . ($place !== '' ? ', ' : '') . 'published '
               . gmdate('j M', strtotime(substr($r['published_date'], 0, 10) . ' 00:00:00 UTC')));
    }
    $src = trim((string) ($r['source_url'] ?? ''));
    $source_html = array(); $source_text = array();
    foreach ($r['_email_sources'] ?? array(array('name' => $r['source_name'] ?? '', 'url' => $src)) as $source) {
        $u = trim((string) $source['url']);
        if ($u !== '' && function_exists('alt_digest_external_link_ok') && !alt_digest_external_link_ok($u)) $u = '';
        $name = trim((string) $source['name']) ?: 'source';
        // A job-board line links to the employer's careers page; the platform
        // behind it (Ashby, Greenhouse) means nothing to a reader (owner review 2026-12-01).
        if (alt_digest_talent_is_scan($r)) $name = 'View jobs';
        $source_html[] = $u !== '' ? '<a href="' . esc_url($u) . '">' . esc_html($name) . '</a>' : esc_html($name);
        $source_text[] = $name . ($u !== '' ? ' ' . $u : '');
    }
    $name = alt_digest_clean_employer($r['company']);
    $lead = (!$grouped && $flag !== '' ? $flag . ' ' : '') . $name;
    $tail = ($place !== '' ? " \xc2\xb7 " . $place : '');
    // The employer's verified job board, only when the window holds one for
    // this employer and it is not already the row's own source link.
    $board = (string) ($boards[alt_talent_employer_key($r)] ?? '');
    if ($board === $src) $board = '';
    $html = '<li data-alt="item-line"><strong>' . esc_html($lead) . '</strong>: ' . esc_html($fig . $tail)
          . " \xc2\xb7 " . implode(' / ', $source_html)
          . ($board !== '' ? " \xc2\xb7 " . '<a href="' . esc_url($board) . '">Open roles</a>' : '')
          . '</li>';
    $text = '  - ' . $lead . ': ' . $fig . $tail . " \xc2\xb7 " . implode(' / ', $source_text)
          . ($board !== '' ? " \xc2\xb7 Open roles " . $board : '') . "\n";
    return array($html, $text);
}

/**
 * Announced plans grouped by geography: region (fixed order), then country
 * (largest stated roles first), each with its rows in ranked order. A row
 * with neither a country nor an employer-HQ country sits under "Country not
 * recorded". The basis is the aggregate's own (signal country, else HQ).
 */
function alt_talent_group_by_geography($rows) {
    $tree = array();
    foreach ((array) $rows as $r) {
        $code = strtoupper(trim((string) ($r['country'] ?? '')));
        if ($code === '') $code = strtoupper(trim((string) ($r['hq_country'] ?? '')));
        $name = $code === '' ? '' : alt_talent_country_name($code);
        $region = 'Country not recorded';
        if ($name !== '') {
            $region = function_exists('alt_digest_world_region') ? alt_digest_world_region($name) : 'Other';
            if ($region === 'Other') $region = 'Other countries';
        }
        if (!isset($tree[$region][$code])) $tree[$region][$code] = array('code' => $code, 'name' => $name, 'rows' => array(), 'roles' => 0);
        $tree[$region][$code]['rows'][] = $r;
        $tree[$region][$code]['roles'] += alt_talent_headcount($r);
    }
    $order = array('North America', 'Europe', 'Middle East', 'Asia-Pacific', 'Latin America', 'Africa',
                   'Other countries', 'Country not recorded');
    // LARGEST FIRST (owner review 2026-12-01): a region is placed by the
    // biggest plan inside it; ties keep the fixed order above.
    $biggest = array();
    foreach ($tree as $region => $by_code) {
        $biggest[$region] = 0;
        foreach ($by_code as $c) foreach ($c['rows'] as $rw) $biggest[$region] = max($biggest[$region], alt_talent_headcount($rw));
    }
    $pos = array_flip($order);
    usort($order, function ($a, $b) use ($biggest, $pos) {
        return ($biggest[$b] ?? 0) - ($biggest[$a] ?? 0) ?: $pos[$a] - $pos[$b];
    });
    $out = array();
    foreach ($order as $region) {
        if (empty($tree[$region])) continue;
        $countries = array_values($tree[$region]);
        foreach ($countries as $ci => $cc) {
            $mx = 0; foreach ($cc['rows'] as $rw) $mx = max($mx, alt_talent_headcount($rw));
            $countries[$ci]['max'] = $mx;
        }
        usort($countries, function ($a, $c) {
            return $c['max'] - $a['max'] ?: $c['roles'] - $a['roles'] ?: count($c['rows']) - count($a['rows']) ?: strcmp($a['name'], $c['name']);
        });
        $out[] = array('region' => $region, 'countries' => $countries);
    }
    return $out;
}

/**
 * The announced plans under geography headings (region, then country with a
 * flag). The flag is decoration: it is hidden from assistive technology and
 * the country name is the text. Returns array(html, text).
 */
function alt_talent_geo_lines($rows, $send_id, $boards, $opts = array()) {
    $html = ''; $text = '';
    foreach (alt_talent_group_by_geography($rows) as $g) {
        $html .= '<h4 data-alt="geo-region">' . esc_html($g['region']) . '</h4>';
        $text .= $g['region'] . "\n";
        foreach ($g['countries'] as $c) {
            $flag = $c['code'] !== '' && function_exists('alt_digest_iso2_flag') ? alt_digest_iso2_flag($c['code']) : '';
            if ($flag === '' && $c['name'] !== '' && function_exists('alt_digest_country_flag')) $flag = alt_digest_country_flag($c['name']);
            if ($flag === '') $flag = "\xf0\x9f\x8c\x90";
            $name = $c['name'] !== '' ? $c['name'] : 'Country not recorded';
            $html .= '<h5 data-alt="geo-country"><span aria-hidden="true">' . esc_html($flag) . '</span> ' . esc_html($name) . '</h5>';
            $text .= '  ' . $flag . ' ' . $name . "\n";
            // Optional city level (DK 2026-12-01): region, country, then city,
            // so a reader in Seattle does not sift through Shanghai.
            $by_city = array();
            if (!empty($opts['by_city'])) {
                foreach ($c['rows'] as $r) {
                    $ct = trim((string) ($r['city'] ?? ''));
                    $by_city[$ct !== '' ? $ct : 'City not stated'][] = $r;
                }
                uksort($by_city, function ($a, $b) use ($by_city) {
                    if (($a === 'City not stated') !== ($b === 'City not stated')) return $a === 'City not stated' ? 1 : -1;
                    return count($by_city[$b]) - count($by_city[$a]) ?: strcmp($a, $b);
                });
                // No city on any row: no city label, just the lines.
                if (array_keys($by_city) === array('City not stated')) $by_city = array('' => $c['rows']);
            } else {
                $by_city = array('' => $c['rows']);
            }
            foreach ($by_city as $ct => $crows) {
                if ($ct !== '') {
                    $html .= '<p data-alt="geo-city" style="margin:6px 0 2px;font-size:13px;font-weight:700;color:#4a4d55;"><strong>' . esc_html($ct) . '</strong></p>';
                    $text .= '    ' . $ct . "\n";
                }
                $html .= '<ul>';
                foreach ($crows as $r) {
                    list($h, $t) = alt_talent_daily_line($r, $send_id, $boards, array_merge($opts, array('grouped' => true)));
                    $html .= $h; $text .= $t;
                }
                $html .= '</ul>';
            }
        }
    }
    return array($html, $text);
}

/**
 * The daily's glance box (owner, 2026-11-06): the four facts, the three
 * types defined one line each, and the reported-signals caveat beside it.
 * The window is stated here once; there is no separate dateline.
 */
function alt_talent_daily_method($m, $types, $n_hire, $n_other) {
    // WHAT EACH NUMBER IS, AND THAT THEY ADD UP (owner review 2026-11-12:
    // "Hiring signals: 9" beside "Employer-activity signals: 104 from 104
    // employers" did not say the two make the 113 below).
    $all = (int) $m['total'];
    $n_plan = count($types['plan']);
    $n_list = count($types['listings']);
    $facts = array('All signals: ' . alt_digest_number($all) . ' = ' . alt_digest_number($n_hire) . ' about hiring + '
                   . alt_digest_number($n_other) . ' other employer news');
    $split = array();
    if ($n_plan > 0) $split[] = alt_digest_count($n_plan, 'announced plan');
    if ($n_list > 0) $split[] = alt_digest_count($n_list, 'job-board change');
    if ($n_hire > 0) $facts[] = 'Hiring: ' . alt_digest_number($n_hire) . ($split && $n_plan + $n_list === $n_hire ? ' (' . implode(', ', $split) . ')' : '');
    if ($n_other > 0) {
        $facts[] = 'Other employer news: ' . alt_digest_number($n_other) . ' (funding, leadership, sites and pay, from '
                 . alt_digest_count(alt_talent_other_employers($m), 'employer') . '; not hiring counts)';
    }
    $best = null;
    foreach ((array) $m['regions'] as $r) {
        if ($r['region'] === 'Not recorded' || in_array($r['region'], array('Multiple countries', 'Other countries'), true)) continue;
        if ((int) $r['jobs'] > 0 && ($best === null || (int) $r['jobs'] > (int) $best['jobs'])) $best = $r;
    }
    $unplaced = (int) ($m['unplaced'] ?? 0);
    if ($best !== null && (int) $best['jobs'] > $unplaced) {
        // A tie names every tied region, as alt_talent_region_lead() does
        // below, so the glance and the region line never disagree.
        $tied = array();
        foreach ((array) $m['regions'] as $r) {
            if ($r['region'] === 'Not recorded' || in_array($r['region'], array('Multiple countries', 'Other countries'), true)) continue;
            if ((int) $r['jobs'] === (int) $best['jobs']) $tied[] = $r['region'];
        }
        $names = count($tied) > 1 ? implode(', ', array_slice($tied, 0, -1)) . ' and ' . end($tied) : $best['region'];
        $facts[] = (count($tied) > 1 ? 'Leading regions: ' : 'Leading region: ') . $names . ', '
                 . alt_digest_count((int) $best['jobs'], 'signal') . (count($tied) > 1 ? ' each' : '');
    }
    if ($unplaced > 0 && $all > 0) {
        $facts[] = 'Country not recorded: ' . alt_digest_number($unplaced) . ' of ' . alt_digest_count($all, 'signal')
                 . ' (' . (int) round(100 * $unplaced / $all) . '%)';
    }
    $defs = array("Announced plans are roles an employer or report says it will add; job-board changes are net new open roles on an employer's own careers board since our last scan.");
    if ($m['kind'] === 'daily' && $m['late']) {
        $defs[] = 'Plans found since the last edition but published earlier are listed once, in the edition after we captured them, and are not in the counts.';
    }
    // "Other employer news" is defined in its own glance fact, so it is not
    // repeated here (owner review 2026-11-11: said once).
    $text = "\nHow we count\n";
    foreach (array_merge($facts, $defs) as $fact) $text .= '  - ' . $fact . "\n";
    $text .= '  - Repeated reports of one employer plan are shown together with every source.' . "\n";
    // THE HTML IS TWO LINES AND A LINK (owner review 2026-12-01: the long list
    // read as a wall of text). The plain-text part keeps every fact.
    $line1 = alt_digest_number($n_hire) . ' of ' . alt_digest_count($all, 'signal') . ' are about hiring'
           . ($split ? ' (' . implode(', ', $split) . ')' : '') . '; the other ' . alt_digest_number($n_other)
           . ' are employer news, not hiring counts.'
           . ($unplaced > 0 && $all > 0 ? ' ' . alt_digest_number($unplaced) . ' carry no country.' : '');
    $line2 = 'Press-report plans are not independently verified, and counts keep growing for a few days after a period ends.';
    $html = '<h3><span aria-hidden="true">&#129518;</span> How we count</h3><ul>';
    foreach (array($line1, $line2) as $fact) $html .= '<li data-alt="note">' . esc_html($fact) . '</li>';
    $html .= '<li data-alt="note"><a href="' . esc_url(home_url('/talent-intelligence-tracker/methodology/')) . '">Read the full methodology &rarr;</a></li></ul>';
    return array($html, $text);
}

/**
 * THE OPEN ROLES SLOT. "Open roles now" is composed per reader (their country
 * and topic) by the sender, so this composer reserves its place right after
 * "At a glance" with a marker the sender fills. A sender that does not fill it
 * (the archive, a layoff-only reader, an older relay) must strip it:
 * alt_talent_slot_strip(). Appending at the end remains the fallback when the
 * section has no slot to fill.
 */
function alt_talent_slot_html() { return '<!--alt:open-roles-slot-->'; }
function alt_talent_slot_text() { return '[[alt:open-roles-slot]]'; }

function alt_talent_slot_strip($s) {
    $s = str_replace(alt_talent_slot_html(), '', (string) $s);
    return str_replace("\n" . alt_talent_slot_text() . "\n", "\n", $s);
}

/**
 * Put one reader's "Open roles now" into the first part that carries the slot.
 * $parts_html and $parts_text are parallel lists. Returns true when filled;
 * every unfilled slot is stripped either way.
 */
function alt_talent_slot_fill(&$parts_html, &$parts_text, $section) {
    $filled = false;
    if (is_array($section) && trim((string) ($section['html'] ?? '')) !== '' && trim((string) ($section['text'] ?? '')) !== '') {
        foreach ($parts_html as $i => $h) {
            if (strpos($h, alt_talent_slot_html()) === false || strpos((string) ($parts_text[$i] ?? ''), alt_talent_slot_text()) === false) continue;
            $parts_html[$i] = str_replace(alt_talent_slot_html(),
                '<!--alt:open-roles-start-->' . trim($section['html']) . '<!--alt:open-roles-end-->', $h);
            $parts_text[$i] = str_replace(alt_talent_slot_text(), trim($section['text']) . "\n", $parts_text[$i]);
            $filled = true;
            break;
        }
    }
    foreach ($parts_html as $i => $h) $parts_html[$i] = alt_talent_slot_strip($h);
    foreach ($parts_text as $i => $t) $parts_text[$i] = alt_talent_slot_strip($t);
    return $filled;
}

/**
 * The at-a-glance box (DK 2026-12-01): every number says what it is, the biggest
 * plan says where, and the open-roles figure is plain wording. A two-column
 * table (bold label, figure) so it scans; the window is stated once, here.
 */
function alt_talent_daily_glance($m, $types, $n_hire, $n_other) {
    // One bold figure per row, like "Open roles now" but green (DK 2026-12-01:
    // the single sentence with commas was hard to read). Counts go in the
    // figure column; the biggest plan is a text row under them.
    $rows = array();
    $rows[] = array('Hiring signals', alt_digest_number($n_hire));
    if (count($types['plan']) > 0) $rows[] = array('Announced hiring plans', alt_digest_number(count($types['plan'])));
    if (count($types['listings']) > 0) $rows[] = array('Job-board changes', alt_digest_number(count($types['listings'])));
    $open = function_exists('tit_open_roles_data') ? tit_open_roles_data($m['now']) : null;
    $count = is_array($open) ? ($open['totals']['roles'] ?? null) : null;
    $emp = is_array($open) ? (int) ($open['totals']['employers'] ?? 0) : 0;
    $rows[] = array('Jobs open on employer career pages',
        (is_numeric($count) && (int) $count >= 0) ? alt_digest_number((int) $count) : 'not available');
    if ($m['kind'] === 'daily' && $m['late']) {
        $rows[] = array('Reported earlier, found since our last edition', alt_digest_number(count($m['late'])));
    }
    $biggest = 'none in this window';
    foreach ($types['plan'] as $r) {
        $hc = alt_talent_headcount($r);
        if ($hc <= 0) continue;
        $where = trim((string) ($r['city'] ?? ''));
        $country = alt_talent_country_name($r['country'] ?? '');
        if ($where !== '' && $country !== '') $where .= ', ' . $country;
        elseif ($where === '') $where = $country;
        $sourced = alt_talent_plan_corroborated($r, $m['rows'])
            ? '' : ' (one report: ' . (trim((string) ($r['source_name'] ?? '')) ?: 'source') . ')';
        $biggest = alt_digest_clean_employer($r['company']) . ', ' . alt_digest_count($hc, 'role')
            . ($where === '' ? ' (location not recorded)' : ' in ' . $where) . $sourced;
        break;
    }
    $title = 'At a glance (' . $m['short'] . ')';
    $html = '<p data-alt="glance-title"><strong>' . esc_html($title) . '</strong></p>'
          . '<table role="presentation" data-alt="glance" width="100%" cellpadding="0" cellspacing="0" border="0">';
    $text = $title . "\n";
    foreach ($rows as $f) {
        $html .= '<tr data-alt="glance-fact"><td data-alt="glance-label">' . esc_html($f[0]) . '</td>'
               . '<td data-alt="glance-figure" align="right" width="34%">' . esc_html($f[1]) . '</td></tr>';
        $text .= '  - ' . $f[0] . ': ' . $f[1] . "\n";
    }
    $html .= '<tr data-alt="glance-fact"><td colspan="2" data-alt="glance-note"><strong>Biggest announced plan:</strong> '
           . esc_html($biggest) . '</td></tr></table>';
    $text .= '  - Biggest announced plan: ' . $biggest . "\n";
    // HIRING BY REGION (owner review 2026-12-01: one global total tells a
    // global reader nothing). Region, its count and its top countries, as the
    // same label and figure rows the other lists use, so it stacks on a phone.
    $hire_rows = array_merge($types['plan'], $types['listings']);
    $regions = array();
    foreach (alt_talent_group_by_geography($hire_rows) as $g) {
        $n = 0; $names = array();
        foreach ($g['countries'] as $c) {
            $n += count($c['rows']);
            if ($c['name'] !== '') $names[] = $c['name'] . ' ' . count($c['rows']);
        }
        $label = $g['region'] === 'Country not recorded' ? 'Location not recorded' : $g['region'];
        if ($names && count($g['countries']) > 1) $label .= ' (' . implode(', ', array_slice($names, 0, 3)) . ')';
        elseif ($names) $label .= ' (' . $g['countries'][0]['name'] . ')';
        $regions[] = array($label, $n);
    }
    usort($regions, function ($a, $c) { return $c[1] - $a[1]; });
    if (count($regions) > 0) {
        $html .= '<h4 data-alt="top-title">Hiring signals by region</h4><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">';
        $text .= "Hiring signals by region\n";
        $last = count($regions) - 1;
        foreach ($regions as $i => $rg) {
            $sfx = $i === $last ? '-last' : '';
            $html .= '<tr><td data-alt="label' . $sfx . '">' . esc_html($rg[0]) . '</td><td data-alt="figure' . $sfx . '" align="right">' . esc_html(alt_digest_number($rg[1])) . '</td></tr>';
            $text .= '  - ' . $rg[0] . ': ' . alt_digest_number($rg[1]) . "\n";
        }
        $html .= '</table>';
    }
    $caveat = 'Reported signals: most are not independently verified.';
    $html .= '<p data-alt="glance-note"><em>' . esc_html($caveat) . '</em></p>';
    return array($html, $text . $caveat . "\n");
}

/** Distinct employers behind the non-hiring signals; the aggregate when rows are absent. */
function alt_talent_other_employers($m) {
    if ($m['rows'] === null) return (int) $m['companies'];
    $seen = array();
    foreach ((array) $m['rows'] as $r) {
        if (($r['signal_direction'] ?? '') === 'hiring') continue;
        $k = alt_talent_employer_key($r);
        if ($k !== '') $seen[$k] = true;
    }
    return count($seen);
}

/**
 * THE DAILY, HUMAN FIRST (owner, 2026-11-03): a scan-in-ten-seconds summary.
 * Hiring signals lead; the all-signal total is one line of context; at most
 * five employers, one line each, announced plans and open listings in their
 * own ranked lists; the regional table is one line and a link, with the
 * detail under "How we count". Every figure stays on the tracker page.
 */
function alt_talent_render_daily($m, $send_id = 0) {
    $from = $m['from']; $to = $m['to'];
    $url = alt_digest_talent_url($from, $to);
    // #tit-active is the tracker's filter strip, so the link lands on the
    // filtered view and not on the page's introduction (owner review 2026-12-01).
    $hire_url = alt_digest_talent_url($from, $to, array('direction' => 'hiring')) . '#tit-active';
    $types = alt_talent_hiring_by_type($m['hire']);
    $boards = alt_talent_job_boards($m['rows']);
    $n_hire = (int) $m['hiring'];
    // The feature bar: small and unstated plans are counted, not featured.
    $all_types = $types;
    $min = alt_talent_min_featured_roles();
    $types['plan'] = array_values(array_filter($types['plan'], function ($r) use ($min) {
        return alt_talent_headcount($r) >= $min;
    }));
    $top = $types['plan'][0] ?? null;
    $lead = $top !== null ? alt_digest_clean_employer($top['company']) . ' leads the announced hiring plans in this update.'
        : 'The latest employer update, with sources you can check.';
    $n_other = max(0, (int) $m['total'] - $n_hire);
    $html = "<h2>Who's hiring</h2>" . '<p data-alt="lead">' . esc_html($lead) . '</p>';
    $text = "Who's hiring\n" . $lead . "\n";
    $cta = 'https://asktherecruiter.com/?utm_source=tit_email&utm_medium=email&utm_campaign=daily_top&utm_content=match_cta#start-intake';
    $label = 'Check your resume against these roles, free';
    $html .= '<p><a data-alt="match-cta" href="' . esc_url(alt_digest_track_link($send_id, $cta)) . '" style="display:inline-block;max-width:100%;box-sizing:border-box;min-height:44px;'
        . 'background:#4F7257;color:#ffffff;font-size:16px;font-weight:700;line-height:1.25;text-decoration:none;padding:12px 22px;border-radius:6px;">'
        . esc_html($label) . '</a></p>';
    $text .= $label . ': ' . $cta . "\n";
    list($gh, $gt) = alt_talent_daily_glance($m, $all_types, $n_hire, $n_other);
    $html .= $gh; $text .= $gt;
    // "Open roles now" goes right after At a glance (todo#3364). It is composed
    // per reader by the sender, which fills this slot; see alt_talent_slot_fill.
    $html .= alt_talent_slot_html();
    $text .= "\n" . alt_talent_slot_text() . "\n";

    // At least five lines per section where the data exists (DK 2026-12-01: a
    // daily email, five to eight each, then "See more"). Plans over the feature
    // bar rank first; smaller plans fill up to five, still in ranked order.
    $min_items = 5; $max_items = 10;
    $plans = $types['plan'];
    if (count($plans) < $min_items) {
        $rest = array_values(array_filter($all_types['plan'], function ($r) use ($min) { return alt_talent_headcount($r) > 0 && alt_talent_headcount($r) < $min; }));
        $plans = array_merge($plans, array_slice($rest, 0, $min_items - count($plans)));
    }
    $np = min($max_items, count($plans));
    $nl = min(8, count($types['listings']));
    $blocks = array(
        array('Announced hiring plans', 'From press reports, ranked by roles the employer said it will add.',
              array_slice($plans, 0, $np), count($all_types['plan']), 'announced plan'),
        array('Job-board changes', "Net new open roles on an employer's own job board since our last scan, with the board's size. Not ranked with press plans.",
              array_slice($types['listings'], 0, $nl), count($all_types['listings']), 'job-board change'),
    );
    $shown = 0;
    foreach ($blocks as $b) {
        if (!$b[2]) continue;
        alt_briefing_section($b[0], '', $html, $text);
        $html .= '<p data-alt="note">' . esc_html($b[1]) . '</p>';
        $text .= $b[1] . "\n";
        // Region, then country with its flag; job boards go on to city.
        list($h, $t) = alt_talent_geo_lines($b[2], $send_id, $boards, array('by_city' => $b[0] === 'Job-board changes'));
        $html .= $h; $text .= $t; $shown += count($b[2]);
        $more = $b[0] === 'Job-board changes'
            ? 'See all ' . alt_digest_count($b[3], 'job-board change')
            : 'See all ' . alt_digest_count($b[3], 'hiring plan');
        $html .= '<p data-alt="more"><a href="' . esc_url(alt_digest_track_link($send_id, $hire_url)) . '" style="font-weight:700;">'
               . esc_html($more) . ' &rarr;</a></p>';
        $text .= '  ' . $more . ': ' . $hire_url . "\n";
    }
    if ($shown > 0) {
        // The page keeps counting after this email is composed, so a later
        // visit can show more signals for the same days (owner review
        // 2026-11-12: "every number must match the linked page").
        $asof = 'Counts as of ' . gmdate('H:i', $m['now']) . ' UTC; the page adds signals that arrive later.';
        $html .= '<p data-alt="note">' . esc_html($asof) . '</p>';
        $text .= '  ' . $asof . "\n";
    }
    // Same window as the hiring list: /talent/v1/aggregate over since..until,
    // inclusive, on COALESCE(published_date, DATE(captured_at)). `companies`
    // is COUNT(DISTINCT company_key), an exact count, so no "about".
    $where = alt_talent_region_lead($m['regions'], (int) $m['unplaced']);
    if ($where !== '') {
        $html .= '<p data-alt="note">' . esc_html($where) . ' <a href="' . esc_url(alt_digest_track_link($send_id, $url))
               . '">See where &rarr;</a></p>';
        $text .= $where . ' See where: ' . $url . "\n";
    }

    // Hiring plans we captured since the last edition, published before this
    // window. Never counted in the totals above (they count by publication date).
    if ($m['late']) {
        $max_late = 15;
        $late_show = array_slice($m['late'], 0, $max_late);
        $late_note = 'Plans published before this window that we found since the last edition. Each is listed once and is not in the counts above.';
        alt_briefing_section('Reported earlier, found since our last edition', '', $html, $text);
        $html .= '<p data-alt="note">' . esc_html($late_note) . '</p>';
        $text .= $late_note . "\n";
        list($h, $t) = alt_talent_geo_lines($late_show, $send_id, $boards, array('published' => true));
        $html .= $h; $text .= $t;
        if (count($m['late']) > $max_late) {
            $more = 'See more: ' . alt_digest_number(count($m['late']) - $max_late) . ' more plans found since our last edition';
            $html .= '<p data-alt="more"><a href="' . esc_url(alt_digest_track_link($send_id, $hire_url)) . '" style="font-weight:700;">' . esc_html($more) . ' &rarr;</a></p>';
            $text .= '  ' . $more . ': ' . $hire_url . "\n";
        }
    }
    // HOW WE COUNT, THEN NOTES: the very bottom, above the footer, as bullets
    // (todo#3364). Nothing after them but the about link.
    list($mh, $mt) = alt_talent_daily_method($m, $all_types, $n_hire, $n_other);
    $text .= $mt;
    $notes = array();
    if ($m['regions']) {
        $parts = array();
        foreach ($m['regions'] as $r) $parts[] = $r['region'] . ' ' . alt_digest_number($r['jobs']);
        $notes[] = 'Signals by region: ' . implode(" \xc2\xb7 ", $parts) . '.';
    }
    if ($m['unplaced'] > 0 && $m['regions']) {
        $notes[] = alt_digest_count($m['unplaced'], 'signal') . ($m['unplaced'] === 1 ? ' carries' : ' carry') . ' no country.';
    }
    if ($m['provisional']) $notes[] = 'Provisional: signals keep arriving for a few days after a period ends.';
    $read = alt_digest_date_range(gmdate('Y-m-d', $m['now']), gmdate('Y-m-d', $m['now'])) . ' at ' . gmdate('H:i', $m['now']) . ' UTC';
    $notes[] = 'Snapshot composed ' . $read . '.';
    // HTML: the region counts as the same label and figure rows as the other
    // lists, and the snapshot line; the plain-text part keeps every note.
    $text .= "\nNotes\n";
    foreach ($notes as $n) $text .= '  - ' . $n . "\n";
    $html .= '<ul><li data-alt="footnote">Snapshot composed ' . esc_html($read) . '.</li>';
    $method = home_url('/talent-intelligence-tracker/');
    $html .= '<li data-alt="footnote"><a href="' . esc_url($method) . '">Explore every signal on the Talent Intelligence Tracker &rarr;</a></li></ul>';
    $text .= '  - Explore every signal on the Talent Intelligence Tracker: ' . $method . "\n";
    // HOW WE COUNT IS THE VERY LAST BLOCK of the HTML (owner review 2026-12-01).
    $html .= $mh;

    $subject = alt_talent_daily_subject($m, $types, count($all_types['plan']) + count($all_types['listings']));
    $preheader = alt_digest_fit_preheader($lead, array());
    return array('html' => $html, 'text' => $text, 'preheader' => $preheader,
                 'metric' => $subject !== '' ? $subject : alt_digest_count($m['total'], $m['noun']));
}

/**
 * THE MONTHLY "WHO'S HIRING" IS A TEASER (owner review 2026-11-13).
 *
 * The full monthly briefing carried ten hiring cards, a region table, an
 * 8-week chart and 21 tracked links: about 35 KB of the 184 KB message Gmail
 * clipped, hiding the footer and the unsubscribe link. The month's hiring
 * picture is on the talent tracker; the email names the five largest stated
 * plans in one plain list and links the rest. No figure here is new: each is
 * a row or a count the full briefing printed.
 */
function alt_talent_render_monthly_teaser($m, $send_id = 0) {
    $from = $m['from']; $to = $m['to'];
    $hire_url = alt_digest_talent_url($from, $to, array('direction' => 'hiring'));
    $opening = alt_talent_opening($m);
    $html = "<h2>Who's hiring</h2><p data-alt=\"dateline\">" . esc_html($m['range'] . " \xc2\xb7 monthly briefing") . '</p>'
          . '<p data-alt="lead">' . esc_html($opening) . '</p>';
    $text = "Who's hiring\n" . $m['range'] . " \xc2\xb7 monthly briefing\n" . $opening . "\n";
    $rows = array_slice($m['hire'], 0, 5);
    if ($rows) {
        alt_briefing_section('Biggest hiring this month (' . $m['short'] . ')',
            'Largest stated headcount first. Signals are published reports, not verified hires.', $html, $text);
        $html .= '<ul>';
        foreach ($rows as $r) {
            $hc = alt_talent_headcount($r);
            $place = implode(', ', array_filter(array((string) ($r['city'] ?? ''), alt_talent_country_name($r['country'] ?? ''))));
            $line = alt_digest_clean_employer((string) $r['company']) . ': '
                  . ($hc > 0 ? alt_digest_number($hc) . ' roles' : 'roles not stated')
                  . ' (' . ($place !== '' ? $place . '; ' : '') . ((string) ($r['source_name'] ?? '') ?: 'report') . ')';
            $html .= '<li>' . esc_html($line) . '</li>';
            $text .= '  - ' . $line . "\n";
        }
        $html .= '</ul>';
    }
    $see = 'See all ' . alt_digest_count(max(count($m['hire']), (int) $m['hiring']), 'hiring signal') . ' for ' . $m['range'];
    $html .= '<p data-alt="more"><a href="' . esc_url(alt_digest_track_link($send_id, $hire_url)) . '">'
           . esc_html($see) . ' &rarr;</a></p>';
    $text .= '  ' . $see . ': ' . $hire_url . "\n";
    $read = alt_digest_date_range(gmdate('Y-m-d', $m['now']), gmdate('Y-m-d', $m['now'])) . ' at ' . gmdate('H:i', $m['now']) . ' UTC';
    $note = 'Snapshot composed ' . $read . '. The tracker keeps counting, so it can show more signals for the same days.';
    $html .= '<p data-alt="footnote">' . esc_html($note) . '</p>';
    $text .= '  ' . $note . "\n";
    $preheader = alt_digest_fit_preheader(alt_digest_count($m['hiring'], 'hiring signal'),
        array('across ' . alt_digest_count($m['companies'], 'employer'), $m['provisional'] ? 'provisional' : ''));
    return array('html' => $html, 'text' => $text, 'preheader' => $preheader,
                 'metric' => alt_digest_count($m['total'], $m['noun']));
}

function alt_talent_render($m, $send_id = 0) {
    if ($m['kind'] === 'daily') return alt_talent_render_daily($m, $send_id);
    if ($m['kind'] === 'monthly') return alt_talent_render_monthly_teaser($m, $send_id);
    $from = $m['from']; $to = $m['to']; $kind = $m['kind'];
    $url = alt_digest_talent_url($from, $to);
    $word = array('daily' => 'today', 'weekly' => 'this week', 'monthly' => 'this month')[$kind] ?? 'this period';
    $tag = $kind . ' briefing';
    $head = ($kind === 'weekly') ? $m['edition'] : $m['range'];
    $opening = alt_talent_opening($m);
    $html = "<h2>Who's hiring</h2><p data-alt=\"dateline\">" . esc_html($head . " \xc2\xb7 " . $tag) . '</p>'
          . '<p data-alt="lead">' . esc_html($opening) . '</p>';
    $text = "Who's hiring\n" . $head . " \xc2\xb7 " . $tag . "\n" . $opening . "\n";

    $glance = 'We recorded ' . alt_digest_count($m['total'], 'signal') . ' about ' . alt_digest_count($m['companies'], 'employer')
            . '; ' . alt_digest_number($m['hiring']) . ' point to roles being added. Signals are published reports, not verified hires.';
    alt_briefing_section(($kind === 'weekly' ? 'This week' : ucfirst($word)) . ' at a glance', $glance, $html, $text);
    list($ph, $pt) = alt_digest_stat_pair(array(
        array('label' => 'Signals', 'figure' => alt_digest_number($m['total']), 'unit' => 'talent and employer-activity signals',
              'url' => alt_digest_track_link($send_id, $url)),
        array('label' => 'Adding roles', 'figure' => alt_digest_number($m['hiring']), 'unit' => 'hiring signals',
              'url' => alt_digest_track_link($send_id, alt_digest_talent_url($from, $to, array('direction' => 'hiring')))),
    ));
    $html .= $ph; $text .= $pt;
    if ($m['regions']) {
        $html .= '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">';
        $text .= "  By region:\n";
        $last = count($m['regions']) - 1;
        foreach ($m['regions'] as $i => $r) {
            $edge = ($i === $last) ? '-last' : '';
            $subs = array();
            foreach ($r['sub'] as $s) $subs[] = $s[0] . ' ' . alt_digest_number($s[1]);
            $label = $r['region'] . ($subs ? ' (' . implode(" \xc2\xb7 ", $subs) . ')' : '');
            $html .= '<tr><td data-alt="label' . $edge . '">' . esc_html($label) . '</td><td data-alt="figure' . $edge
                   . '" align="right" width="30%">' . esc_html(alt_digest_number($r['jobs'])) . '</td></tr>';
            $text .= '    ' . $label . ': ' . alt_digest_number($r['jobs']) . "\n";
        }
        $html .= '</table>';
    }
    if ($m['provisional']) {
        $note = 'Provisional: signals keep arriving for a few days after a period ends.';
        $html .= '<p data-alt="note">' . esc_html($note) . '</p>';
        $text .= '  ' . $note . "\n";
    }

    if ($kind !== 'daily' && $m['findings']) {
        alt_briefing_section('Three things worth knowing', '', $html, $text);
        $html .= '<ul>';
        foreach ($m['findings'] as $f) { $html .= '<li>' . esc_html($f) . '</li>'; $text .= '  - ' . $f . "\n"; }
        $html .= '</ul>';
    }

    // Biggest hiring this period, grouped Around the world.
    $cap = ($kind === 'daily') ? 40 : (($kind === 'monthly') ? 10 : 6);
    $rows = array_slice($m['hire'], 0, $cap);
    if ($rows) {
        alt_briefing_section('Biggest hiring ' . $word . ' (' . $m['short'] . ')',
            'Signals about employers adding roles, largest stated headcount first, each with its source.', $html, $text);
        $items = array();
        foreach ($rows as $r) {
            $country = alt_talent_country_name($r['country'] ?? '');
            $hc = alt_talent_headcount($r);
            $place = implode(', ', array_filter(array((string) ($r['city'] ?? ''), $country)));
            $src = trim((string) ($r['source_url'] ?? ''));
            if ($src !== '' && function_exists('alt_digest_external_link_ok') && !alt_digest_external_link_ok($src)) $src = '';
            $items[] = array(
                'label' => (string) $r['company'], 'figure' => $hc > 0 ? alt_digest_number($hc) . ' roles' : 'roles not stated',
                'suffix' => '(' . ($place !== '' ? $place . '; ' : '') . ($r['source_name'] ?? 'report') . ')',
                'url' => alt_digest_track_link($send_id, alt_digest_talent_url($from, $to, array('company' => $r['company']))),
                'plain_url' => '', 'source_url' => $src,
                'pills' => array(alt_digest_place_pill($place), alt_digest_pill((string) ($r['source_name'] ?? ''), '', true)),
                'geo' => array('country' => $country, 'state' => ($country === 'United States') ? (string) ($r['state'] ?? '') : '',
                               'city' => (string) ($r['city'] ?? '')),
            );
        }
        list($wh, $wt) = function_exists('alt_digest_world_cards')
            ? alt_digest_world_cards($items, 'alt_digest_rank_cards') : alt_digest_rank_cards($items);
        $html .= $wh; $text .= $wt;
        $more = count($m['hire']) - count($rows);
        if ($more > 0) {
            $line = 'See ' . alt_digest_count($more, 'more hiring signal') . ' ' . $word;
            $html .= '<p data-alt="more"><a href="' . esc_url(alt_digest_track_link($send_id, alt_digest_talent_url($from, $to, array('direction' => 'hiring'))))
                   . '">' . esc_html($line) . ' &rarr;</a></p>';
            $text .= '  ' . $line . "\n";
        }
    }
    if ($kind === 'daily' && $m['wtd'] !== null) {
        $w = 'This week so far: ' . alt_digest_count($m['wtd'], 'signal') . '.';
        $html .= '<p>' . esc_html($w) . '</p>'; $text .= "\n" . $w . "\n";
    }

    if ($kind !== 'daily') {
        if (count($m['weeks']) === 8) {
            $cur = $m['weeks'][7];
            $s = ($kind === 'monthly' ? 'The latest week' : 'This week') . ': ' . alt_digest_number($cur['n']);
            if ($m['avg'] !== null) {
                $s .= ', ' . ($cur['n'] < $m['avg'] ? 'below' : 'above') . ' the 8-week average of '
                    . alt_digest_number((int) round($m['avg']));
            }
            $s .= '.';
            foreach ($m['outliers'] as $o) {
                $s .= ' The ' . alt_digest_short_range($o['from'], $o['to']) . ' week was unusually high ('
                    . alt_digest_number($o['n']) . ').';
            }
            $items = array();
            foreach (array_reverse($m['weeks']) as $w) {
                $items[] = alt_digest_short_range($w['from'], $w['to']) . ($w['provisional'] ? ' (still being counted)' : '')
                         . ' ' . alt_digest_number($w['n']);
            }
            $line = implode(" \xc2\xb7 ", $items);
            $foot = 'Signals per week. The average leaves out the current week, which is still being counted; recent weeks are not compared by percentage.';
            alt_briefing_section('Last 8 weeks', $s, $html, $text);
            $html .= '<p data-alt="weeks">' . esc_html($line) . '</p><p data-alt="footnote">' . esc_html($foot) . '</p>';
            $text .= str_replace(" \xc2\xb7 ", "\n", $line) . "\n" . $foot . "\n";
        }
        if ($m['industries'] || $m['countries']) {
            $lead = array();
            if ($m['industries']) $lead[] = array_key_first($m['industries']) . ' led the industries';
            if ($m['countries']) $lead[] = array_key_first($m['countries']) . ' the countries';
            alt_briefing_section('Where and in what', ucfirst(implode(', and ', $lead)) . '.', $html, $text);
            foreach (array('Top industries' => $m['industries'], 'Top countries' => $m['countries']) as $title => $list) {
                if (!$list) continue;
                $its = array();
                foreach (array_slice($list, 0, 3, true) as $k => $v) $its[] = $k . ' ' . alt_digest_number($v);
                $l = $title . ': ' . implode(" \xc2\xb7 ", $its);
                $html .= '<p data-alt="series">' . esc_html($l) . '</p>'; $text .= '  ' . $l . "\n";
            }
            $html .= '<p data-alt="more"><a href="' . esc_url(alt_digest_track_link($send_id, $url)) . '">See the full breakdown &rarr;</a></p>';
            $text .= '  See the full breakdown: ' . $url . "\n";
        }
    }

    $method = home_url('/talent-intelligence-tracker/');
    alt_briefing_section('Explore the data', 'Every link opens on the same dates.', $html, $text);
    foreach (array(array('Open the talent tracker for ' . $m['range'], alt_digest_track_link($send_id, $url), $url),
                   array('Hiring signals only', alt_digest_talent_url($from, $to, array('direction' => 'hiring')),
                         alt_digest_talent_url($from, $to, array('direction' => 'hiring')))) as $l) {
        $html .= '<p><a href="' . esc_url($l[1]) . '">' . esc_html($l[0]) . '</a></p>';
        $text .= '  ' . $l[0] . ': ' . $l[2] . "\n";
    }
    $notes = array();
    if ($m['unplaced'] > 0 && $m['regions']) $notes[] = alt_digest_count($m['unplaced'], 'signal') . ' carry no country.';
    $read = alt_digest_date_range(gmdate('Y-m-d', $m['now']), gmdate('Y-m-d', $m['now'])) . ' at ' . gmdate('H:i', $m['now']) . ' UTC';
    $notes[] = 'Snapshot composed ' . $read . '. A signal is a published report about an employer; most are not independently verified.';
    alt_briefing_section('Notes', '', $html, $text);
    foreach ($notes as $n) { $html .= '<p data-alt="footnote">' . esc_html($n) . '</p>'; $text .= '  ' . $n . "\n"; }
    $html .= '<p data-alt="footnote"><a href="' . esc_url($method) . '">About the talent tracker</a></p>';
    $text .= '  About the talent tracker: ' . $method . "\n";

    $preheader = alt_digest_fit_preheader(alt_digest_count($m['hiring'], 'hiring signal'),
        array('across ' . alt_digest_count($m['companies'], 'employer'), $m['provisional'] ? 'provisional' : ''));
    return array('html' => $html, 'text' => $text, 'preheader' => $preheader,
                 'metric' => alt_digest_count($m['total'], $m['noun']));
}

/** Talent links: well formed, on our host, and on this window. */
function alt_talent_check_links($html, $m) {
    $bad = array();
    preg_match_all('/href="([^"]+)"/', $html, $all);
    foreach (array_unique($all[1]) as $url) {
        $u = html_entity_decode($url, ENT_QUOTES);
        if (strpos($u, home_url('/')) !== 0) continue;
        if (!filter_var($u, FILTER_VALIDATE_URL)) { $bad[] = $u; continue; }
        if (strpos($u, '/talent-intelligence-tracker/?') === false) continue;
        parse_str((string) parse_url($u, PHP_URL_QUERY), $q);
        if (($q['since'] ?? '') !== $m['from'] || ($q['until'] ?? '') !== $m['to']) $bad[] = $u;
    }
    return $bad;
}

function alt_talent_briefing_compose($from, $to, $send_id = 0, $kind = 'weekly', $now = null) {
    if (!function_exists('alt_briefing_get')) return null;
    $m = alt_talent_model(alt_talent_fetch($from, $to, $kind), $now);
    if ($m === null) return null;
    $out = alt_talent_render($m, $send_id);
    // This run's cutoff is committed only when the edition is delivered.
    if ($kind === 'daily' && $m['late_ok']) alt_talent_late_note_pending($send_id, $m['now']);
    foreach (alt_talent_check_links($out['html'], $m) as $u) {
        if (function_exists('error_log')) error_log('[alt-talent-briefing] held link ' . $u);
        $out['html'] = str_replace('href="' . esc_url($u) . '"', '', $out['html']);
        $m['held'][] = array('claim' => 'link', 'why' => $u);
    }
    $out['checks'] = $m['checks'];
    $out['held'] = $m['held'];
    return $out;
}
