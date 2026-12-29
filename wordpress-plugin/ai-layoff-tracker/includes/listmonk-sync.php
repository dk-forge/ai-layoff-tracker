<?php
/**
 * LISTMONK CONTACT MIRROR for the digest subscriber list (owner decision
 * 2026-12-03, replaces the Brevo mirror once proven).
 *
 * wp_alt_subscribers stays the SOURCE OF TRUTH: it decides who is sent a
 * digest and runs its own double opt-in. Listmonk (email.dakotta.com, sent via
 * SES) gets a COPY of each CONFIRMED subscriber on the list matching what they
 * took. Modelled 1:1 on includes/brevo-sync.php; same rules:
 *
 *   - A PENDING row is NEVER sent. It has consented to nothing. Only
 *     status=confirmed creates a contact, and it is created ALREADY CONFIRMED
 *     (preconfirm_subscriptions) so nobody gets a second confirmation email.
 *   - Any other status (unsubscribed, bounced) UNSUBSCRIBES the three lists and
 *     never creates a contact that was not there.
 *   - Daily frequency and partner-offers are TAGS on the subscriber, not lists
 *     (NAMING.md): `daily-preference`, `partner-offers`.
 *   - Existing contacts keep their unrelated attributes. Signup preferences
 *     update only the tracker_signup attribute for confirmed readers.
 *   - A failure NEVER breaks subscribe/confirm/unsubscribe: every call is
 *     wrapped with a short timeout, and the outcome is recorded as COUNTS and
 *     an HTTP code only, never an address.
 *   - Not configured (no constants) is a silent no-op with a marker.
 *
 * Credentials: wp-config constants ALT_LISTMONK_URL, ALT_LISTMONK_API_USER,
 * ALT_LISTMONK_API_TOKEN win; else the keyed listmonk-config route stores them
 * in an option (workflow listmonk-config.yml, from repo secrets).
 * The API user holds only subscribers:manage on the three lists below.
 *
 * Lists are addressed by ID: the API user cannot read the lists endpoint.
 * Override with the ALT_LISTMONK_LIST_<KEY> constants or the
 * `alt_listmonk_list_ids` option; 0 means skip that list.
 *
 * GUARDED INCLUDE: callers use function_exists(), so a deploy that lands the
 * callers before this file is a no-op, not a fatal.
 */

if (!defined('ABSPATH')) exit;

function alt_listmonk_list_ids() {
    $ids = array(
        'layoff'   => 9,    // Layoff Tracker · Weekly
        'talent'   => 16,   // Talent Tracker · Weekly
        'articles' => 4,    // ATR · Blog
    );
    $opt = get_option('alt_listmonk_list_ids', array());
    foreach ($ids as $k => $v) {
        $const = 'ALT_LISTMONK_LIST_' . strtoupper($k);
        if (defined($const)) {
            $ids[$k] = (int) constant($const);
        } elseif (is_array($opt) && isset($opt[$k])) {
            $ids[$k] = (int) $opt[$k];
        }
    }
    return $ids;
}

/**
 * Credentials. wp-config constants WIN; otherwise the `alt_listmonk_credentials`
 * option (autoload off), written only through the keyed REST route below.
 * Returns array(url,user,token) or null.
 */
function alt_listmonk_config() {
    $url = $user = $token = '';
    if (defined('ALT_LISTMONK_URL') && defined('ALT_LISTMONK_API_USER') && defined('ALT_LISTMONK_API_TOKEN')) {
        $url = (string) ALT_LISTMONK_URL; $user = (string) ALT_LISTMONK_API_USER; $token = (string) ALT_LISTMONK_API_TOKEN;
    } else {
        $o = get_option('alt_listmonk_credentials', array());
        if (is_array($o)) {
            $url = (string) ($o['url'] ?? ''); $user = (string) ($o['user'] ?? ''); $token = (string) ($o['token'] ?? '');
        }
    }
    $url = rtrim(trim($url), '/'); $user = trim($user); $token = trim($token);
    if ($url === '' || $user === '' || $token === '') return null;
    if (strpos($url, 'https://') !== 0) return null;   // the token never travels in clear
    return array('url' => $url, 'user' => $user, 'token' => $token);
}

/**
 * REST: POST /layoffs/v1/listmonk-config {url,user,token}, API-key gated.
 * Stores the credentials in the option. NEVER returns them: the answer is a
 * configured flag only. GET answers the same flag, no values.
 */
function alt_api_listmonk_config($request) {
    if ($request->get_method() === 'POST') {
        $b = json_decode((string) $request->get_body(), true);
        $b = is_array($b) ? $b : array();
        $url = rtrim(trim((string) ($b['url'] ?? '')), '/');
        $user = trim((string) ($b['user'] ?? ''));
        $token = trim((string) ($b['token'] ?? ''));
        if (strpos($url, 'https://') !== 0 || $user === '' || $token === '') {
            return new WP_REST_Response(array('ok' => false, 'reason' => 'url (https), user and token required'), 400);
        }
        update_option('alt_listmonk_credentials', array('url' => $url, 'user' => $user, 'token' => $token), false);
    }
    $who = null;
    if ($request->get_method() === 'GET' && $request->get_param('whoami') && ($cfg = alt_listmonk_config()) !== null) {
        // Which Listmonk user the token belongs to and what its role allows.
        // Names and permission strings only, never the token.
        list($pc, $pd) = alt_listmonk_call('GET', '/api/profile', null, $cfg);
        $u = is_array($pd['data'] ?? null) ? $pd['data'] : array();
        $who = array('code' => $pc, 'username' => (string) ($u['username'] ?? ''),
            'user_role' => (string) ($u['user_role']['name'] ?? ''),
            'permissions' => array_values((array) ($u['user_role']['permissions'] ?? array())),
            'list_role' => (string) ($u['list_role']['name'] ?? ''));
    }
    return new WP_REST_Response(array('ok' => true, 'configured' => alt_listmonk_config() !== null, 'whoami' => $who,
        'source' => defined('ALT_LISTMONK_API_TOKEN') ? 'constant' : 'option',
        // Counts and the last HTTP status code only: no address, no token.
        'sync' => array_intersect_key(alt_listmonk_sync_status(),
            array_flip(array('last_result', 'last_code', 'last_detail', 'last_at', 'last_failure_at', 'counts')))), 200);
}

/**
 * PURE: which lists a subscriber row belongs on, which it must leave, and the
 * tags. 'create' is true only for a confirmed row.
 */
function alt_listmonk_plan($row) {
    $ids = alt_listmonk_list_ids();
    $all = array_values(array_unique(array_filter(array_map('intval', $ids))));
    $join = array();
    $tags = array();
    $brand = '';
    $confirmed = is_array($row) && ($row['status'] ?? '') === 'confirmed';
    if ($confirmed) {
        foreach (array('layoff' => 'layoff-tracker', 'talent' => 'talent-tracker') as $t => $b) {
            if (empty($row['consent_' . $t])) continue;
            if (!empty($ids[$t])) $join[] = (int) $ids[$t];
            if ($brand === '') $brand = $b;
            if (($row['freq_' . $t] ?? 'weekly') === 'daily') $tags['daily-preference'] = true;
        }
        if (!empty($row['consent_articles']) && !empty($ids['articles'])) {
            $join[] = (int) $ids['articles'];
            if ($brand === '') $brand = 'atr';
        }
        if (!empty($row['consent_partners'])) $tags['partner-offers'] = true;
    }
    $join = array_values(array_unique($join));
    return array(
        'create' => $confirmed,
        'join'   => $join,
        'leave'  => array_values(array_diff($all, $join)),
        'tags'   => array_keys($tags),
        'brand'  => $brand,
    );
}

/** Mirror confirmed, allowlisted segments. Free text stays in WordPress. */
function alt_listmonk_signup_attribs($row) {
    $choices = json_decode((string) ($row['signup_places'] ?? ''), true);
    if (!is_array($choices) || !function_exists('alt_signup_taxonomy')) return array();
    $taxonomy = alt_signup_taxonomy();
    $place = function_exists('alt_locations_resolve') ? alt_locations_resolve($choices['place']['value'] ?? '') : null;
    $others = array();
    foreach ($choices['other'] ?? array() as $item) {
        $resolved = function_exists('alt_locations_resolve') ? alt_locations_resolve($item['value'] ?? '') : null;
        if ($resolved) $others[] = $resolved['place'];
    }
    $segments = array('place' => $place['place'] ?? '', 'city' => $place['city'] ?? '', 'metro' => $place['metro'] ?? '',
        'state' => $place['state'] ?? '', 'country' => $place['country'] ?? '', 'region' => $place['region'] ?? '',
        'other_places' => array_values(array_unique($others)));
    foreach (array('industry', 'role') as $field) {
        $value = $choices[$field]['value'] ?? '';
        $value = $taxonomy['aliases'][$field][$value] ?? $value;
        $segments[$field] = isset($taxonomy[$field][$value]) ? $value : '';
    }
    return array('tracker_signup' => $segments);
}

/** Attributes for a NEW contact, per NAMING-attributes-section.md. */
function alt_listmonk_new_attribs($row, array $plan) {
    $confirmed_at = (string) ($row['confirmed_at'] ?? '');
    $date = $confirmed_at !== '' ? substr($confirmed_at, 0, 10) : gmdate('Y-m-d');
    $tags = array_merge(array('tracker-form'), $plan['tags']);
    return array(
        'brand'          => $plan['brand'],
        'source'         => 'tracker-form',
        'signup_date'    => $date,
        'first_name'     => '',
        'last_name'      => '',
        'company'        => '',
        'role'           => '',
        'country'        => (string) ($row['country'] ?? ''),
        'location'       => '',
        'plan'           => 'subscriber',
        'tags'           => $tags,
        'consent_basis'  => 'tracker-wp-double-opt-in',
        'consent_date'   => $date,
        'consent_source' => 'wp-digest-form',
        'last_engaged'   => '',
    ) + alt_listmonk_signup_attribs($row);
}

function alt_listmonk_record($result, $code = 0) {
    $s = get_option('alt_listmonk_sync_status', array());
    if (!is_array($s)) $s = array();
    $s['last_result'] = $result;
    $s['last_code'] = (int) $code;
    $s['last_at'] = gmdate('c');
    $s['counts'] = isset($s['counts']) && is_array($s['counts']) ? $s['counts'] : array();
    $s['counts'][$result] = (int) ($s['counts'][$result] ?? 0) + 1;
    if ($result === 'failed') {
        $s['last_failure_at'] = $s['last_at'];
        $s['last_detail'] = alt_listmonk_last_detail();
    }
    update_option('alt_listmonk_sync_status', $s, false);
}

/**
 * Short, address-free excerpt of the last non-2xx response body, so a 403 can
 * be told apart (Listmonk "permission denied" JSON vs a Cloudflare HTML block).
 * Tags stripped, anything shaped like an email address removed, 160 chars.
 */
function alt_listmonk_last_detail() {
    $raw = isset($GLOBALS['alt_listmonk_last_body']) ? (string) $GLOBALS['alt_listmonk_last_body'] : '';
    $d = json_decode($raw, true);
    if (is_array($d) && isset($d['message']) && is_string($d['message'])) $raw = $d['message'];
    $raw = preg_replace('/<(script|style)\b.*?<\/\1>/is', ' ', $raw);
    $raw = trim(preg_replace('/\s+/', ' ', strip_tags($raw)));
    $raw = preg_replace('/[^\s@]+@[^\s@]+/', '[address]', $raw);
    return substr($raw, 0, 160);
}

function alt_listmonk_sync_status() {
    $s = get_option('alt_listmonk_sync_status', array());
    if (!is_array($s)) $s = array();
    $s['configured'] = alt_listmonk_config() !== null;
    return $s;
}

/**
 * One HTTP call. Returns array(code, data). code 0 = transport failure.
 * Browser-like User-Agent: Cloudflare in front of Listmonk blocks defaults.
 */
function alt_listmonk_call($method, $path, $body, array $cfg) {
    $args = array(
        'method'  => $method,
        'timeout' => 5,
        'headers' => array(
            'Authorization' => 'token ' . $cfg['user'] . ':' . $cfg['token'],
            'Accept'        => 'application/json',
            'Content-Type'  => 'application/json',
            'User-Agent'    => 'Mozilla/5.0 (compatible; ATR-Digest-Sync/1.0; +https://asktherecruiter.com)',
        ),
    );
    if ($body !== null) $args['body'] = wp_json_encode($body);
    $resp = wp_remote_request($cfg['url'] . $path, $args);
    if (is_wp_error($resp)) return array(0, null);
    $code = (int) wp_remote_retrieve_response_code($resp);
    $raw = function_exists('wp_remote_retrieve_body') ? wp_remote_retrieve_body($resp) : '';
    $data = is_string($raw) && $raw !== '' ? json_decode($raw, true) : null;
    $GLOBALS['alt_listmonk_last_body'] = alt_listmonk_ok($code) ? '' : (string) $raw;
    return array($code, $data);
}

function alt_listmonk_ok($code) {
    return $code >= 200 && $code < 300;
}

/**
 * Listmonk subscriber id for an address, or 0 when there is none.
 * Uses the "search" parameter: a non-empty "query" needs the extra
 * subscribers:sql_query permission and answers 403 without it. Search also
 * matches parts of names and addresses, so only an exact (case-insensitive)
 * email match counts.
 */
function alt_listmonk_find_id($email, array $cfg, &$code = 0) {
    $want = strtolower(trim((string) $email));
    // Listmonk matches search as a case-insensitive pattern, so escape it.
    $pattern = rawurlencode(preg_quote($want, '/'));
    $perPage = 50;
    for ($page = 1; $page <= 40; $page++) {
        list($code, $data) = alt_listmonk_call('GET', '/api/subscribers?per_page=' . $perPage . '&page=' . $page . '&search=' . $pattern, null, $cfg);
        if (!alt_listmonk_ok($code)) return 0;
        $results = $data['data']['results'] ?? array();
        if (!is_array($results) || !$results) return 0;
        foreach ($results as $r) {
            if (is_array($r) && strtolower(trim((string) ($r['email'] ?? ''))) === $want) return (int) ($r['id'] ?? 0);
        }
        $total = (int) ($data['data']['total'] ?? 0);
        if ($page * $perPage >= $total) return 0;
    }
    return 0;
}

/**
 * Mirror one subscriber row. Returns 'synced', 'unlinked', 'skipped',
 * 'unconfigured' or 'failed'. Never throws.
 */
function alt_listmonk_sync_row($row) {
    try {
        if (!is_array($row) || empty($row['email'])) return 'skipped';
        $cfg = alt_listmonk_config();
        if ($cfg === null) { alt_listmonk_record('unconfigured'); return 'unconfigured'; }
        $email = strtolower(trim((string) $row['email']));
        $plan = alt_listmonk_plan($row);

        if (!$plan['create']) {
            if (($row['status'] ?? '') === 'pending') return 'skipped';   // consented to nothing yet
            if (!$plan['leave']) return 'skipped';
            $id = alt_listmonk_find_id($email, $cfg, $code);
            if ($id === 0) {
                // No contact (a 200 with no result) is the outcome asked for.
                if (alt_listmonk_ok($code)) { alt_listmonk_record('unlinked', $code); alt_listmonk_unlink_pending($row, false); return 'unlinked'; }
                alt_listmonk_record('failed', $code);
                alt_listmonk_unlink_pending($row, true);
                return 'failed';
            }
            list($code) = alt_listmonk_call('PUT', '/api/subscribers/lists', array(
                'ids' => array($id), 'action' => 'unsubscribe', 'target_list_ids' => $plan['leave'],
            ), $cfg);
            if (!alt_listmonk_ok($code)) {
                alt_listmonk_record('failed', $code);
                alt_listmonk_unlink_pending($row, true);
                return 'failed';
            }
            alt_listmonk_record('unlinked', $code);
            alt_listmonk_unlink_pending($row, false);
            return 'unlinked';
        }

        if (!$plan['join']) {
            // Confirmed but ticked none of the mirrored lists: just leave them all.
            $row['status'] = 'unsubscribed';
            return alt_listmonk_sync_row($row);
        }

        $id = alt_listmonk_find_id($email, $cfg, $code);
        if (!alt_listmonk_ok($code)) { alt_listmonk_record('failed', $code); return 'failed'; }
        if ($id === 0) {
            list($code) = alt_listmonk_call('POST', '/api/subscribers', array(
                'email'                    => $email,
                'name'                     => (string) strtok($email, '@'),
                'status'                   => 'enabled',
                'lists'                    => $plan['join'],
                'preconfirm_subscriptions' => true,
                'attribs'                  => alt_listmonk_new_attribs($row, $plan),
            ), $cfg);
            if (!alt_listmonk_ok($code)) { alt_listmonk_record('failed', $code); return 'failed'; }
        } else {
            // Update just the tracker-owned segments on existing contacts.
            list($code) = alt_listmonk_call('PUT', '/api/subscribers/lists', array(
                'ids' => array($id), 'action' => 'add', 'target_list_ids' => $plan['join'], 'status' => 'confirmed',
            ), $cfg);
            if (!alt_listmonk_ok($code)) { alt_listmonk_record('failed', $code); return 'failed'; }
            if ($plan['leave']) {
                list($code) = alt_listmonk_call('PUT', '/api/subscribers/lists', array(
                    'ids' => array($id), 'action' => 'unsubscribe', 'target_list_ids' => $plan['leave'],
                ), $cfg);
                if (!alt_listmonk_ok($code)) { alt_listmonk_record('failed', $code); return 'failed'; }
            }
            $attributes = alt_listmonk_signup_attribs($row);
            if ($attributes) {
                list($code) = alt_listmonk_call('PATCH', '/api/subscribers/' . $id, array('attribs' => $attributes), $cfg);
                if (!alt_listmonk_ok($code)) { alt_listmonk_record('failed', $code); return 'failed'; }
            }
        }
        alt_listmonk_record('synced', $code);
        return 'synced';
    } catch (Throwable $e) {
        // No message: an exception string could carry the address.
        if (function_exists('alt_listmonk_record')) alt_listmonk_record('failed', 0);
        return 'failed';
    }
}

/**
 * An opt-out must reach the mirror even when Listmonk answers 5xx once.
 * Rows whose unlink failed are remembered BY ROW ID (never by address) and
 * retried every 15 minutes until the mirror confirms, for at most 96 tries.
 */
define('ALT_LISTMONK_UNLINK_MAX_TRIES', 96);

/**
 * The queue is one option, so every read-modify-write runs under a short
 * add_option() lock (an INSERT against a UNIQUE column: of two concurrent
 * callers exactly one wins). A lock older than 30 seconds is a crashed
 * request and is cleared. If the lock cannot be had in about a second the
 * change goes ahead unlocked: a possible lost update is better than
 * dropping an opt-out on the floor.
 */
function alt_listmonk_queue_edit(callable $edit) {
    $lock = 'alt_listmonk_unlink_lock';
    $held = false;
    for ($i = 0; $i < 20 && !$held; $i++) {
        $held = (bool) add_option($lock, (string) time(), '', 'no');
        if ($held) break;
        $since = (int) get_option($lock, 0);
        if ($since && (time() - $since) > 30) delete_option($lock);
        usleep(50000);
    }
    try {
        $queue = get_option('alt_listmonk_unlink_retry', array());
        if (!is_array($queue)) $queue = array();
        $queue = $edit($queue);
        update_option('alt_listmonk_unlink_retry', $queue, false);
        return $queue;
    } finally {
        if ($held) delete_option($lock);
    }
}

function alt_listmonk_unlink_pending($row, $failed) {
    $id = (int) ($row['id'] ?? 0);
    if ($id <= 0) return;
    alt_listmonk_queue_edit(function ($queue) use ($id, $failed) {
        if ($failed) {
            $queue[$id] = (int) ($queue[$id] ?? 0);
        } else {
            unset($queue[$id]);
        }
        return $queue;
    });
}

/** One pass over the remembered rows. Returns array(retried, cleared, gave_up). */
function alt_listmonk_retry_unlinks() {
    global $wpdb;
    $out = array('retried' => 0, 'cleared' => 0, 'gave_up' => 0);
    $queue = get_option('alt_listmonk_unlink_retry', array());
    if (!is_array($queue) || !$queue || !function_exists('alt_subscribers_table')) return $out;
    foreach (array_keys($queue) as $id) {
        $row = $wpdb->get_row($wpdb->prepare(
            'SELECT * FROM ' . alt_subscribers_table() . ' WHERE id = %d', (int) $id), ARRAY_A);
        $done = false;
        if (!$row) {
            $done = true;
        } else {
            $out['retried']++;
            // A re-signup turns the row 'pending'; the opt-out still has to
            // reach the mirror, and the new confirmation re-adds the lists.
            if (($row['status'] ?? '') === 'pending') $row['status'] = 'unsubscribed';
            $done = alt_listmonk_sync_row($row) !== 'failed';
        }
        $gave_up = false;
        alt_listmonk_queue_edit(function ($q) use ($id, $done, &$gave_up) {
            $tries = (int) ($q[$id] ?? 0);
            if ($done) { unset($q[$id]); }
            elseif ($tries + 1 >= ALT_LISTMONK_UNLINK_MAX_TRIES) { unset($q[$id]); $gave_up = true; }
            else { $q[$id] = $tries + 1; }
            return $q;
        });
        if ($done) $out['cleared']++;
        if ($gave_up) $out['gave_up']++;
    }
    return $out;
}

if (function_exists('add_action') && function_exists('add_filter')) {
    add_action('alt_listmonk_retry_unlinks_event', 'alt_listmonk_retry_unlinks');
    add_filter('cron_schedules', function ($s) {
        $s['alt_every_15_minutes'] = array('interval' => 900, 'display' => 'Every 15 minutes');
        return $s;
    });
    add_action('init', function () {
        if (!wp_next_scheduled('alt_listmonk_retry_unlinks_event')) {
            wp_schedule_event(time() + 300, 'alt_every_15_minutes', 'alt_listmonk_retry_unlinks_event');
        }
    });
}

/** Mirror whatever the table now says about this address. Never throws. */
function alt_listmonk_sync_email($email) {
    try {
        if (!function_exists('alt_digest_get_by_email')) return 'skipped';
        $row = alt_digest_get_by_email($email);
        if (!$row) return 'skipped';
        return alt_listmonk_sync_row($row);
    } catch (Throwable $e) {
        return 'failed';
    }
}

/**
 * One batch of the backfill: rows that are confirmed AND have a confirmed_at
 * timestamp (proof of consent), by id. Idempotent: it only adds list
 * membership. Returns counts and the next cursor; next_after_id null = done.
 */
function alt_listmonk_backfill_batch($after_id = 0, $limit = 100) {
    global $wpdb;
    $limit = max(1, min(200, (int) $limit));
    $out = array('processed' => 0, 'synced' => 0, 'failed' => 0, 'other' => 0, 'next_after_id' => null);
    if (!function_exists('alt_subscribers_table')) return $out;
    $rows = $wpdb->get_results($wpdb->prepare(
        'SELECT * FROM ' . alt_subscribers_table()
        . " WHERE status = 'confirmed' AND confirmed_at IS NOT NULL AND id > %d ORDER BY id ASC LIMIT %d",
        (int) $after_id, $limit), ARRAY_A);
    foreach ((array) $rows as $row) {
        $r = alt_listmonk_sync_row($row);
        $out['processed']++;
        if ($r === 'synced') $out['synced']++;
        elseif ($r === 'failed') $out['failed']++;
        else $out['other']++;
        $out['next_after_id'] = (int) $row['id'];
    }
    if (count((array) $rows) < $limit) $out['next_after_id'] = null;
    return $out;
}

/** REST: POST /layoffs/v1/listmonk-backfill?after_id=0&limit=100, API-key gated. */
function alt_api_listmonk_backfill($request) {
    $after = (int) $request->get_param('after_id');
    $limit = (int) ($request->get_param('limit') ?: 100);
    if (alt_listmonk_config() === null) {
        return new WP_REST_Response(array('ok' => false, 'reason' => 'listmonk not configured'), 503);
    }
    return new WP_REST_Response(array_merge(array('ok' => true), alt_listmonk_backfill_batch($after, $limit)), 200);
}

function alt_listmonk_register_routes() {
    register_rest_route('layoffs/v1', '/listmonk-config', array(
        'methods'             => array('GET', 'POST'),
        'callback'            => 'alt_api_listmonk_config',
        'permission_callback' => function_exists('alt_api_permission') ? 'alt_api_permission' : '__return_false',
    ));
    register_rest_route('layoffs/v1', '/listmonk-backfill', array(
        'methods'             => 'POST',
        'callback'            => 'alt_api_listmonk_backfill',
        'permission_callback' => function_exists('alt_api_permission') ? 'alt_api_permission' : '__return_false',
    ));
}
add_action('rest_api_init', 'alt_listmonk_register_routes');
