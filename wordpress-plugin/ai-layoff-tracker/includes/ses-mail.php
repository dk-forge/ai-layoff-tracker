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
require_once __DIR__ . '/mail-tags.php';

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

/**
 * Send one message STRAIGHT through Amazon SES SMTP with WordPress's bundled
 * PHPMailer. wp_mail() is not used on purpose: the Brevo plugin replaces it
 * wholesale, so a phpmailer_init hook never runs and the mail left through
 * Brevo (proved 2026-12-08: SES counted 1 send in 24h while tests arrived).
 * $headers is a list of "Name: value" lines (tags, List-Unsubscribe).
 * Returns false when SES is not configured, the From is not on the verified
 * domain, or the tags are missing.
 */
function alt_ses_send($to, $subject, $html, $text, array $headers, $from_email, $from_name, $reply_to = '') {
    $cfg = alt_ses_smtp_config();
    if ($cfg === null || !alt_ses_from_ok($from_email)) return false;
    $has = array('x-atr-purpose' => false, 'x-atr-audience' => false);
    foreach ($headers as $h) { $k = strtolower(trim(strstr((string) $h, ':', true))); if (isset($has[$k])) $has[$k] = true; }
    if (in_array(false, $has, true)) return false;   // no tags, no send
    try {
        if (!class_exists('\\PHPMailer\\PHPMailer\\PHPMailer', false)) {
            $library = ABSPATH . WPINC . '/PHPMailer/';
            if (!is_readable($library . 'PHPMailer.php')) return false;
            require_once $library . 'Exception.php';
            require_once $library . 'PHPMailer.php';
            require_once $library . 'SMTP.php';
        }
        $mail = new \PHPMailer\PHPMailer\PHPMailer(true);
        $mail->isSMTP();
        $mail->Host = $cfg['host'];
        $mail->Port = 587;
        $mail->SMTPAuth = true;
        $mail->SMTPSecure = 'tls';
        $mail->Username = $cfg['user'];
        $mail->Password = $cfg['pass'];
        $mail->Timeout = 20;
        $mail->CharSet = 'UTF-8';
        $mail->setFrom($from_email, $from_name);
        if ($reply_to !== '') $mail->addReplyTo($reply_to);
        $mail->addAddress($to);
        $mail->Subject = $subject;
        if ($html !== '') { $mail->isHTML(true); $mail->Body = $html; $mail->AltBody = $text; }
        else { $mail->Body = $text; }
        foreach ($headers as $line) {
            $parts = explode(':', (string) $line, 2);
            if (count($parts) === 2) $mail->addCustomHeader(trim($parts[0]), trim($parts[1]));
        }
        return (bool) $mail->send();
    } catch (Throwable $e) {
        return false;
    }
}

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
 * POST /layoffs/v1/ses-test {to}: one tagged test email to the owner's own
 * mailbox. The recipient must be on the owner's company domain (never a
 * free-form address). Carries a 6-digit code on its own line so the Gmail
 * "Copy code" chip can be checked.
 */
function alt_api_ses_test($request) {
    if (!alt_ses_configured()) return new WP_REST_Response(array('ok' => false, 'reason' => 'SES not configured'), 409);
    $b = json_decode((string) $request->get_body(), true);
    $to = is_array($b) ? trim((string) ($b['to'] ?? '')) : '';
    if (!preg_match('/^[A-Za-z0-9._-]+@dakotta\.com$/', $to)) {
        return new WP_REST_Response(array('ok' => false, 'reason' => 'recipient must be on the owner domain'), 400);
    }
    $code = (string) wp_rand(100000, 999999);
    $tags = function_exists('alt_mail_tag_headers') ? alt_mail_tag_headers('ses-test', 'owner') : array();
    if (!$tags) return new WP_REST_Response(array('ok' => false, 'reason' => 'tags missing'), 500);
    $variant = is_array($b) ? (string) ($b['variant'] ?? '') : '';
    if ($variant === 'b') {
        // Variant B: transactional sender, HTML part, the code in a sentence AND alone.
        $text = "Your AskTheRecruiter verification code is " . $code . "\n\n" . $code . "\n\nThis code expires in 10 minutes. If you did not ask for it, ignore this email.\n";
        $html = '<div style="font-family:sans-serif;max-width:480px"><p>Your AskTheRecruiter verification code is ' . $code . '</p>'
              . '<p style="font-size:32px;font-weight:bold;letter-spacing:4px;margin:16px 0">' . $code . '</p>'
              . '<p style="color:#555">This code expires in 10 minutes. If you did not ask for it, ignore this email.</p></div>';
        $ok = alt_ses_send($to, $code . ' is your AskTheRecruiter verification code', $html, $text, $tags,
                           'verify@asktherecruiter.com', 'AskTheRecruiter.com');
    } else {
        $body = "Your verification code is\n\n" . $code . "\n\nThis code expires in 10 minutes. Or sign in with this link:\nhttps://asktherecruiter.com/\n\nIf you did not ask for this, ignore this email.\n";
        $ok = alt_ses_send($to, $code . ' is your AskTheRecruiter verification code', '', $body, $tags,
                           'newsletter@asktherecruiter.com', 'AskTheRecruiter.com');
    }
    return new WP_REST_Response(array('ok' => (bool) $ok, 'sent' => (bool) $ok), $ok ? 200 : 502);
}
add_action('rest_api_init', function () {
    register_rest_route('layoffs/v1', '/ses-test', array(
        'methods'             => 'POST',
        'callback'            => 'alt_api_ses_test',
        'permission_callback' => function_exists('alt_api_permission') ? 'alt_api_permission' : '__return_false',
    ));
});
