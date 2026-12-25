<?php
/**
 * Accessibility fixes for the shared block theme (WCAG 2.2: 1.3.1, 2.1.1, 4.1.2).
 *
 * The header template part renders <header class="wp-block-template-part">
 * around a group that is ALSO a <header class="atr-header">: two banner
 * landmarks, one inside the other (axe: landmark-banner-is-top-level,
 * landmark-no-duplicate-banner, landmark-unique). The inner header gets
 * role=none (the tag stays: live CSS targets header.atr-header), so the
 * template part is the one banner.
 *
 * Matching is on the rendered HTML, not on a block name: the live header and
 * the posts' tables are not necessarily core/group and core/table blocks (post
 * HTML written through the REST API carries no block comments), and the first
 * version of this file matched on block names and changed nothing live.
 *
 * Tables in posts scroll sideways on a phone; a scroll box with no focusable
 * child cannot be scrolled by keyboard (axe: scrollable-region-focusable). The
 * figure gets tabindex=0. No role: a region per table would share one name.
 */
if (!defined('ABSPATH')) {
    exit;
}

function alt_a11y_fix_html($html) {
    if (!is_string($html) || $html === '') {
        return $html;
    }
    $needle = '<header class="wp-block-group atr-header';
    $at = strpos($html, $needle);
    if ($at !== false) {
        $html = substr_replace($html, '<header role="none" class="wp-block-group atr-header', $at, strlen($needle));
    }
    return $html;
}

function alt_a11y_fix_block($html, $block) {
    return alt_a11y_fix_html($html);
}
add_filter('render_block', 'alt_a11y_fix_block', 20, 2);

function alt_a11y_fix_tables($content) {
    if (!is_string($content) || strpos($content, '<figure class="wp-block-table') === false) {
        return $content;
    }
    return str_replace('<figure class="wp-block-table', '<figure tabindex="0" class="wp-block-table', $content);
}
add_filter('the_content', 'alt_a11y_fix_tables', 20);
