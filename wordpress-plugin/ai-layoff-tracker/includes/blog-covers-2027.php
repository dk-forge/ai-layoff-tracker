<?php
/**
 * New-look covers for blog posts (owner direction 2026-12-29: pictures only, off until approved).
 *
 * Files live OUTSIDE the plugin folder (the deploy mirrors the plugin with --delete):
 *   wp-content/uploads/alt-covers/<post id>.png   one 1200x675 PNG per post
 *   wp-content/uploads/alt-covers/enabled         empty flag file; without it nothing changes
 * Both are put there by the workflow "Blog covers" (upload, enable, disable).
 *
 * Only the picture shown in cards and articles is swapped, and only for a post that has a file,
 * only while the blog look is on. The attachment, its alt text and the share image (built
 * from the attachment by the SEO plugin, not from this HTML) are untouched.
 */

if (!defined('ABSPATH')) exit;

function alt_blog_covers_2027_flag_on() {
    return defined('WP_CONTENT_DIR') && file_exists(WP_CONTENT_DIR . '/uploads/alt-covers/enabled');
}

/** Same reason as the look switch: a page-cache hit skips PHP, so flush once when the flag flips. */
function alt_blog_covers_2027_flush_on_flip() {
    $now = alt_blog_covers_2027_flag_on() ? '1' : '0';
    if (get_option('alt_blog_covers_flag_seen', '0') === $now) return;
    update_option('alt_blog_covers_flag_seen', $now, false);
    if (function_exists('wp_cache_clear_cache')) wp_cache_clear_cache();   // WP Super Cache
    if (function_exists('w3tc_flush_all')) w3tc_flush_all();
    if (has_action('litespeed_purge_all')) do_action('litespeed_purge_all');
    if (function_exists('wp_cache_flush')) wp_cache_flush();
}
add_action('init', 'alt_blog_covers_2027_flush_on_flip', 20);

function alt_blog_covers_2027_swap($html, $post_id) {
    if (!is_string($html) || $html === '' || is_admin() || is_feed()) return $html;
    if (!function_exists('alt_blog_look_2027_on') || !alt_blog_look_2027_on()) return $html;
    if (!alt_blog_covers_2027_flag_on()) return $html;
    $id = (int) $post_id;
    if ($id <= 0 || !defined('WP_CONTENT_DIR')) return $html;
    $file = WP_CONTENT_DIR . '/uploads/alt-covers/' . $id . '.png';
    if (!file_exists($file)) return $html;
    $url = content_url('/uploads/alt-covers/' . $id . '.png') . '?v=' . (int) @filemtime($file);
    $html = preg_replace('/\s(?:srcset|sizes)="[^"]*"/i', '', $html);
    $html = preg_replace('/(\ssrc=")[^"]*(")/i', '${1}' . esc_url($url) . '${2}', $html, 1);
    return preg_replace('/\swidth="\d+"\sheight="\d+"/i', ' width="1200" height="675"', $html, 1);
}
add_filter('post_thumbnail_html', 'alt_blog_covers_2027_swap', 20, 2);
