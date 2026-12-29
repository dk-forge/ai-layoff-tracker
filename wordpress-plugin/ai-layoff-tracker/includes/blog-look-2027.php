<?php
/**
 * The 2027 look for the blog: articles, the blog front page, category, tag, author and
 * search pages. Same cream page, Newsreader headlines, ink pill button and soft panels as
 * the new homepage.
 *
 * ON by default since 2026-12-29 (owner asked for the new designs out before the New Year
 * emails). One switch, and it is the rollback: set option `alt_blog_look_2027` to 'off' and
 * there is no class and no stylesheet, so every page is exactly as before. ?bloglook=2027
 * previews it while the option is off. The look is presentation only: no text,
 * link, menu item, form field, consent string or structured data is read or changed, and the
 * tracker pages keep their own switch (look-2027.php). assets/blog-look-2027.css is the
 * light theme only; dark keeps today's palette.
 */

if (!defined('ABSPATH')) exit;

function alt_blog_look_2027_is_blog_page() {
    if (is_admin() || is_feed() || is_404()) return false;
    return is_singular('post') || is_front_page() || is_home()
        || is_category() || is_tag() || is_author() || is_date() || is_search();
}

function alt_blog_look_2027_on() {
    if (!alt_blog_look_2027_is_blog_page()) return false;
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
