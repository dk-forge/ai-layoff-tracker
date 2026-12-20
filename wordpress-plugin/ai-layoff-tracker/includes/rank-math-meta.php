<?php
/**
 * Read-back of the Rank Math fields on posts through the REST API.
 *
 * The article publisher fails closed unless it can read these four fields on a
 * draft. They are registered as post meta so core exposes them under `meta`, and
 * stripped from every response unless the caller can edit that post, so a
 * reader of a published post never sees the focus keyword or the score.
 *
 * Nothing in this file writes or computes a value. REST writes of the three text
 * fields stay open to users who can edit posts, sanitized as plain text so no
 * markup reaches the head. `rank_math_seo_score` is read-only over REST (nobody can
 * forge the score the publisher gate reads; a stored value is a canonical integer 0 to 100 or empty) and holds whatever Rank Math itself
 * saved through its own code, empty when it saved nothing.
 */
if (!defined('ABSPATH')) {
    exit;
}

function alt_rank_math_meta_keys() {
    return array('rank_math_focus_keyword', 'rank_math_title', 'rank_math_description', 'rank_math_seo_score');
}

function alt_sanitize_rank_math_score($value) {
    // Only a canonical integer 0 to 100 survives; anything else becomes empty, never a repaired number.
    $value = is_string($value) || is_int($value) ? (string) $value : '';
    return preg_match('/^(100|[1-9]?[0-9])$/D', $value) ? $value : '';
}

function alt_register_rank_math_meta() {
    foreach (alt_rank_math_meta_keys() as $key) {
        $is_score = ($key === 'rank_math_seo_score');
        register_post_meta('post', $key, array(
            'type'              => 'string',
            'single'            => true,
            'show_in_rest'      => true,
            'sanitize_callback' => $is_score ? 'alt_sanitize_rank_math_score' : 'sanitize_text_field',
            'auth_callback'     => function () use ($is_score) {
                return $is_score ? false : current_user_can('edit_posts');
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
