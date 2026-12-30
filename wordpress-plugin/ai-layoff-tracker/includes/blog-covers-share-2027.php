<?php
/**
 * Share image for posts that have a new-look cover (owner direction 2026-12-30).
 *
 * The picture people see when a link to the article is shared (og:image and twitter:image, written by
 * Rank Math) follows the new cover: wp-content/uploads/alt-covers/<post id>.png, 1200x675, title baked in.
 * It is switched by the SAME flag file as the covers (alt-covers/enabled), so the workflow "Blog covers"
 * action=disable brings the old share image back with the old covers. Only a single post with a file is
 * touched, and only while the blog look is on (like the covers); the attachment, the structured data (JSON-LD) and every other page are not.
 * Social networks keep their own copy of a shared link's picture, so already-shared links update only
 * when the network re-reads the page.
 */

if (!defined('ABSPATH')) exit;

/** The new cover URL for the current single post, or '' when the share image must stay as it is. */
function alt_blog_covers_share_2027_url() {
    if (is_admin() || is_feed() || !is_singular('post')) return '';
    if (!function_exists('alt_blog_look_2027_on') || !alt_blog_look_2027_on()) return '';   // follows the displayed cover through both rollback paths
    if (!function_exists('alt_blog_covers_2027_flag_on') || !alt_blog_covers_2027_flag_on()) return '';
    $id = (int) get_queried_object_id();
    if ($id <= 0 || !defined('WP_CONTENT_DIR')) return '';
    $file = WP_CONTENT_DIR . '/uploads/alt-covers/' . $id . '.png';
    if (!file_exists($file)) return '';
    return content_url('/uploads/alt-covers/' . $id . '.png') . '?v=' . (int) @filemtime($file);
}

function alt_blog_covers_share_2027_image($url) {
    $new = alt_blog_covers_share_2027_url();
    return $new !== '' ? $new : $url;
}
function alt_blog_covers_share_2027_value($fixed) {
    return function ($value) use ($fixed) {
        return alt_blog_covers_share_2027_url() !== '' ? $fixed : $value;
    };
}
foreach (array('facebook', 'twitter') as $alt_net) {
    add_filter('rank_math/opengraph/' . $alt_net . '/image', 'alt_blog_covers_share_2027_image', 20);
}
add_filter('rank_math/opengraph/facebook/og_image_secure_url', 'alt_blog_covers_share_2027_image', 20);
add_filter('rank_math/opengraph/facebook/og_image_width', alt_blog_covers_share_2027_value('1200'), 20);
add_filter('rank_math/opengraph/facebook/og_image_height', alt_blog_covers_share_2027_value('675'), 20);
add_filter('rank_math/opengraph/facebook/og_image_type', alt_blog_covers_share_2027_value('image/png'), 20);
add_filter('rank_math/opengraph/twitter/twitter_image', 'alt_blog_covers_share_2027_image', 20);
