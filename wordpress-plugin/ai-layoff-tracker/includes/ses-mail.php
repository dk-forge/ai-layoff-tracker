<?php
/**
 * Plugin mail through Amazon SES SMTP (owner decision 2026-12-08: Brevo off).
 *
 * Dormant until credentials are stored. Credentials come from wp-config
 * constants (ALT_SES_SMTP_USER / ALT_SES_SMTP_PASSWORD, optional
 * ALT_SES_SMTP_HOST) or, when no constants exist, from the option written by
 * the keyed POST /layoffs/v1/ses-config route (workflow "SES config"). The
 * password is never echoed, logged or returned.
 *
 * Scope: only messages whose From address is on the verified sending domain
 * are routed through SES. Anything else (WordPress's own admin mail) keeps the
 * host's default so SES never rejects an unverified sender silently.
 *
 * When SES is configured, alt_digest_deliver() skips the Brevo HTTP API and
 * the message goes through wp_mail, i.e. through this SMTP route. That moves
 * the confirmation email and the preferences emails off Brevo.
 */
if (!defined('ABSPATH')) exit;

function alt_ses_smtp_config() {
    $host = defined('ALT_SES_SMTP_HOST') ? (string) ALT_SES_SMTP_HOST : '';
    $user = defined('ALT_SES_SMTP_USER') ? (string) ALT_SES_SMTP_USER : '';
    $pass = defined('ALT_SES_SMTP_PASSWORD') ? (string) ALT_SES_SMTP_PASSWORD : '';
    if ($user === '' || $pass === '') {
        $o = get_option('alt_ses_smtp_credentials', array());
        if (is_array($o)) {
            $host = $host !== '' ? $host : (string) ($o['host'] ?? '');
            $user = (string) ($o['user'] ?? '');
            $pass = (string) ($o['pass'] ?? '');
        }
    }
    if ($user === '' || $pass === '') return null;
    if ($host === '') $host = 'email-smtp.eu-west-1.amazonaws.com';
    if (!preg_match('/^email-smtp\.[a-z0-9-]+\.amazonaws\.com$/', $host)) return null;
    return array('host' => $host, 'user' => $user, 'pass' => $pass);
}

function alt_ses_configured() {
    return alt_ses_smtp_config() !== null;
}

/** True when this From address is on the domain SES sends for. */
function alt_ses_from_ok($from) {
    return (bool) preg_match('/@asktherecruiter\.com$/i', trim((string) $from));
}

function alt_ses_phpmailer_init($phpmailer) {
    $cfg = alt_ses_smtp_config();
    if ($cfg === null || !is_object($phpmailer) || !alt_ses_from_ok($phpmailer->From ?? '')) return;
    $phpmailer->isSMTP();
    $phpmailer->Host = $cfg['host'];
    $phpmailer->Port = 587;
    $phpmailer->SMTPAuth = true;
    $phpmailer->SMTPSecure = 'tls';
    $phpmailer->Username = $cfg['user'];
    $phpmailer->Password = $cfg['pass'];
}
if (function_exists('add_action')) add_action('phpmailer_init', 'alt_ses_phpmailer_init', 20);

function alt_api_ses_config($request) {
    if ($request->get_method() === 'POST') {
        $b = json_decode((string) $request->get_body(), true);
        $b = is_array($b) ? $b : array();
        $user = trim((string) ($b['user'] ?? ''));
        $pass = trim((string) ($b['pass'] ?? ''));
        $host = trim((string) ($b['host'] ?? ''));
        if ($user === '' || $pass === '') {
            return new WP_REST_Response(array('ok' => false, 'reason' => 'user and pass required'), 400);
        }
        update_option('alt_ses_smtp_credentials', array('host' => $host, 'user' => $user, 'pass' => $pass), false);
    }
    return new WP_REST_Response(array('ok' => true, 'configured' => alt_ses_configured(),
        'source' => defined('ALT_SES_SMTP_PASSWORD') ? 'constant' : 'option'), 200);
}

function alt_ses_register_routes() {
    register_rest_route('layoffs/v1', '/ses-config', array(
        'methods'             => array('GET', 'POST'),
        'callback'            => 'alt_api_ses_config',
        'permission_callback' => function_exists('alt_api_permission') ? 'alt_api_permission' : '__return_false',
    ));
}
add_action('rest_api_init', 'alt_ses_register_routes');


/**
 * Owner rule 2026-12-08: every email says WHY it was sent and to WHOM.
 * Returns the header lines (X-ATR-* plus the SES message tags), or an empty
 * array when either value is missing, which callers treat as "do not send".
 */
function alt_mail_tag_headers($purpose, $audience) {
    $clean = function ($v) { return substr(preg_replace('/[^A-Za-z0-9_.@-]/', '_', (string) $v), 0, 128); };
    $purpose = $clean($purpose);
    $audience = $clean($audience);
    if ($purpose === '' || $audience === '') return array();
    return array(
        'X-ATR-Purpose: ' . $purpose,
        'X-ATR-Audience: ' . $audience,
        'X-SES-MESSAGE-TAGS: purpose=' . $purpose . ', audience=' . $audience,
    );
}
