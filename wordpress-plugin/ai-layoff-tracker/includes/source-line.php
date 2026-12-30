<?php
/**
 * The one source line a page carries for its own totals (owner decision
 * 2026-12-29, finish-line card): "Source: how we count", linked to the method
 * page. A figure taken from a single filing or article still links to that
 * source on its own; this line covers the totals the tracker computes itself.
 * The class `src-how` is what railway/finish_line.py looks for.
 */
if (!defined('ABSPATH')) exit;

function alt_source_line_html() {
    return '<p class="alt-src-how-line">Source: <a class="src-how" href="'
        . esc_url(home_url('/ai-layoff-tracker/methodology/'))
        . '">how we count</a></p>' . "\n";
}

function alt_source_line() {
    echo alt_source_line_html();
}
