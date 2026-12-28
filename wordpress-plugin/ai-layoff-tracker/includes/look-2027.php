<?php
/**
 * The 2027 look for the tracker pages. Approved by the owner on 28 Dec 2026, so it is ON by default.
 *
 * One switch, and it is the rollback: set the option `alt_look_2027` to 'off' and every
 * tracker page returns to today's design at once (?look=2027 still previews it). Otherwise
 * class `alt-look-2027` goes on <body> and assets/look-2027.css loads. The look changes
 * presentation only, reads no data and sets nothing.
 *
 * Colours, type and radii come from the home-v5 drawing
 * (/design/look-review-2026-12-28/home-v5/tokens-home-v5.css). Numbers are never
 * typed here: every figure on the page is still the live one.
 */

if (!defined('ABSPATH')) exit;

/**
 * Is this a tracker page? Only a page that carries one of this plugin's shortcodes.
 * The generated landing pages (country, industry, report) get the look in a later
 * step; until then they keep today's design, so no page is half-styled.
 */
function alt_look_2027_is_tracker_page() {
    if (!is_singular()) return false;
    $content = (string) get_post_field('post_content', get_queried_object_id());
    return strpos($content, '[alt_') !== false;
}

function alt_look_2027_on() {
    if (!alt_look_2027_is_tracker_page()) return false;
    if (get_option('alt_look_2027', 'on') !== 'off') return true;
    return isset($_GET['look']) && $_GET['look'] === '2027'; // phpcs:ignore WordPress.Security.NonceVerification
}

function alt_look_2027_body_class($classes) {
    if (alt_look_2027_on()) $classes[] = 'alt-look-2027';
    return $classes;
}
add_filter('body_class', 'alt_look_2027_body_class');

function alt_look_2027_enqueue() {
    if (is_admin() || !alt_look_2027_on()) return;
    $rel = 'assets/look-2027.css';
    $t = @filemtime(ALT_PLUGIN_DIR . $rel);
    wp_enqueue_style('alt-look-2027', ALT_PLUGIN_URL . $rel, array('alt-styles'), ALT_VERSION . ($t ? '.' . $t : ''));
}
add_action('wp_enqueue_scripts', 'alt_look_2027_enqueue', 40);
