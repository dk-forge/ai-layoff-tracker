<?php
/** Owner rule 2026-12-08: every email carries purpose and audience tags. */
if (!defined('ABSPATH') && !defined('ALT_VERSION')) { }

/**
 * Owner rule 2026-12-08: every email says WHY it was sent and to WHOM.
 * Returns the header lines (X-ATR-* plus the SES message tags), or an empty
 * array when either value is missing, which callers treat as "do not send".
 */
if (!function_exists('alt_mail_tag_headers')) {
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
}
