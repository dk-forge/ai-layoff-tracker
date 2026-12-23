<?php
/**
 * ONE LOGIN, ONE DASHBOARD (Dk 2026-12-23): when a person is signed in to the
 * Ask The Recruiter app, the blog header gains a "Dashboard" link (beside the
 * "Tailor my resume" button) that opens the app dashboard.
 *
 * The blog is served from the same origin as the app (asktherecruiter.com), so
 * the app's browser session (supabase-js stores it under a localStorage key
 * shaped sb-<project>-auth-token) is readable by assets/header-dashboard-link.js.
 * The page HTML is cached and identical for everyone, so this runs in the
 * browser and adds one link. It reads only whether an unexpired session EXISTS;
 * it never reads, sends or stores the token. No session, no change, no error.
 */
if (!defined('ABSPATH')) exit;

function alt_header_dashboard_link_enqueue() {
    if (is_admin()) return;
    wp_enqueue_script('alt-header-dashboard-link', ALT_PLUGIN_URL . 'assets/header-dashboard-link.js', array(), ALT_VERSION, true);
}
add_action('wp_enqueue_scripts', 'alt_header_dashboard_link_enqueue');
