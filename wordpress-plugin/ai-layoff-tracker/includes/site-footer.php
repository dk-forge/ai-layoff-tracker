<?php
/**
 * ONE SITE FOOTER FOR THE WHOLE /blog INSTALL (owner 2026-12-01).
 *
 * The blog, this tracker and the Talent Intelligence Tracker all print the
 * theme's `footer` template part (block_template_part('footer')), which was a
 * three-column stub (Product, Topics, Legal) that did not match the app at
 * asktherecruiter.com and had no way to collapse. This replaces what that one
 * template part renders, so the blog and BOTH trackers change together, and the
 * markup lives in version control instead of the Site Editor database.
 *
 * Same groups and order as the app footer (frontend/components/_VersionFooterLinks.tsx),
 * signed-out view (this WordPress cannot see the app session): Product, For you,
 * Your account, Free tools, Topics (the blog's own), Help, Company, then the
 * newsletter and TrustPilot, and one inline row of legal links at the bottom.
 * Every link is a plain absolute URL, so the footer works without JavaScript.
 *
 * COLLAPSE IS CSS ONLY. Under 768px each group is a 44px heading that opens and
 * closes its links (a visually hidden checkbox before the heading; assets/site-footer.css).
 * From 768px up the groups are always open. All links stay in the markup when
 * closed. No script: nothing for Autoptimize or the cookie plugin to reorder.
 *
 * NOT HERE ON PURPOSE: "Cookie preferences" (the app opens its own modal; this
 * install uses the Complianz banner and its own preferences link), and the job
 * sources (owner 2026-12-01: attribution lives on the privacy page).
 *
 * If the theme footer ever stops being a template-part block, this filter just
 * never matches and the theme's footer prints unchanged.
 */
if (!defined('ABSPATH')) exit;

/** [heading, [[label, url, extra attrs]...]] in display order. Pure data. */
function alt_site_footer_groups() {
    $app = 'https://asktherecruiter.com';
    $blog = $app . '/blog';
    $ext = 'target="_blank" rel="noopener noreferrer"';
    return array(
        'product' => array('Product', array(
            array('How it works', $app . '/how-it-works', ''),
            array('Resume tailor', $app . '/cv-tailor', ''),
            array('Resume types', $app . '/resume-types', ''),
            array('Compare', $app . '/compare', ''),
        )),
        'for-you' => array('For you', array(
            array('For job seekers', $app . '/for-job-seekers', ''),
            array('Jobs for you', $app . '/jobs', ''),
            array('For coaches', $app . '/for-coaches', ''),
            array('For schools', $app . '/for-schools', ''),
            array('For employers', $app . '/for-employers', ''),
            array('Recruitment services', $app . '/for-employers/recruitment', ''),
        )),
        'account' => array('Your account', array(
            array('Sign in', $app . '/?login=1', ''),
            array('Jobs for you', $app . '/jobs', ''),
        )),
        'free-tools' => array('Free tools', array(
            array('Free resume keyword scanner', $app . '/resume-scorer', ''),
            array('AI Layoff Tracker', $blog . '/ai-layoff-tracker/', ''),
            array('Talent Intelligence Tracker', $blog . '/talent-intelligence-tracker/', ''),
            array('Email Archive', $app . '/email-archive', ''),
        )),
        'topics' => array('Blog topics', array(
            array('All articles', $blog . '/', ''),
            array('Resume Writing', $blog . '/category/resume-writing/', ''),
            array('Cover Letters', $blog . '/category/cover-letters/', ''),
            array('Interview Prep', $blog . '/category/interview-prep/', ''),
            array('Job Search', $blog . '/category/job-search/', ''),
            array('Salary &amp; Negotiation', $blog . '/category/salary-negotiation/', ''),
            array('Career Growth', $blog . '/category/career-growth/', ''),
        )),
        'help' => array('Help', array(
            array('Help', $app . '/help', ''),
            array('Service status', $app . '/status', ''),
            array('Contact us', $app . '/contact', ''),
        )),
        'company' => array('Company', array(
            array('Why we&rsquo;re different', $app . '/why-different', ''),
            array('Your experience, not ours', $app . '/your-experience', ''),
            array('Trust Center', $app . '/trust', ''),
            array('Changelog', $app . '/changelog', ''),
            array('Community', 'https://community.asktherecruiter.com/', ''),
        )),
    );
}

/** Legal and shortcut links, one inline row. [label, url]. */
function alt_site_footer_legal() {
    $app = 'https://asktherecruiter.com';
    return array(
        array('Privacy', $app . '/privacy'),
        array('Terms', $app . '/terms'),
        array('Accessibility', $app . '/accessibility'),
        array('Contact', $app . '/contact'),
        array('DPA', $app . '/legal/dpa'),
        array('Organisation Terms', $app . '/legal/organisation-terms'),
        array('Sub-processors', $app . '/legal/subprocessors'),
        array('EU AI Act statement', $app . '/legal/ai-act'),
        array('LIA template', $app . '/legal/lia-template'),
    );
}

/** The footer's inner HTML (no wrapper element: the template part block supplies it). */
function alt_site_footer_html() {
    $groups = '';
    foreach (alt_site_footer_groups() as $slug => $g) {
        $id = 'atr-ft-' . $slug;
        $links = '';
        foreach ($g[1] as $l) {
            $links .= '<li><a class="atr-ft-link" href="' . esc_url($l[1]) . '"' . ($l[2] ? ' ' . $l[2] : '') . '>' . $l[0] . '</a></li>';
        }
        if ($slug === 'product') {
            // Store buttons: the only extension links (same as the app footer).
            $links .= '<li class="atr-ft-stores">'
                . '<a class="atr-ft-link" target="_blank" rel="noopener noreferrer" aria-label="Add to Chrome (opens the Chrome Web Store in a new tab)" href="https://chromewebstore.google.com/detail/asktherecruiter/ebegkiocdcleknbocdfddcchingapdhf">Add to Chrome</a>'
                . '<a class="atr-ft-link" target="_blank" rel="noopener noreferrer" aria-label="Add to Firefox (opens Firefox Add-ons in a new tab)" href="https://addons.mozilla.org/addon/asktherecruiter/">Add to Firefox</a></li>';
        }
        $groups .= '<div class="atr-ft-group" data-group="' . esc_attr($slug) . '">'
            . '<input type="checkbox" class="atr-ft-toggle" id="' . esc_attr($id) . '">'
            . '<label class="atr-ft-head" for="' . esc_attr($id) . '"><span>' . $g[0] . '</span><span class="atr-ft-chev" aria-hidden="true">&#9662;</span></label>'
            . '<ul class="atr-ft-panel">' . $links . '</ul></div>';
    }
    $legal = '';
    foreach (alt_site_footer_legal() as $l) {
        $legal .= '<li><a class="atr-ft-link" href="' . esc_url($l[1]) . '">' . $l[0] . '</a></li>';
    }
    $news = esc_url(home_url('/ai-layoff-tracker/?utm_source=blog&utm_medium=footer&utm_campaign=newsletter') . '#alt-digest');
    return '<div class="atr-ft-inner" data-testid="atr-site-footer">'
        . '<div class="atr-ft-main"><nav class="atr-ft-cols" aria-label="Footer">' . $groups . '</nav>'
        . '<div class="atr-ft-side" id="atr-newsletter"><h2 class="atr-ft-side-h">Newsletter</h2>'
        . '<p>Choose layoffs, hiring or blog emails. Unsubscribe anytime.</p>'
        . '<p><a class="atr-ft-cta" href="' . $news . '">Subscribe</a></p>'
        . '<p><a class="atr-ft-link" target="_blank" rel="noopener noreferrer" href="https://www.trustpilot.com/review/asktherecruiter.com">Leave a &#9733; TrustPilot Review</a></p></div></div>'
        . '<div class="atr-ft-bottom"><span class="atr-ft-brand">Ask The Recruiter</span>'
        . '<nav aria-label="Legal"><ul class="atr-ft-legal">' . $legal . '</ul></nav>'
        . '<span class="atr-ft-copy">&copy; ' . esc_html(gmdate('Y')) . ' Ask The Recruiter</span></div></div>';
}

/**
 * Swap the inside of the footer template part, keep the wrapper tag the block
 * rendered. Defensive: anything unexpected returns the original untouched.
 */
function alt_site_footer_filter($content, $block) {
    if (!is_string($content) || !is_array($block)) return $content;
    if (($block['blockName'] ?? '') !== 'core/template-part') return $content;
    if (($block['attrs']['slug'] ?? '') !== 'footer') return $content;
    if (!preg_match('/^(\s*<([a-z0-9]+)\b[^>]*>)(.*)(<\/\2>\s*)$/s', $content, $m)) return $content;
    return $m[1] . alt_site_footer_html() . $m[4];
}
add_filter('render_block', 'alt_site_footer_filter', 10, 2);

function alt_site_footer_enqueue() {
    if (is_admin()) return;
    wp_enqueue_style('alt-site-footer', ALT_PLUGIN_URL . 'assets/site-footer.css', array(), ALT_VERSION);
    // Folds the optional "Make it local" choices; the footer works without it.
    wp_enqueue_script('alt-site-footer', ALT_PLUGIN_URL . 'assets/site-footer.js', array(), ALT_VERSION, true);
}
add_action('wp_enqueue_scripts', 'alt_site_footer_enqueue', 30);
