<?php
/**
 * The 2027 look for the blog: articles, the blog front page, category, tag, author and
 * search pages. Same cream page, Newsreader headlines, ink pill button and soft panels as
 * the new homepage.
 *
 * ON by default since 2026-12-29 (owner asked for the new designs out before the New Year
 * emails). Two ways off, both rollbacks: set option `alt_blog_look_2027` to 'off', or run the workflow
 * "Blog look switch" (no wp-admin; see alt_blog_look_2027_flag_off()). Either way
 * there is no class and no stylesheet, so every page is exactly as before. ?bloglook=2027
 * previews it while the option is off. The look is presentation only: no link, menu item,
 * form field, consent string or structured data is read or changed (the one text change is the
 * front page headline below, which also go back with the switch), and the
 * tracker pages keep their own switch (look-2027.php). assets/blog-look-2027.css is the
 * light theme only; dark keeps today's palette.
 */

if (!defined('ABSPATH')) exit;

function alt_blog_look_2027_is_blog_page() {
    if (is_admin() || is_feed() || is_404()) return false;
    return is_singular('post') || is_front_page() || is_home()
        || is_category() || is_tag() || is_author() || is_date() || is_search();
}

/**
 * Second way off, with no wp-admin: the workflow "Blog look switch" (state=off) puts an empty file
 * wp-content/uploads/alt-switches/blog-look-off on the host over the same FTPS login the deploy uses.
 * It lives outside the plugin folder on purpose: the deploy mirrors the plugin with --delete, which
 * would remove a file kept inside it. Beats the option and the preview parameter.
 */
function alt_blog_look_2027_flag_off() {
    return defined('WP_CONTENT_DIR') && file_exists(WP_CONTENT_DIR . '/uploads/alt-switches/blog-look-off');
}

/**
 * A page-cache hit skips PHP, so flipping the flag alone would not reach readers. On the first PHP
 * request after the flag appears or disappears (the workflow makes one with a cache buster), flush
 * the page caches once, the same way a version bump does.
 */
function alt_blog_look_2027_flush_on_flip() {
    $now = alt_blog_look_2027_flag_off() ? '1' : '0';
    if (get_option('alt_blog_look_flag_seen', '0') === $now) return;
    update_option('alt_blog_look_flag_seen', $now, false);
    if (function_exists('wp_cache_clear_cache')) wp_cache_clear_cache();   // WP Super Cache
    if (function_exists('w3tc_flush_all')) w3tc_flush_all();
    if (has_action('litespeed_purge_all')) do_action('litespeed_purge_all');
    if (function_exists('wp_cache_flush')) wp_cache_flush();
}
add_action('init', 'alt_blog_look_2027_flush_on_flip', 20);

function alt_blog_look_2027_on() {
    if (!alt_blog_look_2027_is_blog_page()) return false;
    if (alt_blog_look_2027_flag_off()) return false;
    if (get_option('alt_blog_look_2027', 'on') !== 'off') return true;
    return isset($_GET['bloglook']) && $_GET['bloglook'] === '2027'; // phpcs:ignore WordPress.Security.NonceVerification
}

function alt_blog_look_2027_body_class($classes) {
    if (alt_blog_look_2027_on()) $classes[] = 'alt-blog-look';
    return $classes;
}
add_filter('body_class', 'alt_blog_look_2027_body_class');

function alt_blog_look_2027_enqueue() {
    if (!alt_blog_look_2027_on()) return;
    $rel = 'assets/blog-look-2027.css';
    $t = @filemtime(ALT_PLUGIN_DIR . $rel);
    // Priority 40: after blog-reading.css (20) so it wins ties; versioned by file time like the others.
    wp_enqueue_style('alt-blog-look-2027', ALT_PLUGIN_URL . $rel, array(), ALT_VERSION . ($t ? '.' . $t : ''));
}
add_action('wp_enqueue_scripts', 'alt_blog_look_2027_enqueue', 40);

/**
 * Front page headline in the new homepage's words (owner 2026-12-29). The words live
 * in the page content in the database, so they are swapped as the page renders, only on the blog
 * front page and only while the look is on: switching the look off brings the old words back.
 * Exact-match swaps; if the page text changes, nothing is replaced.  The main button is handled separately below.
 */
function alt_blog_look_2027_front_copy() {
    return array(
        'Resume drafts adapted to every job.' => 'Tailor your resume for <em class="alt-hero-em">the job you want.</em>',
        'Tailor your resume for the job you want.' => 'Tailor your resume for <em class="alt-hero-em">the job you want.</em>',
    );
}

function alt_blog_look_2027_front_copy_filter($content, $block) {
    if (!is_string($content) || !is_array($block)) return $content;
    $name = $block['blockName'] ?? '';
    if ($name !== 'core/heading') return $content;
    if (!(is_front_page() || is_home()) || !alt_blog_look_2027_on()) return $content;
    $copy = alt_blog_look_2027_front_copy();
    return str_replace(array_keys($copy), array_values($copy), $content);
}
add_filter('render_block', 'alt_blog_look_2027_front_copy_filter', 10, 2);

/**
 * The front page's main button says what it does (owner/coordinator 2026-12-30): "See my match score",
 * going to the free match check /resume-score (public, works signed out). The old button sat on the home
 * page, where a new visitor could only join the waiting list. Exact match on the old label and link, front page
 * only, only while the look is on, so the off switch brings the old button back.
 */
function alt_blog_look_2027_front_button_filter($content, $block) {
    if (!is_string($content) || !is_array($block)) return $content;
    if (($block['blockName'] ?? '') !== 'core/button') return $content;
    if (!(is_front_page() || is_home()) || !alt_blog_look_2027_on()) return $content;
    if (strpos($content, '>Adapt my resume</a>') === false) return $content;
    $base = function_exists('alt_resume_cta_base') ? rtrim(alt_resume_cta_base(), '/') : 'https://asktherecruiter.com';
    $url = add_query_arg(array('utm_source' => 'blog', 'utm_medium' => 'cta', 'utm_campaign' => 'hero_button'), $base . '/resume-score');
    $content = preg_replace('#href="[^"]*"#', 'href="' . esc_url($url) . '"', $content, 1);
    return str_replace('>Adapt my resume</a>', '>See my match score</a>', $content);
}
add_filter('render_block', 'alt_blog_look_2027_front_button_filter', 10, 2);

/**
 * "Newsletter" item in the blog's top menu (owner 2026-12-29). Blog pages only, and only while the look
 * is on, so the off switch removes it too. Runs after header-dashboard-link.js (when that is registered)
 * so the phone menu keeps Jobs and Community before it. The jump target is the footer's #atr-newsletter.
 */
function alt_blog_look_2027_newsletter_link_enqueue() {
    if (!alt_blog_look_2027_on()) return;
    $deps = wp_script_is('alt-header-dashboard-link', 'registered') ? array('alt-header-dashboard-link') : array();
    wp_enqueue_script('alt-blog-newsletter-link', ALT_PLUGIN_URL . 'assets/blog-newsletter-link.js', $deps, ALT_VERSION, true);
}
add_action('wp_enqueue_scripts', 'alt_blog_look_2027_newsletter_link_enqueue', 41);
