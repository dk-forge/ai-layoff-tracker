<?php
/** Drive actual signup, signed preferences and confirmation against SQLite and a mail fixture. */
define('ALT_HARNESS_STUBS_ONLY', true);
define('ALT_PLUGIN_URL', '/fixture/');
define('ALT_VERSION', 'fixture');
require __DIR__ . '/digest_harness.php';
require dirname($argv[1]) . '/subscriber-prefs.php';
require dirname($argv[1]) . '/ses-mail.php';
require dirname($argv[1]) . '/digest-open-roles.php';
function tit_open_roles_choices() {
    return array('countries' => array('US' => 'United States'), 'families' => array('engineering' => 'Engineering'));
}
require dirname($argv[1]) . '/account-mail.php';
require dirname($argv[1]) . '/subscribe-placements.php';
require dirname($argv[1]) . '/site-footer.php';

function add_filter(...$args) {}
function wp_salt($scheme) { return 'fixture-only-salt'; }
function is_admin() { return false; }
function is_feed() { return false; }
function is_embed() { return false; }
function doing_filter($filter) { return false; }
function is_singular($type) { return $type === 'post'; }
function in_the_loop() { return true; }
function is_main_query() { return true; }
function current_subscriber() { return alt_digest_get_by_email('reader@example.test'); }
function preference_request($token, $method, $post = array()) {
    $_SERVER['REQUEST_METHOD'] = $method;
    $_POST = $post;
    try {
        alt_prefs_handle($token);
    } catch (AltDie $e) {
        return $e->getMessage();
    }
}

$tracker = alt_digest_subscribe_form('layoff');
$blog = alt_digest_append_to_post('<p>Fixture blog article.</p>');
$no_duplicate = alt_digest_append_to_post($tracker) === $tracker;
$footer = alt_site_footer_html();

$fields = array('alt_place' => 'US:San Francisco', 'alt_industry' => 'other', 'alt_industry_tell' => 'Public health',
    'alt_role' => 'data_ai', 'alt_other_places' => json_encode(array(
    array('value' => 'NL:Amsterdam'),
    array('value' => 'other', 'suggestion' => 'Lisbon'),
)));
$places = alt_signup_places_from_post($fields);
$open_roles = alt_open_roles_prefs_from_post(array('alt_talent_country' => 'DE'));
$native_places = alt_signup_places_from_post(array(
    'alt_place' => 'IN', 'alt_extra_place' => 'US-CA', 'alt_remove_other' => array('0'),
    'alt_other_places' => $fields['alt_other_places'],
));
$invalid = alt_signup_places_from_post(array('alt_place' => 'made-up-key'));
$blank_other = alt_signup_places_from_post(array('alt_place' => 'other'));
function submit_fixture_signup($fields) {
    $_POST = $fields + array('alt_digest_nonce' => 'good-nonce', 'alt_ts' => time() - 10,
        'alt_email' => 'reader@example.test', 'alt_freq' => 'daily',
        'alt_list_layoff' => '1', 'alt_list_articles' => '1');
    $_SERVER['REMOTE_ADDR'] = '203.0.113.10';
    $_SERVER['REQUEST_METHOD'] = 'POST';
    try {
        alt_digest_subscribe_submit();
    } catch (AltRedirect $e) {
        parse_str(parse_url($GLOBALS['__redirect'], PHP_URL_QUERY), $query);
        return $query['alt_dg'];
    }
}
$GLOBALS['__local_mail_failure'] = true;
$first_attempt = submit_fixture_signup($fields);
$GLOBALS['__local_mail_failure'] = false;
$retry = submit_fixture_signup($fields);
$confirmation = $GLOBALS['__mails'][0] ?? null;
$pending = current_subscriber();
$_REQUEST['t'] = $pending['confirm_token'];
try {
    alt_digest_confirm();
} catch (AltRedirect $e) {}
$confirmed = current_subscriber();
$token = alt_prefs_token($confirmed);
$page = preference_request($token, 'GET', array('alt_prefs_save' => '1', 'alt_list_layoff' => '1'));
$after_get = current_subscriber();
$updated = preference_request($token, 'POST', array(
    'alt_prefs_save' => '1', 'alt_list_layoff' => '1', 'alt_list_articles' => '1',
    'alt_freq_layoff' => 'daily', 'alt_freq_articles' => 'weekly',
    'alt_place' => 'other', 'alt_place_tell' => 'Lisbon', 'alt_other_places' => '[]',
));
$saved = json_decode(current_subscriber()['signup_places'], true);
$dead = preference_request($token . 'a', 'GET');
$manage = alt_prefs_url($confirmed);
echo json_encode(compact('tracker', 'blog', 'footer', 'no_duplicate', 'open_roles', 'native_places', 'places', 'invalid', 'blank_other', 'first_attempt',
    'retry', 'confirmation', 'pending', 'page', 'after_get', 'confirmed', 'updated', 'saved', 'dead', 'manage'));
