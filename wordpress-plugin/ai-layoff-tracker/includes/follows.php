<?php
/**
 * Follow a company or a US state; matching new rows ride in the digest.
 *
 * Owner scope 2026-09-24, item 5. A follow is a row in wp_alt_follows tied to
 * a subscriber id. It reuses the EXISTING consent machinery rather than adding
 * a second one (tests/test_follow_alerts.py):
 *
 *   - The form calls alt_digest_signup(), which sends the digest's own
 *     confirmation email. The follow is stored `pending`.
 *   - alt_digest_confirm() fires `alt_digest_confirmed`; only then does
 *     alt_follows_activate() make that subscriber's pending follows active.
 *   - Only ACTIVE follows of CONFIRMED subscribers are read, so the existing
 *     unsubscribe stops follow mail too. alt_follows_cleanup() deletes follows
 *     whose subscriber is gone or no longer confirmed, daily.
 *
 * The section is composed HERE (figures never come from the relay) and handed
 * per recipient as `follow_section`; both senders append it after the
 * sections the reader consented to, for layoff-list readers only.
 * Runbook: docs/RUNBOOK_GROWTH.md, "Follow alerts".
 */
if (!defined('ABSPATH')) exit;

/**
 * CITY FOLLOWS, BUILT SWITCHED OFF (owner ruling 2026-10-14, #478 roadmap).
 * There is no city column: a city is read back from a WARN notice's excerpt by
 * alt_state_warn_city() (includes/state-warn.php), the same reader the state
 * pages use for their city list, so a follow can only match what that list
 * shows. Value is "ST|City". Off until the option `alt_follow_city` (or the
 * constant ALT_FOLLOW_CITY) is set true: while off the form never renders, the
 * submit handler refuses the kind, and stored city follows match nothing.
 */
function alt_follow_city_enabled() {
    if (defined('ALT_FOLLOW_CITY')) return (bool) ALT_FOLLOW_CITY;
    return (bool) get_option('alt_follow_city', false);
}

/** Split "ST|City" into [ST, City], or null. Pure. */
function alt_follow_city_parse($value) {
    $parts = explode('|', (string) $value, 2);
    if (count($parts) !== 2) return null;
    $st = strtoupper(trim($parts[0]));
    $city = trim(preg_replace('/\s+/u', ' ', $parts[1]));
    if (!preg_match('/^[A-Z]{2}$/', $st) || $city === '' || mb_strlen($city) > 80) return null;
    return array($st, $city);
}

/*
 * TALENT FOLLOWS (owner ruling 2026-10-18, board item "City and company
 * alerts"): this list may hold follows of a city or an employer on the
 * sibling talent tracker; weekly by default, daily optional. Same table, same
 * double opt-in, same stop links, same purge. The talent plugin answers
 * tit_follow_resolve() / tit_follow_rows() in-process (one WordPress install);
 * without it the kinds are refused and stored ones match nothing. Following
 * one opts the reader into the TALENT list, and the rows ride the talent
 * section only. Pinned by railway/tests/test_follow_talent.py.
 */
if (!defined('ALT_FOLLOW_TALENT_MAX')) define('ALT_FOLLOW_TALENT_MAX', 10);

/** Our kind => the talent plugin's kind. */
function alt_follow_talent_kinds() { return array('talent_city' => 'city', 'talent_company' => 'company'); }

function alt_follow_is_talent($kind) { return isset(alt_follow_talent_kinds()[(string) $kind]); }

function alt_follows_table() { global $wpdb; return $wpdb->prefix . 'alt_follows'; }

function alt_follows_install() {
    if (get_option('alt_follows_db_version') === ALT_VERSION) return;
    global $wpdb;
    require_once ABSPATH . 'wp-admin/includes/upgrade.php';
    $t = alt_follows_table();
    $charset = $wpdb->get_charset_collate();
    dbDelta("CREATE TABLE $t (
        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
        subscriber_id BIGINT UNSIGNED NOT NULL,
        kind VARCHAR(16) NOT NULL,
        value VARCHAR(191) NOT NULL,
        label VARCHAR(255) NOT NULL DEFAULT '',
        url VARCHAR(255) NOT NULL DEFAULT '',
        status VARCHAR(16) NOT NULL DEFAULT 'pending',
        src VARCHAR(32) NOT NULL DEFAULT '',
        created_at DATETIME NOT NULL,
        activated_at DATETIME NULL,
        PRIMARY KEY (id), UNIQUE KEY sub_target (subscriber_id, kind, value), KEY status (status)
    ) $charset;");
    update_option('alt_follows_db_version', ALT_VERSION, false);
}
add_action('init', 'alt_follows_install', 5);

/** The small form. $kind 'company' (value = company_key), 'state' (value = 2-letter code) or 'city' (value = "ST|City", only when enabled). */
function alt_follow_form_html($kind, $value, $label, $slot = 'bottom') {
    if ($kind === 'city' && !alt_follow_city_enabled()) return '';
    $slot = $slot === 'top' ? 'top' : 'bottom';
    $sent = isset($_GET['alt_follow']) && $_GET['alt_follow'] === 'sent';
    $hid = $slot === 'top' ? 'alt-follow-h-top' : 'alt-follow-h';
    // The company alert is the same follow (one table, one double opt-in), worded as what the
    // reader gets. Same heading top and bottom so the two placements read as one offer.
    $head = $kind === 'company' ? 'Get alerted when ' . esc_html($label) . ' has new layoffs' : 'Follow ' . esc_html($label);
    $out = '<section class="alt-follow alt-follow-' . $slot . '" aria-labelledby="' . $hid . '"><h2 id="' . $hid . '">' . $head . '</h2>';
    if ($sent) {
        return $out . '<p role="status">Check your inbox. The follow starts when you click the confirmation link.</p></section>';
    }
    $what = alt_follow_is_talent($kind)
        ? 'Get new hiring signals for ' . esc_html($label) . ' in the talent digest, weekly unless you choose daily on your preferences page.'
        : 'Get new entries for ' . esc_html($label) . ' in the weekly digest.';
    // alt_src: "search" when the reader arrived from a search engine, else "direct"; stored with the
    // follow so search sign-ups can be counted. Set by the script below; absent without JS.
    return $out . '<p>' . $what . ' We email you a confirmation link first; unsubscribe any time.</p>'
        . '<form method="post" action="' . esc_url(admin_url('admin-post.php')) . '">'
        . '<input type="hidden" name="action" value="alt_follow">'
        . '<input type="hidden" name="alt_follow_kind" value="' . esc_attr($kind) . '">'
        . '<input type="hidden" name="alt_follow_value" value="' . esc_attr($value) . '">'
        . '<input type="hidden" name="alt_src" value="" data-alt-src="' . $slot . '">'
        . '<input type="text" name="alt_hp" class="alt-hp" tabindex="-1" autocomplete="off" aria-hidden="true">'
        . '<label>Email <input type="email" name="alt_follow_email" required autocomplete="email"></label> '
        . '<button type="submit" class="alt-btn">' . ($kind === 'company' ? 'Alert me' : 'Follow') . '</button></form>'
        . alt_follow_src_script() . '</section>';
}

/** Marks every follow form on the page with how the reader arrived. Printed once per request. */
function alt_follow_src_script() {
    static $done = false;
    if ($done) return '';
    $done = true;
    return '<script>(function(){var r=document.referrer||"",s=/^https?:\/\/([a-z0-9-]+\.)*(google|bing|duckduckgo|yahoo|ecosia|brave|startpage|yandex)\./i.test(r)?"search":"direct";'
        . 'try{var k="alt_src";if(s==="search")sessionStorage.setItem(k,"search");else s=sessionStorage.getItem(k)||"direct";}catch(e){}'
        . 'document.querySelectorAll("input[data-alt-src]").forEach(function(i){i.value=s+":"+i.getAttribute("data-alt-src");});})();</script>';
}

/**
 * "Follow a city" on a US state page: one form, a choice of the cities that
 * page already lists. '' while switched off, so nothing renders. The value is
 * re-validated on submit by alt_follow_resolve(); the choice list is a
 * convenience, not the gate.
 */
function alt_follow_city_form_html($state, array $cities) {
    if (!alt_follow_city_enabled() || !$cities) return '';
    $state = strtoupper((string) $state);
    $sent = isset($_GET['alt_follow']) && $_GET['alt_follow'] === 'sent';
    $out = '<section class="alt-follow" aria-labelledby="alt-follow-city-h"><h2 id="alt-follow-city-h">Follow a city</h2>';
    if ($sent) {
        return $out . '<p role="status">Check your inbox. The follow starts when you click the confirmation link.</p></section>';
    }
    $opts = '';
    foreach ($cities as $c) {
        $name = (string) ($c['city'] ?? '');
        if ($name === '') continue;
        $opts .= '<option value="' . esc_attr($state . '|' . $name) . '">' . esc_html($name) . '</option>';
    }
    if ($opts === '') return '';
    return $out . '<p>Get new WARN notices for one city in the weekly digest. We email you a confirmation link first; unsubscribe any time.</p>'
        . '<form method="post" action="' . esc_url(admin_url('admin-post.php')) . '">'
        . '<input type="hidden" name="action" value="alt_follow">'
        . '<input type="hidden" name="alt_follow_kind" value="city">'
        . '<input type="text" name="alt_hp" class="alt-hp" tabindex="-1" autocomplete="off" aria-hidden="true">'
        . '<label>City <select name="alt_follow_value">' . $opts . '</select></label> '
        . '<label>Email <input type="email" name="alt_follow_email" required autocomplete="email"></label> '
        . '<button type="submit" class="alt-btn">Follow</button></form></section>';
}

/** Resolve a follow target to [label, url] or null. Never trusts the POST label. */
function alt_follow_resolve($kind, $value) {
    global $wpdb;
    if (alt_follow_is_talent($kind)) {
        if (!function_exists('tit_follow_resolve')) return null;
        $r = tit_follow_resolve(alt_follow_talent_kinds()[$kind], $value);
        return (is_array($r) && count($r) === 2) ? array((string) $r[0], (string) $r[1]) : null;
    }
    if ($kind === 'company') {
        if (!function_exists('alt_company_directory_table')) return null;
        $row = $wpdb->get_row($wpdb->prepare(
            'SELECT slug, display_name FROM ' . alt_company_directory_table()
            . " WHERE company_key = %s AND review_status IN ('approved','noindex') LIMIT 1", $value), ARRAY_A);
        return $row ? array($row['display_name'], alt_company_directory_url($row['slug'])) : null;
    }
    if ($kind === 'state' && function_exists('alt_facet_catalogue')) {
        $cat = alt_facet_catalogue();
        $code = strtoupper($value);
        return isset($cat['state'][$code]) ? array((string) $cat['state'][$code], alt_facet_url('state', $cat['state'][$code])) : null;
    }
    if ($kind === 'city' && alt_follow_city_enabled() && function_exists('alt_facet_catalogue')) {
        $pc = alt_follow_city_parse($value);
        $cat = alt_facet_catalogue();
        if (!$pc || !isset($cat['state'][$pc[0]])) return null;
        return array($pc[1] . ', ' . $pc[0], alt_facet_url('state', $cat['state'][$pc[0]]));
    }
    return null;
}

function alt_follow_submit() {
    global $wpdb;
    $back = wp_get_referer() ?: home_url('/ai-layoff-tracker/');
    if (!empty($_POST['alt_hp'])) { wp_safe_redirect($back); exit; }
    $kind = sanitize_key(wp_unslash($_POST['alt_follow_kind'] ?? ''));
    $value = sanitize_text_field(wp_unslash($_POST['alt_follow_value'] ?? ''));
    $src = sanitize_text_field(wp_unslash($_POST['alt_src'] ?? ''));
    $src = preg_match('/^(search|direct):(top|bottom)$/', $src) ? $src : '';
    $email = strtolower(sanitize_email(wp_unslash($_POST['alt_follow_email'] ?? '')));
    $city_ok = ($kind === 'city' && alt_follow_city_enabled());
    $talent_ok = alt_follow_is_talent($kind) && function_exists('tit_follow_resolve');
    if ((!in_array($kind, array('company', 'state'), true) && !$city_ok && !$talent_ok) || !is_email($email)) { wp_safe_redirect($back); exit; }
    $target = alt_follow_resolve($kind, $value);
    if (!$target || !function_exists('alt_digest_signup')) { wp_safe_redirect($back); exit; }
    if ($kind === 'state') $value = strtoupper($value);
    if ($kind === 'city') { $pc = alt_follow_city_parse($value); $value = $pc[0] . '|' . $pc[1]; }

    // Keep every list the reader already has and add the layoff list, so the
    // change the confirmation email itemises is "starting" or "keeping", never
    // a silent loss (alt_digest_change_delta()).
    $row = alt_digest_get_by_email($email);
    $prefs = array();
    foreach (alt_digest_lists() as $cols) {
        $prefs[$cols['consent']] = ($row && $row['status'] === 'confirmed') ? (int) $row[$cols['consent']] : 0;
        $prefs[$cols['freq']] = ($row && $row['status'] === 'confirmed') ? alt_digest_accepted_freq($row[$cols['freq']]) : 'weekly';
    }
    // A talent follow opts into the TALENT list (weekly unless the reader
    // already chose a frequency there); every other follow into the layoff list.
    if (alt_follow_is_talent($kind)) $prefs['consent_talent'] = 1;
    else $prefs['consent_layoff'] = 1;
    alt_digest_signup($email, $prefs);   // the digest's own double opt-in

    $sub = alt_digest_get_by_email($email);
    if ($sub && alt_follow_is_talent($kind)) {
        $held = (int) $wpdb->get_var($wpdb->prepare(
            'SELECT COUNT(*) FROM ' . alt_follows_table() . " WHERE subscriber_id = %d AND kind IN ('talent_city','talent_company')",
            (int) $sub['id']));
        if ($held >= ALT_FOLLOW_TALENT_MAX) $sub = null;   // cap reached: store nothing new
    }
    if ($sub) {
        $wpdb->query($wpdb->prepare(
            'INSERT IGNORE INTO ' . alt_follows_table() . ' (subscriber_id, kind, value, label, url, status, src, created_at)
             VALUES (%d, %s, %s, %s, %s, %s, %s, %s)',
            (int) $sub['id'], $kind, $value, $target[0], $target[1], 'pending', $src, gmdate('Y-m-d H:i:s')));
        // INSERT IGNORE: a follow already stored (pending or active) is left
        // exactly as it is, so a stranger re-submitting cannot reset it.
    }
    wp_safe_redirect(add_query_arg('alt_follow', 'sent', $back) . '#alt-follow-h');
    exit;
}
add_action('admin_post_alt_follow', 'alt_follow_submit');
add_action('admin_post_nopriv_alt_follow', 'alt_follow_submit');

/** Fired by alt_digest_confirm(): the reader clicked the link in their own inbox. */
function alt_follows_activate($subscriber_id) {
    global $wpdb;
    $wpdb->update(alt_follows_table(),
        array('status' => 'active', 'activated_at' => gmdate('Y-m-d H:i:s')),
        array('subscriber_id' => (int) $subscriber_id, 'status' => 'pending'));
}
add_action('alt_digest_confirmed', 'alt_follows_activate');

/**
 * Rows for one subscriber's active follows in the digest window. "New" means
 * written in the window (updated_at) or announced/effective in it, because a
 * WARN notice is usually filed for a date weeks ahead. Ten per send, biggest
 * first, superset members excluded like every other count.
 */
function alt_follows_matches($subscriber_id, $from, $to, $family = 'layoff') {
    global $wpdb;
    $f = alt_follows_table(); $s = alt_subscribers_table(); $t = alt_db_table();
    $follows = $wpdb->get_results($wpdb->prepare(
        "SELECT f.kind, f.value, f.label, f.url FROM $f f INNER JOIN $s s ON s.id = f.subscriber_id
          WHERE f.subscriber_id = %d AND f.status = 'active' AND s.status = 'confirmed'", (int) $subscriber_id), ARRAY_A) ?: array();
    $out = array(); $seen = array();
    foreach ($follows as $fw) {
        // Each family rides its own list's section: talent kinds never reach
        // the layoff section, layoff kinds never the talent one.
        if (alt_follow_is_talent($fw['kind']) !== ($family === 'talent')) continue;
        if (alt_follow_is_talent($fw['kind'])) {
            if (!function_exists('tit_follow_rows')) continue;
            foreach ((array) tit_follow_rows(alt_follow_talent_kinds()[$fw['kind']], $fw['value'], $from, $to) as $r) {
                $k = 't:' . ($r['source_url'] ?? '');
                if (isset($seen[$k]) || empty($r['source_url'])) continue;
                $seen[$k] = true;
                $out[] = array('follow' => $fw['label'], 'follow_url' => $fw['url'], 'company' => (string) ($r['company'] ?? ''),
                               'headline' => (string) ($r['headline'] ?? ''), 'source_url' => (string) $r['source_url'],
                               'date' => (string) ($r['date'] ?? ''));
                if (count($out) >= 10) break 2;
            }
            continue;
        }
        if ($fw['kind'] === 'city') {
            foreach (alt_follows_city_rows($fw['value'], $from, $to) as $r) {
                if (isset($seen[$r['id']])) continue;
                $seen[$r['id']] = true;
                $out[] = array('follow' => $fw['label'], 'company' => $r['company'], 'jobs' => (int) $r['job_count'],
                               'date' => (string) $r['d'], 'place' => $r['state'] ?: $r['country'], 'url' => $fw['url']);
                if (count($out) >= 10) break 2;
            }
            continue;
        }
        $col = $fw['kind'] === 'company' ? 'company_key' : 'state';
        $rows = $wpdb->get_results($wpdb->prepare(
            "SELECT id, company, job_count, COALESCE(announcement_date, layoff_date) d, state, country FROM $t
              WHERE superset_of = 0 AND $col = %s
                AND (updated_at BETWEEN %s AND %s OR COALESCE(announcement_date, layoff_date) BETWEEN %s AND %s)
              ORDER BY job_count DESC, id DESC LIMIT 10",
            $fw['value'], $from . ' 00:00:00', $to . ' 23:59:59', $from, $to), ARRAY_A) ?: array();
        foreach ($rows as $r) {
            if (isset($seen[$r['id']])) continue;
            $seen[$r['id']] = true;
            $out[] = array('follow' => $fw['label'], 'company' => $r['company'], 'jobs' => (int) $r['job_count'],
                           'date' => (string) $r['d'], 'place' => $r['state'] ?: $r['country'], 'url' => $fw['url']);
            if (count($out) >= 10) break 2;
        }
    }
    return $out;
}

/**
 * Rows in a followed city: same window and population as the other kinds,
 * narrowed by state in SQL and confirmed by alt_state_warn_city() in PHP, so
 * "Springfield" in an employer name never matches. Empty while switched off.
 */
function alt_follows_city_rows($value, $from, $to) {
    global $wpdb;
    $pc = alt_follow_city_parse($value);
    if (!$pc || !alt_follow_city_enabled() || !function_exists('alt_state_warn_city')) return array();
    $t = alt_db_table();
    $rows = $wpdb->get_results($wpdb->prepare(
        "SELECT id, company, job_count, COALESCE(announcement_date, layoff_date) d, state, country, excerpt FROM $t
          WHERE superset_of = 0 AND state = %s AND excerpt LIKE %s
            AND (updated_at BETWEEN %s AND %s OR COALESCE(announcement_date, layoff_date) BETWEEN %s AND %s)
          ORDER BY job_count DESC, id DESC LIMIT 50",
        $pc[0], '%' . $wpdb->esc_like(' in ' . $pc[1] . '.') . '%',
        $from . ' 00:00:00', $to . ' 23:59:59', $from, $to), ARRAY_A) ?: array();
    $out = array();
    foreach ($rows as $r) {
        if (strcasecmp(alt_state_warn_city($r['excerpt']), $pc[1]) !== 0) continue;
        $out[] = $r;
        if (count($out) >= 10) break;
    }
    return $out;
}

/** Compose the per-recipient section. Pure. Null when there is nothing to say. */
function alt_follow_section(array $rows, array $stops = array()) {
    if (!$rows) return null;
    $html = '<h2>What you follow</h2><ul>';
    $text = "What you follow\n";
    foreach ($rows as $r) {
        $bits = array((string) $r['company']);
        if ((int) ($r['jobs'] ?? 0) > 0) $bits[] = number_format((int) $r['jobs']) . ' jobs';
        // "9 Aug 2026", the date style every other digest section prints
        // (email audit 2026-09-27: this was the only raw ISO date in the mail).
        if (!empty($r['date'])) {
            $ts = strtotime((string) $r['date'] . ' 00:00:00 UTC');
            $bits[] = $ts ? gmdate('j M Y', $ts) : (string) $r['date'];
        }
        if (!empty($r['place'])) $bits[] = (string) $r['place'];
        $line = implode(', ', $bits);
        $html .= '<li>' . esc_html($line) . ' (<a href="' . esc_url($r['url']) . '">' . esc_html($r['follow']) . '</a>)</li>';
        $text .= '- ' . $line . ' (' . $r['follow'] . '): ' . $r['url'] . "\n";
    }
    $html .= '</ul>';
    // A STOP LINK PER FOLLOW (owner decision 2026-09-27). Each goes to a page
    // that asks; only its button (a POST) stops, so a link scanner cannot.
    // The token is signed for this subscriber and this follow alone
    // (includes/subscriber-prefs.php).
    if ($stops) {
        $links = array();
        foreach ($stops as $st) {
            $links[] = '<a href="' . esc_url($st[1]) . '">Stop following ' . esc_html($st[0]) . '</a>';
            $text .= 'Stop following ' . $st[0] . ': ' . $st[1] . "\n";
        }
        $html .= '<p style="font-size:13px;">' . implode(' &middot; ', $links) . '</p>';
    }
    return array('html' => $html, 'text' => rtrim($text));
}

/**
 * Talent follows section. Pure. Each line is the publisher's own headline,
 * linked to the document; no figure of ours is composed, so no headcount can be
 * phrased as something count_meaning does not say it is.
 */
function alt_follow_talent_section(array $rows, array $stops = array()) {
    if (!$rows) return null;
    $html = '<h2>Hiring signals you follow</h2><ul>';
    $text = "Hiring signals you follow\n";
    foreach ($rows as $r) {
        $ts = !empty($r['date']) ? strtotime((string) $r['date'] . ' 00:00:00 UTC') : false;
        $when = $ts ? gmdate('j M Y', $ts) : (string) ($r['date'] ?? '');
        $lead = trim((string) $r['company']) !== '' ? $r['company'] . ': ' : '';
        $html .= '<li>' . esc_html($lead) . '<a href="' . esc_url($r['source_url']) . '">' . esc_html($r['headline']) . '</a>'
               . ($when !== '' ? ', ' . esc_html($when) : '')
               . ' (<a href="' . esc_url($r['follow_url']) . '">' . esc_html($r['follow']) . '</a>)</li>';
        $text .= '- ' . $lead . $r['headline'] . ($when !== '' ? ', ' . $when : '') . ' (' . $r['follow'] . '): ' . $r['source_url'] . "\n";
    }
    $html .= '</ul>';
    if ($stops) {
        $links = array();
        foreach ($stops as $st) {
            $links[] = '<a href="' . esc_url($st[1]) . '">Stop following ' . esc_html($st[0]) . '</a>';
            $text .= 'Stop following ' . $st[0] . ': ' . $st[1] . "\n";
        }
        $html .= '<p style="font-size:13px;">' . implode(' &middot; ', $links) . '</p>';
    }
    return array('html' => $html, 'text' => rtrim($text));
}

/** What the senders call. Guarded so a missing table is "no section", never a fatal. $family 'layoff' | 'talent'. */
function alt_follows_section_for($subscriber_id, $from, $to, $family = 'layoff') {
    if (get_option('alt_follows_db_version') === false) return null;
    $stops = function_exists('alt_follow_stop_links') ? alt_follow_stop_links($subscriber_id, $family) : array();
    $rows = alt_follows_matches($subscriber_id, $from, $to, $family);
    return $family === 'talent' ? alt_follow_talent_section($rows, $stops) : alt_follow_section($rows, $stops);
}

/**
 * Daily: drop follows whose subscriber is gone, or unsubscribed (an ACTIVE
 * follow of a non-confirmed row can only mean they left). A PENDING follow of
 * a pending subscriber waits 30 days for its confirmation click, the same
 * window as the subscriber retention purge.
 */
function alt_follows_cleanup() {
    global $wpdb;
    $f = alt_follows_table(); $s = alt_subscribers_table();
    $wpdb->query("DELETE f FROM $f f LEFT JOIN $s s ON s.id = f.subscriber_id
                   WHERE s.id IS NULL
                      OR (s.status <> 'confirmed' AND (f.status = 'active'
                          OR f.created_at < DATE_SUB(UTC_TIMESTAMP(), INTERVAL 30 DAY)))");
}
add_action('alt_follows_cleanup', 'alt_follows_cleanup');
add_action('init', function () {
    if (!wp_next_scheduled('alt_follows_cleanup')) {
        wp_schedule_event(time() + HOUR_IN_SECONDS, 'daily', 'alt_follows_cleanup');
    }
}, 30);
