<?php
// Real form and submit handlers, in-memory WordPress storage, no network.
define('ALT_HARNESS_STUBS_ONLY', true);
if ($argv[3] !== 'default') define('ALT_DIGEST_SIGNUP_USE_LISTMONK', $argv[3] === 'on');
if ($argv[4] !== '') define('ALT_DIGEST_LISTMONK_LIST_UUID', $argv[4]);
$GLOBALS['__signup_hooks'] = array();
require __DIR__ . '/digest_harness.php';

class SignupTransportError {}
function is_wp_error($result) { return $result instanceof SignupTransportError; }
function wp_remote_retrieve_response_code($response) { return $response['code']; }
function wp_remote_retrieve_body($response) { return $response['body']; }
function wp_safe_remote_post($url, $args) {
    $GLOBALS['requests'][] = array('url' => $url, 'args' => $args);
    if ($GLOBALS['provider_response'] === 'transport') return new SignupTransportError();
    return $GLOBALS['provider_response'];
}

$case = json_decode($argv[5], true);
$GLOBALS['requests'] = array();
$GLOBALS['provider_response'] = $case['response'] ?? array('code' => 200, 'body' => '{"data":true}');
$_SERVER['HTTP_REFERER'] = home_url('/ai-layoff-tracker/?utm_source=fixture&utm_campaign=signup');
$_SERVER['REMOTE_ADDR'] = '203.0.113.8';
$email = 'reader@example.test';
$form = alt_digest_subscribe_form($case['context'] ?? 'layoff');
preg_match('/name="action" value="([^"]+)"/', $form, $action);
preg_match('/name="alt_digest_nonce" value="([^"]+)"/', $form, $nonce);
$_POST = array_replace(array(
    'alt_digest_nonce' => $nonce[1],
    'alt_ts'          => time() - 10,
    'alt_email'       => $email,
    'alt_list_layoff' => '1',
), strpos($form, 'name="alt_digest_listmonk"') !== false ? array('alt_digest_listmonk' => '1') : array(),
   $case['post'] ?? array());
$handler = $action[1];
$callback = $GLOBALS['__signup_hooks']['admin_post_nopriv_' . $handler];
if ($callback !== $GLOBALS['__signup_hooks']['admin_post_' . $handler]) {
    throw new RuntimeException('Authenticated and anonymous signup must use the same handler');
}
for ($attempt = 0; $attempt < ($case['attempts'] ?? 1); $attempt++) {
    try { $callback(); } catch (AltRedirect $e) {}
    if (!empty($case['recover'])) $GLOBALS['provider_response'] = array('code' => 200, 'body' => '{"data":true}');
}

parse_str(parse_url($GLOBALS['__redirect'], PHP_URL_QUERY), $_GET);
echo json_encode(array(
    'form'     => $form,
    'notice'   => $_GET['alt_dg'] ?? '',
    'terminal' => alt_digest_subscribe_form($case['context'] ?? 'layoff'),
    'query'    => $_GET,
    'requests' => $GLOBALS['requests'],
    'row'      => alt_digest_get_by_email($email),
    'mail'     => $GLOBALS['__mails'],
)), "\n";
