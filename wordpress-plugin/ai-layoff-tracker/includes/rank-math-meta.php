<?php
/**
 * Read-back of the Rank Math fields on posts through the REST API.
 *
 * The article publisher fails closed unless it can read these four fields on a
 * draft. They are registered as post meta so core exposes them under `meta`, and
 * stripped from every response unless the caller can edit that post, so a
 * reader of a published post never sees the focus keyword or the score.
 *
 * Nothing here writes or computes a value. `rank_math_seo_score` holds whatever
 * Rank Math itself saved, and stays empty when it saved nothing.
 */
if (!defined('ABSPATH')) {
    exit;
}

function alt_rank_math_meta_keys() {
    return array('rank_math_focus_keyword', 'rank_math_title', 'rank_math_description', 'rank_math_seo_score');
}

function alt_register_rank_math_meta() {
    foreach (alt_rank_math_meta_keys() as $key) {
        register_post_meta('post', $key, array(
            'type'          => 'string',
            'single'        => true,
            'show_in_rest'  => true,
            'auth_callback' => function () {
                return current_user_can('edit_posts');
            },
        ));
    }
}
add_action('init', 'alt_register_rank_math_meta');

function alt_hide_rank_math_meta_from_readers($response, $post) {
    if (!is_object($response) || !isset($response->data['meta']) || !is_array($response->data['meta'])) {
        return $response;
    }
    if (current_user_can('edit_post', $post->ID)) {
        return $response;
    }
    foreach (alt_rank_math_meta_keys() as $key) {
        unset($response->data['meta'][$key]);
    }
    return $response;
}
add_filter('rest_prepare_post', 'alt_hide_rank_math_meta_from_readers', 99, 2);
