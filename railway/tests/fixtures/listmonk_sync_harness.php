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
$GLOBALS['__lm_mirrored'] = array();
$GLOBALS['__lm_fail_unlink'] = false;

class WP_Error {}
function is_wp_error($x) { return $x instanceof WP_Error; }
function wp_remote_request($url, $args) {
    $path = parse_url($url, PHP_URL_PATH);
    $query = parse_url($url, PHP_URL_QUERY);
    $GLOBALS['__lm_calls'][] = array('method' => $args['method'], 'path' => $path, 'query' => $query,
        'headers' => $args['headers'], 'body' => isset($args['body']) ? json_decode($args['body'], true) : null,
        'timeout' => $args['timeout']);
    if ($GLOBALS['__lm_fail'] === 'transport') return new WP_Error();
    if ($GLOBALS['__lm_fail'] === 'throw') throw new RuntimeException('boom reader@example.com');
    if ($GLOBALS['__lm_fail']) return array('code' => 500, 'body' => '');
    if ($args['method'] === 'GET') {
        parse_str($query, $q);
        $results = array();
        foreach ($GLOBALS['__lm_existing'] as $e => $id) {
            if (strpos($q['query'], "'" . $e . "'") !== false) $results[] = array('id' => $id);
        }
        return array('code' => 200, 'body' => json_encode(array('data' => array('results' => $results))));
    }
    $body = json_decode($args['body'] ?? '{}', true);
    if (($body['action'] ?? '') === 'unsubscribe') {
        if ($GLOBALS['__lm_fail_unlink']) return array('code' => 503, 'body' => '');
        foreach ($body['ids'] as $id) unset($GLOBALS['__lm_mirrored'][$id]);
    }
    return array('code' => 200, 'body' => '{}');
}
function wp_remote_retrieve_response_code($r) { return $r['code']; }
function wp_remote_retrieve_body($r) { return $r['body']; }

require __DIR__ . '/digest_harness.php';
require $argv[3];

function calls_reset() { $GLOBALS['__lm_calls'] = array(); }
function calls() { return $GLOBALS['__lm_calls']; }
function signup_as($email, $lists, $freq = 'weekly', $partners = false) {
    $GLOBALS['__transients'] = array();
    $_POST = array('alt_digest_nonce' => 'good-nonce', 'alt_ts' => time() - 10,
                   'alt_email' => $email, 'alt_freq' => $freq, 'alt_website' => '');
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
function unsub_as($email, $one_click = false) {
    $r = row($email);
    $_REQUEST = array('t' => $r['unsub_token']);
    $_POST = $one_click ? array('List-Unsubscribe' => 'One-Click') : array('alt_unsub_confirm' => '1');
    $_SERVER['REQUEST_METHOD'] = 'POST';
    if (!$one_click) return drive('alt_digest_unsubscribe');
    try { alt_digest_unsubscribe(); }
    catch (AltDie $e) { return $e->getCode(); }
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

// 7. Backfill walks confirmed rows with confirmed_at.
calls_reset();
$b = alt_listmonk_backfill_batch(0, 200);
$out['backfill'] = $b;

// 8. A 503 on the actual list-write leaves the fake contact mirrored.
foreach (array('repeat' => 101, 'backfill' => 102, 'cron' => 103) as $path => $id) {
    $email = "$path@example.com";
    signup_as($email, array('layoff'));
    confirm_as($email);
    $GLOBALS['__lm_existing'][$email] = $id;
    $GLOBALS['__lm_mirrored'][$id] = true;
    $GLOBALS['__lm_fail_unlink'] = true;
    calls_reset();
    $first = unsub_as($email, true);
    $after_failure = array($first, row($email)['status'], isset($GLOBALS['__lm_mirrored'][$id]),
        (int) row($email)['listmonk_unlink_pending']);
    $first_writes = writes(calls());
    $GLOBALS['__lm_fail_unlink'] = false;
    calls_reset();
    if ($path === 'repeat') {
        $retry = unsub_as($email, true);
    } elseif ($path === 'backfill') {
        $retry = alt_listmonk_backfill_batch(row($email)['id'] - 1, 200);
    } else {
        $retry = function_exists('alt_listmonk_retry_optouts') ? alt_listmonk_retry_optouts() : null;
    }
    $retry_writes = writes(calls());
    $still_mirrored = isset($GLOBALS['__lm_mirrored'][$id]);
    calls_reset();
    $settled = unsub_as($email, true);
    $out['outage'][$path] = array($after_failure, $first_writes, $retry, $retry_writes,
        $still_mirrored, $settled, calls(), (int) row($email)['listmonk_unlink_pending']);
}

echo json_encode($out), "\n";
