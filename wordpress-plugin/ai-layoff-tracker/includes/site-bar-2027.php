<?php
/**
 * One top bar for the whole site (Dk 2026-12-30): the blog and both trackers get the same bar as the new
 * homepage: logo, Tools, Trackers, Blog, Log in and one button; signed in, Jobs, Applications, Career profile
 * and the name menu. Built by assets/site-bar-2027.js from the existing header, so no database template
 * part is touched. Every old link stays reachable: the tracker and blog section links move into a small second row
 * (and the phone menu); the original header stays in the page, hidden by CSS only while the bar is on.
 *
 * OFF by default. Ways on: option `alt_bar_2027` = 'on', or ?bar=2027 as a preview. Ways off (rollback, no wp-admin):
 * the file wp-content/uploads/alt-switches/bar-2027-off (kept outside the plugin folder because the deploy mirrors the
 * plugin with --delete), or the option set back to 'off'. Off means no class, no script, no stylesheet.
 */

if (!defined('ABSPATH')) exit;

function alt_bar_2027_flag_off() {
    return defined('WP_CONTENT_DIR') && file_exists(WP_CONTENT_DIR . '/uploads/alt-switches/bar-2027-off');
}

function alt_bar_2027_on() {
    if (is_admin() || is_feed() || is_404()) return false;
    if (alt_bar_2027_flag_off()) return false;
    if (get_option('alt_bar_2027', 'off') === 'on') return true;
    return isset($_GET['bar']) && $_GET['bar'] === '2027'; // phpcs:ignore WordPress.Security.NonceVerification
}

function alt_bar_2027_body_class($classes) {
    if (alt_bar_2027_on()) $classes[] = 'alt-bar-2027';
    return $classes;
}
add_filter('body_class', 'alt_bar_2027_body_class');

function alt_bar_2027_enqueue() {
    if (!alt_bar_2027_on()) return;
    $css = 'assets/site-bar-2027.css';
    $js = 'assets/site-bar-2027.js';
    $tc = @filemtime(ALT_PLUGIN_DIR . $css);
    $tj = @filemtime(ALT_PLUGIN_DIR . $js);
    wp_enqueue_style('alt-site-bar-2027', ALT_PLUGIN_URL . $css, array(), ALT_VERSION . ($tc ? '.' . $tc : ''));
    wp_enqueue_script('alt-site-bar-2027', ALT_PLUGIN_URL . $js, array(), ALT_VERSION . ($tj ? '.' . $tj : ''), true);
}
add_action('wp_enqueue_scripts', 'alt_bar_2027_enqueue', 45);
