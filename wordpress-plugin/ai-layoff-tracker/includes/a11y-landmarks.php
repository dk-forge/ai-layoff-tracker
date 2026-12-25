<?php
/**
 * Accessibility fixes for the shared block theme (WCAG 2.2: 1.3.1, 2.1.1, 4.1.2).
 *
 * The header template part renders <header class="wp-block-template-part">
 * around a core/group that is ALSO a <header class="atr-header">: two banner
 * landmarks, one inside the other (axe: landmark-banner-is-top-level,
 * landmark-no-duplicate-banner, landmark-unique). The theme is edited in
 * wp-admin, so the plugin fixes the rendered block: the inner group becomes a
 * <div>, the template part stays the one banner.
 *
 * Tables in posts scroll sideways on a phone; a scroll box with no focusable
 * child cannot be scrolled by keyboard (axe: scrollable-region-focusable). The
 * figure gets tabindex, a region role and a name.
 */
if (!defined('ABSPATH')) {
    exit;
}

function alt_a11y_fix_block($html, $block) {
    if (!is_string($html) || $html === '' || !is_array($block)) {
        return $html;
    }
    $name = isset($block['blockName']) ? $block['blockName'] : '';
    if ($name === 'core/group' && strpos($html, '<header class="wp-block-group atr-header') === 0) {
        $html = '<div' . substr($html, strlen('<header'));
        $end = strrpos($html, '</header>');
        if ($end !== false) {
            $html = substr_replace($html, '</div>', $end, strlen('</header>'));
        }
    } elseif ($name === 'core/table' && strpos($html, '<figure class="wp-block-table') === 0
        && strpos($html, 'tabindex=') === false) {
        $html = '<figure tabindex="0" role="region" aria-label="Table, scrolls sideways"'
            . substr($html, strlen('<figure'));
    }
    return $html;
}
add_filter('render_block', 'alt_a11y_fix_block', 20, 2);
