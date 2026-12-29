<?php
/**
 * Drives includes/listmonk-sync.php through the REAL subscribe/confirm/
 * unsubscribe handlers (digest_harness.php: WordPress stubs + SQLite $wpdb).
 * Listmonk is a recording fake. Prints one JSON object.
 * argv[1] subscribe.php, argv[2] digest-api.php, argv[3] listmonk-sync.php
 */
define('ALT_HARNESS_STUBS_ONLY', true);
$GLOBALS['__lm_calls'] = array();
$GLOBALS['__lm_fail'] = false;
$GLOBALS['__lm_existing'] = array();   // email => id

class WP_Error {}
if (!function_exists('add_option')) { function add_option($k, $v = '', $d = '', $a = 'yes') { if (array_key_exists($k, $GLOBALS['__options'])) return false; $GLOBALS['__options'][$k] = $v; return true; } }
if (!function_exists('delete_option')) { function delete_option($k) { unset($GLOBALS['__options'][$k]); return true; } }
if (!function_exists('add_filter')) { function add_filter(...$a) {} }
function is_wp_error($x) { return $x instanceof WP_Error; }
function wp_remote_request($url, $args) {
    $path = parse_url($url, PHP_URL_PATH);
    $query = parse_url($url, PHP_URL_QUERY);
    $GLOBALS['__lm_calls'][] = array('method' => $args['method'], 'path' => $path, 'query' => $query,
        'headers' => $args['headers'], 'body' => isset($args['body']) ? json_decode($args['body'], true) : null,
        'timeout' => $args['timeout']);
    if ($GLOBALS['__lm_fail'] === 'transport') return new WP_Error();
    if ($GLOBALS['__lm_fail'] === 'throw') throw new RuntimeException('boom reader@example.com');
    if ($GLOBALS['__lm_fail'] === 'writes_503' && $args['method'] !== 'GET') return array('code' => 503, 'body' => '');
    if ($GLOBALS['__lm_fail'] && $GLOBALS['__lm_fail'] !== 'writes_503') return array('code' => 500, 'body' => '');
    if ($args['method'] === 'GET') {
        parse_str($query, $q);
        $results = array();
        if (isset($q['query']) && $q['query'] !== '') return array('code' => 403, 'body' => 'Permission denied: subscribers:sql_query');
        // Listmonk 5.x matches search as a case-insensitive regex on name or email
        $needle = strtolower($q['search'] ?? '');
        $filler = array();
        if (stripslashes($needle) === 'pagemany@example.com') {
            for ($i = 60; $i >= 1; $i--) $filler[] = array('id' => 5000 + $i, 'email' => 'f' . $i . 'pagemany@example.com');
        }
        foreach ($filler as $f) $results[] = $f;
        foreach ($GLOBALS['__lm_existing'] as $e => $id) {
            if ($needle !== '' && @preg_match('~' . str_replace('~', '\\~', $needle) . '~i', $e)) $results[] = array('id' => $id, 'email' => $e);
        }
        // a near match that must never be taken for the address
        if ($needle !== '') $results[] = array('id' => 999999, 'email' => 'x' . $needle);
        $per = max(1, (int) ($q['per_page'] ?? 20));
        $page = max(1, (int) ($q['page'] ?? 1));
        $total = count($results);
        $results = array_slice($results, ($page - 1) * $per, $per);
        return array('code' => 200, 'body' => json_encode(array('data' => array(
            'results' => $results, 'total' => $total, 'per_page' => $per, 'page' => $page))));
    }
    return array('code' => 200, 'body' => '{}');
}
function wp_remote_retrieve_response_code($r) { return $r['code']; }
function wp_remote_retrieve_body($r) { return $r['body']; }

require __DIR__ . '/digest_harness.php';
require $argv[3];

function calls_reset() { $GLOBALS['__lm_calls'] = array(); }
function calls() { return $GLOBALS['__lm_calls']; }
function signup_as($email, $lists, $freq = 'weekly', $partners = false, $choices = array()) {
    $GLOBALS['__transients'] = array();
    $_POST = array('alt_digest_nonce' => 'good-nonce', 'alt_ts' => time() - 10,
                   'alt_email' => $email, 'alt_freq' => $freq, 'alt_website' => '') + $choices;
    foreach ($lists as $l) $_POST['alt_list_' . $l] = '1';
    if ($partners) $_POST['alt_partners'] = '1';
    $_SERVER['REMOTE_ADDR'] = '203.0.113.' . rand(1, 250);
    $_SERVER['REQUEST_METHOD'] = 'POST';
    return drive('alt_digest_subscribe_submit');
}
function confirm_as($email) {
    $r = row($email);
    $_REQUEST = array('t' => $r['confirm_token']);
    $_SERVER['REQUEST_METHOD'] = 'GET';
    return drive('alt_digest_confirm');
}
function unsub_as($email) {
    $r = row($email);
    $_REQUEST = array('t' => $r['unsub_token']);
    $_POST = array('alt_unsub_confirm' => '1');
    $_SERVER['REQUEST_METHOD'] = 'POST';
    return drive('alt_digest_unsubscribe');
}
function writes($calls) { return array_values(array_filter($calls, function ($c) { return $c['method'] !== 'GET'; })); }

$out = array();
define('ALT_LISTMONK_URL', 'https://email.example.test');
define('ALT_LISTMONK_API_USER', 'trackers-signup-test');
define('ALT_LISTMONK_API_TOKEN', 'secret-token');

// 1. Pending signup: nothing at all reaches Listmonk.
calls_reset();
$out['pending_signup'] = signup_as('a@example.com', array('layoff'), 'daily');
$out['pending_calls'] = calls();

// 2. Confirm: NEW contact, preconfirmed, right list, tags, attribs.
calls_reset();
$out['confirm_a'] = confirm_as('a@example.com');
$out['confirm_calls'] = calls();

// 3. Talent + articles + partners.
signup_as('b@example.com', array('talent', 'articles'), 'weekly', true);
calls_reset();
confirm_as('b@example.com');
$out['b_calls'] = calls();

// 4. Existing Listmonk contact: lists only, no POST, no attribs rewritten.
$GLOBALS['__lm_existing']['c@example.com'] = 77;
signup_as('c@example.com', array('layoff'));
calls_reset();
confirm_as('c@example.com');
$out['existing_calls'] = calls();

// 5. Unsubscribe: unsubscribe from all three lists, never a create.
calls_reset();
$out['unsub_a'] = unsub_as('b@example.com') ;
$GLOBALS['__lm_existing']['b@example.com'] = 55;
calls_reset();
signup_as('d@example.com', array('layoff'));
confirm_as('d@example.com');
$GLOBALS['__lm_existing']['d@example.com'] = 66;
calls_reset();
unsub_as('d@example.com');
$out['unsub_calls'] = calls();

// 6. Failures (500, transport, exception): flow unaffected, status recorded.
foreach (array('http' => true, 'transport' => 'transport', 'throw' => 'throw') as $name => $mode) {
    $GLOBALS['__lm_fail'] = $mode;
    $email = "f$name@example.com";
    signup_as($email, array('layoff'));
    $res = confirm_as($email);
    $out['fail_' . $name] = array($res, row($email)['status']);
}
$GLOBALS['__lm_fail'] = false;
$out['status_option'] = get_option('alt_listmonk_sync_status');
$out['logs_have_address'] = strpos(json_encode(get_option('alt_listmonk_sync_status')), '@') !== false;

// 7. Backfill only touches confirmed rows with confirmed_at.
calls_reset();
$b = alt_listmonk_backfill_batch(0, 200);
$out['backfill'] = $b;

$choices = array('alt_place' => 'DE', 'alt_industry' => 'agriculture', 'alt_role' => 'other',
    'alt_role_tell' => 'Fixture role', 'alt_extra_place' => 'US-CA', 'alt_other_places' => '[]');
signup_as('segmented@example.com', array('layoff'), 'weekly', false, $choices);
calls_reset();
confirm_as('segmented@example.com');
$out['new_segments'] = writes(calls());
$GLOBALS['__lm_existing']['segmented@example.com'] = 88;
calls_reset();
alt_listmonk_sync_email('segmented@example.com');
$out['existing_segments'] = writes(calls());

// 8. An opt-out whose unlink fails once is retried until the mirror confirms.
signup_as('retry@example.com', array('layoff'));
confirm_as('retry@example.com');
$GLOBALS['__lm_existing']['retry@example.com'] = 99;
$GLOBALS['__lm_fail'] = 'writes_503';
unsub_as('retry@example.com');
$out['retry_queue_after_failure'] = array_keys(get_option('alt_listmonk_unlink_retry', array()));
$out['retry_row_id'] = (int) row('retry@example.com')['id'];
$GLOBALS['__lm_fail'] = 'writes_503';
$still = alt_listmonk_retry_unlinks();
$out['retry_while_down'] = $still;
$GLOBALS['__lm_fail'] = false;
calls_reset();
$out['retry_when_up'] = alt_listmonk_retry_unlinks();
$out['retry_when_up_writes'] = writes(calls());
$out['retry_queue_after_success'] = array_keys(get_option('alt_listmonk_unlink_retry', array()));
$out['retry_queue_has_address'] = strpos(json_encode(get_option('alt_listmonk_unlink_retry')), '@') !== false;

// 9. A re-signup (row goes pending) while an opt-out is still queued: the
// unlink must still be performed, never dropped as 'skipped'.
signup_as('resign@example.com', array('layoff'));
confirm_as('resign@example.com');
$GLOBALS['__lm_existing']['resign@example.com'] = 123;
$GLOBALS['__lm_fail'] = 'writes_503';
unsub_as('resign@example.com');
$GLOBALS['__lm_fail'] = false;
signup_as('resign@example.com', array('layoff'));
$out['resign_status'] = row('resign@example.com')['status'];
calls_reset();
$out['resign_retry'] = alt_listmonk_retry_unlinks();
$out['resign_writes'] = writes(calls());
$out['resign_queue'] = array_keys(get_option('alt_listmonk_unlink_retry', array()));

// 10. Two failed opt-outs enqueued in a row both survive in the queue.
foreach (array('q1@example.com', 'q2@example.com') as $qe) {
    signup_as($qe, array('layoff'));
    confirm_as($qe);
    $GLOBALS['__lm_existing'][$qe] = 200 + strlen($qe);
}
$GLOBALS['__lm_fail'] = 'writes_503';
unsub_as('q1@example.com');
unsub_as('q2@example.com');
$GLOBALS['__lm_fail'] = false;
$out['two_queued'] = count(get_option('alt_listmonk_unlink_retry', array()));
$out['lock_released'] = !array_key_exists('alt_listmonk_unlink_lock', $GLOBALS['__options']);

// 11. Lookup edge cases: plus-addressed contact (regex metacharacter) and an
// address that sits beyond the first page of search matches.
foreach (array('plus+tag@example.com' => 301, 'pagemany@example.com' => 302) as $e => $id) {
    $GLOBALS['__lm_existing'][$e] = $id;
    $cfg = alt_listmonk_config();
    $found = alt_listmonk_find_id($e, $cfg, $code);
    $out['find_' . $e] = array($found, $code);
}
$cfg = alt_listmonk_config();
$out['find_absent'] = array(alt_listmonk_find_id('nobody@example.com', $cfg, $code), $code);

echo json_encode($out), "\n";
