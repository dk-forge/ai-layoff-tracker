<?php
/**
 * THE "CHECK YOUR RESUME" BOX AT THE END OF A BLOG ARTICLE.
 *
 * Owner request 2026-12-26 (Dk, "build them, move to production"): visitors who
 * read a job-hunting article should meet one clear next step at the end of it,
 * for every published and every scheduled article, without editing each post.
 * The box is added by the_content, so a scheduled article carries it from its
 * first minute and no post body changes.
 *
 * WHAT WAS THERE BEFORE (checked 2026-12-26 on the live blog, 752 published
 * posts): the header button, the phone sticky bar (alt-atr-bar), and a bare
 * "Check my match score" button inside the body of 130 posts. 622 posts had no
 * link to the product in their body. This is therefore the first box at the end
 * of the article, not a second one.
 *
 * ONE CALL TO ACTION NEAR THE END. A post that already links /resume-score in the
 * last 30% of its body keeps its own button and gets no box: two buttons in
 * the same screen is the pattern the sibling file subscribe-placements.php
 * calls spam.
 *
 * Destination: /resume-score, the free match check. It is public (HTTP 200
 * for a visitor with no account and no code) and deterministic, no model call,
 * so "free" is true. No time is promised and nothing else is claimed.
 *
 * Tags follow the existing blog convention (utm_source, utm_medium and
 * utm_campaign all `blog-<post-slug>`) with utm_content=post_end_box, so the
 * weekly report separates this box from the in-body button (post_cta).
 *
 * Roo is our own art, served by the app at /brand/roo-point.png. The image is
 * decorative (alt=""), the link text carries the meaning.
 */
if (!defined('ABSPATH')) exit;

function alt_blog_app_cta_slug($slug) {
    $s = trim(preg_replace('/[^a-z0-9]+/', '-', strtolower((string) $slug)), '-');
    return substr($s, 0, 80);
}

function alt_blog_app_cta_url($slug) {
    $tag = 'blog-' . alt_blog_app_cta_slug($slug);
    return add_query_arg(array(
        'utm_source'   => $tag,
        'utm_medium'   => $tag,
        'utm_campaign' => $tag,
        'utm_content'  => 'post_end_box',
    ), rtrim(alt_resume_cta_base(), '/') . '/resume-score');
}

function alt_blog_app_cta_html($slug) {
    $base = rtrim(alt_resume_cta_base(), '/');
    return '<aside class="alt-blog-app-cta" aria-labelledby="alt-blog-app-cta-title" data-alt="blog-app-cta">'
        . '<img class="alt-blog-app-cta__roo" src="' . esc_url($base . '/brand/roo-point.png') . '" alt="" width="64" height="64" loading="lazy" decoding="async">'
        . '<div class="alt-blog-app-cta__text">'
        . '<div class="alt-blog-app-cta__title" id="alt-blog-app-cta-title">Check your resume against a real job ad, free</div>'
        . '<div class="alt-blog-app-cta__sub">Add your resume and a job description to see an estimated match score and which requirements your resume covers.</div>'
        . '</div>'
        . '<a class="alt-blog-app-cta__button" href="' . esc_url(alt_blog_app_cta_url($slug)) . '" rel="noopener nofollow">Check my match score</a>'
        . '</aside>';
}

/** True when the body already links the free match check in its last 30%. */
function alt_blog_app_cta_body_has_button($content) {
    $content = (string) $content;
    $n = strlen($content);
    if ($n === 0) return false;
    $cut = (int) floor($n * 0.7);
    return preg_match('#resume-score\?#', substr($content, $cut)) === 1;
}

/**
 * Job-hunting categories only (owner request 2026-12-26). The layoff and
 * unemployment data articles are posts in `career-growth` alone and already carry
 * the tracker's own "Laid off?" line, so they get no box. A post in any listed
 * category qualifies, even when it is also in career-growth.
 */
function alt_blog_app_cta_categories() {
    return (array) apply_filters('alt_blog_app_cta_categories', array(
        'job-search', 'resume-writing', 'interview-prep', 'salary-negotiation',
        'cover-letters', 'guides', 'students',
    ));
}

function alt_blog_app_cta_append($content) {
    static $placed = false;
    if ($placed) return $content;
    if (is_admin() || is_feed() || is_embed()) return $content;
    if (doing_filter('get_the_excerpt')) return $content;
    if (!is_singular('post')) return $content;
    if (!in_the_loop() || !is_main_query()) return $content;
    if (!function_exists('alt_resume_cta_base')) return $content;
    if (!apply_filters('alt_blog_app_cta_enabled', true)) return $content;
    if (!has_category(alt_blog_app_cta_categories(), get_the_ID())) return $content;
    if (strpos((string) $content, 'data-alt="blog-app-cta"') !== false) return $content;
    if (alt_blog_app_cta_body_has_button($content)) return $content;
    $slug = (string) get_post_field('post_name', get_the_ID());
    if ($slug === '') return $content;
    $placed = true;
    return $content . alt_blog_app_cta_html($slug);
}
// Priority 23, BEFORE the applause control (24) and the digest signup (25): the
// "own button in the last 30%" check must measure the article alone. Run after
// them, the signup's inline stylesheet (about 14 KB) pushes a button that really
// is at the end of a short article out of the searched suffix and the reader
// gets two calls to action (Codex review of this file, 2026-12-26).
add_filter('the_content', 'alt_blog_app_cta_append', 23);

function alt_blog_app_cta_enqueue() {
    if (!is_singular('post')) return;
    $t = @filemtime(ALT_PLUGIN_DIR . 'assets/blog-app-cta.css');
    wp_enqueue_style('alt-blog-app-cta', ALT_PLUGIN_URL . 'assets/blog-app-cta.css',
                     array(), ALT_VERSION . ($t ? '.' . $t : ''));
}
add_action('wp_enqueue_scripts', 'alt_blog_app_cta_enqueue');
