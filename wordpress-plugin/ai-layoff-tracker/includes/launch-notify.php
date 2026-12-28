<?php
/**
 * "Want to know when Ask The Recruiter opens?" block (Dk approved the words, 28 Dec 2026).
 *
 * One email box and one consent tick. It posts to the app's own waitlist,
 * POST /api/beta/waitlist, on the same origin as this install, so the blog,
 * both trackers, home and Jobs all write to ONE store with ONE confirmation
 * email. Nothing is stored by WordPress. Launch-only people are not digest
 * subscribers, so they never enter a digest.
 *
 * FAIL CLOSED: the block is rendered hidden and the browser shows it only when
 * GET /api/beta/status answers 200 with launch_open === true. A missing field,
 * a timeout, a network error or any other status leaves it hidden, because a
 * backend without the launch list stores the row but sends no confirmation.
 *
 * The words live in alt_launch_notify_copy() so they can be swapped in one place.
 * Config rides a data- attribute, never an inline script (Autoptimize).
 * Turnstile loads on first focus, so the page carries no extra weight until a
 * reader starts to type.
 */
if (!defined('ABSPATH')) {
    exit;
}

const ALT_LAUNCH_CONSENT_VERSION = 'launch-2026-12';

function alt_launch_notify_copy() {
    return array(
        'heading' => 'Want to know when Ask The Recruiter opens?',
        'lead'    => 'Leave your email and we write once, the day we open to everyone.',
        'button'  => 'Tell me',
        'consent' => 'Email me once when Ask The Recruiter opens to everyone. We send a link first to confirm. I can unsubscribe anytime.',
        'done'    => 'Check your inbox for a confirmation link.',
    );
}

function alt_launch_notify_block($placement = 'tracker') {
    $c = alt_launch_notify_copy();
    static $n = 0;
    $id = 'alt-launch-' . ++$n;
    $ver = defined('ALT_VERSION') ? ALT_VERSION : '0';
    wp_enqueue_style('alt-launch-notify', ALT_PLUGIN_URL . 'assets/launch-notify.css', array(), $ver);
    wp_enqueue_script('alt-launch-notify', ALT_PLUGIN_URL . 'assets/launch-notify.js', array(), $ver, true);
    $cfg = array(
        'endpoint' => '/api/beta/waitlist',
        'statusEndpoint' => '/api/beta/status',
        'siteKey'  => defined('ALT_ROO_TURNSTILE_SITE_KEY') ? ALT_ROO_TURNSTILE_SITE_KEY : '',
        'version'  => ALT_LAUNCH_CONSENT_VERSION,
        'placement' => sanitize_key($placement),
        'done'     => $c['done'],
    );
    ob_start();
    ?>
    <section class="alt-launch" hidden aria-labelledby="<?php echo esc_attr($id); ?>-h" data-alt-launch="<?php echo esc_attr(wp_json_encode($cfg)); ?>">
        <h2 id="<?php echo esc_attr($id); ?>-h"><?php echo esc_html($c['heading']); ?></h2>
        <p class="alt-launch-lead"><?php echo esc_html($c['lead']); ?></p>
        <form class="alt-launch-form" novalidate>
            <div class="alt-launch-row">
                <label class="screen-reader-text alt-launch-sr" for="<?php echo esc_attr($id); ?>-e">Email</label>
                <input type="email" id="<?php echo esc_attr($id); ?>-e" name="email" autocomplete="email" maxlength="190" placeholder="you@example.com" required>
                <button type="submit" class="alt-launch-btn"><?php echo esc_html($c['button']); ?></button>
            </div>
            <label class="alt-launch-consent"><input type="checkbox" name="consent" value="1">
                <span><?php echo esc_html($c['consent']); ?> <a href="https://asktherecruiter.com/privacy">Privacy</a></span></label>
            <div aria-hidden="true" class="alt-launch-honey"><input type="text" name="website" tabindex="-1" autocomplete="off"></div>
            <div class="alt-launch-ts"></div>
            <p class="alt-launch-status" role="status" aria-live="polite"></p>
        </form>
    </section>
    <?php
    return ob_get_clean();
}
