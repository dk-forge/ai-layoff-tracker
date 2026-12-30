<?php
/**
 * Plugin Name: AI Layoff Tracker
 * Description: Tracks verified AI-related and general layoffs from SEC filings and credible news sources.
 * Version:           2.20.567
 * Author: AskTheRecruiter
 */

if (!defined('ABSPATH')) exit;

define('ALT_VERSION', '2.20.567');
const ALT_HUB_CORRECTIONS_MAX = 25;
define('ALT_PLUGIN_DIR', plugin_dir_path(__FILE__));
define('ALT_PLUGIN_URL', plugin_dir_url(__FILE__));

// The build stamp (which BYTES rendered this page). GUARDED for the same reason
// the generated WARN partial below is: this file is NEW, so on the deploy that
// introduces it this main file can land BEFORE it does, and a hard require of a
// not-yet-uploaded file fatals the whole plugin on every request until it
// arrives (2.19.20). Its absence must degrade to "no stamp", which reads as
// UNKNOWN downstream, and never to a white screen.
$alt_build_stamp_file = ALT_PLUGIN_DIR . 'includes/build-stamp.php';
if (is_readable($alt_build_stamp_file)) {
    require_once $alt_build_stamp_file;
}
if (!function_exists('alt_build_stamp')) {
    function alt_build_stamp() { return ''; }
}
if (!function_exists('alt_build_stamp_comment')) {
    function alt_build_stamp_comment() { return ''; }
}

// Load includes
require_once ALT_PLUGIN_DIR . 'includes/cpt.php';
require_once ALT_PLUGIN_DIR . 'includes/postal-address.php';
require_once ALT_PLUGIN_DIR . 'includes/db.php';
// Posts-index canonical fix (2.20.301, front page 2.20.302). Guarded: FTPS uploads one file at a time.
if (file_exists(ALT_PLUGIN_DIR . 'includes/blog-canonical.php')) { require_once ALT_PLUGIN_DIR . 'includes/blog-canonical.php'; }
// A newly named include is intentional. The 2.20.179 deploy transferred
// includes/db.php and exposed the new version, but the host kept executing old
// cached bytecode for that long-lived file, so the restoration route stayed
// absent. A new pathname forces compilation. Guard it because FTPS uploads one
// file at a time and the entrypoint can land before this include.
$alt_restore_merged = ALT_PLUGIN_DIR . 'includes/restore-merged.php';
if (is_readable($alt_restore_merged)) {
    require_once $alt_restore_merged;
}
// Rank Math fields readable over REST for editors (2.20.453). NEW file, GUARDED for the FTPS race.
$alt_rank_math_meta = ALT_PLUGIN_DIR . 'includes/rank-math-meta.php';
if (is_readable($alt_rank_math_meta)) {
    require_once $alt_rank_math_meta;
}
// Press kit Dataset node (2.20.469). NEW file, GUARDED for the FTPS race.
$alt_press_dataset = ALT_PLUGIN_DIR . 'includes/press-dataset.php';
if (is_readable($alt_press_dataset)) {
    require_once $alt_press_dataset;
}
// Trust tiers (2.20.232): verified / reported / measured. Guarded like every
// new include; db.php calls into it only behind function_exists.
$alt_trust_tiers = ALT_PLUGIN_DIR . 'includes/trust-tiers.php';
if (is_readable($alt_trust_tiers)) {
    require_once $alt_trust_tiers;
}
// Reviewer-declared superset membership (2.20.205). GUARDED with is_readable
// like every new include: FTPS uploads one file at a time. db.php calls into it
// only behind function_exists, so a half-landed deploy reconciles as before.
$alt_declared_supersets = ALT_PLUGIN_DIR . 'includes/declared-supersets.php';
if (is_readable($alt_declared_supersets)) {
    require_once $alt_declared_supersets;
}
require_once ALT_PLUGIN_DIR . 'includes/api.php';
if (is_readable(ALT_PLUGIN_DIR . 'includes/public-rate-limits.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/public-rate-limits.php';
}
// "By location" table route (2.20.274). NEW file, GUARDED for the FTPS race:
// the page's table simply stays empty until it lands.
$alt_by_location = ALT_PLUGIN_DIR . 'includes/by-location.php';
if (is_readable($alt_by_location)) {
    require_once $alt_by_location;
}
// Visible breadcrumbs + their JSON-LD from one trail (2.20.237). NEW file,
// GUARDED for the FTP-deploy race; callers check function_exists.
if (is_readable(ALT_PLUGIN_DIR . 'includes/breadcrumbs.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/breadcrumbs.php';
}
require_once ALT_PLUGIN_DIR . 'includes/seo-sitemap-meta.php';
require_once ALT_PLUGIN_DIR . 'includes/seo-titles.php';
require_once ALT_PLUGIN_DIR . 'includes/company-directory.php';
// Honest per-company content dates (sitemap lastmod, Last updated, dateModified); new include, so guarded for the FTPS upload race.
if (is_readable(ALT_PLUGIN_DIR . 'includes/company-content-date.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/company-content-date.php';
}
// Honest per-month content dates for the report sitemap and report dateModified; new include, guarded for the FTPS upload race.
if (is_readable(ALT_PLUGIN_DIR . 'includes/report-content-date.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/report-content-date.php';
}
// Honest content dates for country, state and industry pages (facets sitemap, Last updated, dateModified); new include, guarded for the FTPS upload race.
if (is_readable(ALT_PLUGIN_DIR . 'includes/facet-content-date.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/facet-content-date.php';
}
// Context block on single entry pages (employer's other events, same sector and place, links up); new include, guarded for the FTPS upload race.
if (is_readable(ALT_PLUGIN_DIR . 'includes/entry-context.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/entry-context.php';
}
if (file_exists(ALT_PLUGIN_DIR . 'includes/company-faq.php')) { require_once ALT_PLUGIN_DIR . 'includes/company-faq.php'; }
// GLEIF LEI lookup; new include, so guarded for the FTPS upload race.
if (is_readable(ALT_PLUGIN_DIR . 'includes/company-lei.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/company-lei.php';
}
// Month-to-date block and free-dataset section on the hub; new include, guarded for the FTPS upload race.
if (is_readable(ALT_PLUGIN_DIR . 'includes/hub-data-blocks.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/hub-data-blocks.php';
}
require_once ALT_PLUGIN_DIR . 'includes/facet-pages.php';
require_once ALT_PLUGIN_DIR . 'includes/facet-combo-pages.php';
require_once ALT_PLUGIN_DIR . 'includes/page-freshness.php';
require_once ALT_PLUGIN_DIR . 'includes/report-seo.php';
require_once ALT_PLUGIN_DIR . 'includes/ai-year-page.php';
// Guard the new feed while FTPS is still uploading its files.
if (is_readable(ALT_PLUGIN_DIR . 'includes/daily-scorecard.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/daily-scorecard.php';
}
require_once ALT_PLUGIN_DIR . 'includes/report-article.php';
require_once ALT_PLUGIN_DIR . 'includes/shortcodes.php';
require_once ALT_PLUGIN_DIR . 'includes/export.php';
require_once ALT_PLUGIN_DIR . 'includes/rss.php';
require_once ALT_PLUGIN_DIR . 'includes/contact.php';
require_once ALT_PLUGIN_DIR . 'includes/htaccess.php';
// Subscriber email redesign helpers (2026-10-06). Guarded like every NEW
// include: an FTP deploy can land this file first, and every caller checks
// function_exists(), so a missing helper drops a line, never the plugin.
$alt_digest_extras = ALT_PLUGIN_DIR . 'includes/digest-extras.php';
if (is_readable($alt_digest_extras)) {
    require_once $alt_digest_extras;
}
// Subscriber email redesign stage 2 helpers (2026-10-06). Guarded like every
// NEW include; every caller checks function_exists().
$alt_digest_sections = ALT_PLUGIN_DIR . 'includes/digest-sections.php';
if (is_readable($alt_digest_sections)) {
    require_once $alt_digest_sections;
}
// Account emails (confirm, welcome) in the subscriber design (2.20.246).
// Guarded like every NEW include; every caller checks function_exists().
$alt_account_mail = ALT_PLUGIN_DIR . 'includes/account-mail.php';
if (is_readable($alt_account_mail)) {
    require_once $alt_account_mail;
}
require_once ALT_PLUGIN_DIR . 'includes/subscribe.php';
require_once ALT_PLUGIN_DIR . 'includes/digest-api.php';
require_once ALT_PLUGIN_DIR . 'includes/nav-submenu.php';
if (is_readable(ALT_PLUGIN_DIR . 'includes/a11y-landmarks.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/a11y-landmarks.php';
}
// The US jurisdiction registry page (/ai-layoff-tracker/us-warn-registry/).
// GUARDED with is_readable like every NEW include below: the deploy that
// introduces it can land this main file first, and a hard require of a file
// not yet uploaded fatals the whole plugin until it arrives (2.19.20).
$alt_us_registry = ALT_PLUGIN_DIR . 'includes/us-registry.php';
if (is_readable($alt_us_registry)) {
    require_once $alt_us_registry;
}
// Country coverage tiers for the country pages (data/country-coverage.json).
// GUARDED with is_readable like every NEW include below: the deploy that
// introduces it can land this main file first, and a hard require of a file
// not yet uploaded fatals the whole plugin until it arrives (2.19.20).
$alt_country_coverage = ALT_PLUGIN_DIR . 'includes/country-coverage.php';
if (is_readable($alt_country_coverage)) {
    require_once $alt_country_coverage;
}
// The public archive of every digest that goes out. GUARDED with is_readable
// for the same reason as the file below: this one is NEW, so the deploy that
// introduces it can land this main file first, and its absence must degrade to
// "there is no archive yet" rather than to a white screen. Both senders reach
// it through function_exists, so a half-landed deploy simply archives nothing.
$alt_digest_archive = ALT_PLUGIN_DIR . 'includes/digest-archive.php';
if (is_readable($alt_digest_archive)) {
    require_once $alt_digest_archive;
}
// NewsArticle markup with real publish/modified dates on each archived edition
// (owner ask 2026-09-29). Guarded like the archive above: a NEW file.
$alt_edition_schema = ALT_PLUGIN_DIR . 'includes/edition-schema.php';
if (is_readable($alt_edition_schema)) {
    require_once $alt_edition_schema;
}
// The public digest archive at /ai-layoff-tracker/digest/<date>/ (owner
// decision 2026-10-15). Guarded like the two above: a NEW file.
$alt_digest_public_archive = ALT_PLUGIN_DIR . 'includes/digest-public-archive.php';
if (is_readable($alt_digest_public_archive)) {
    require_once $alt_digest_public_archive;
}
// The employer browse index (/company-layoffs/ and its A-Z letter pages), which
// gives the 7,500 indexable company pages a path a reader and a crawler can
// both follow. GUARDED with is_readable for the reason spelled out below this
// block: this file is NEW, so the deploy that introduces it can land this main
// file first, and a hard require of a not-yet-uploaded include fatals the
// ENTIRE plugin on every request until it arrives (2.19.20). Its absence must
// degrade to "the browse index 404s and the company pages are as reachable as
// they were yesterday", never to a white screen. The templates that link to it
// call alt_company_index_url() behind function_exists for the same reason.
$alt_company_index = ALT_PLUGIN_DIR . 'includes/company-index.php';
if (is_readable($alt_company_index)) {
    require_once $alt_company_index;
}
// Reference data (2.20.223): official statistics stored as labelled macro
// context (/reference/<source>). NEW file, GUARDED with is_readable for the
// FTP-deploy race described above; nothing else calls into it.
if (is_readable(ALT_PLUGIN_DIR . 'includes/reference-data.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/reference-data.php';
}
// Labour-market context (2.20.225): [alt_labour_context] on the Sources page
// and the exact-match stat block on facet pages. NEW file, GUARDED the same
// way; callers check function_exists.
if (is_readable(ALT_PLUGIN_DIR . 'includes/labour-context.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/labour-context.php';
}
// FRED trend + Census QWI panels and the early-warning view (2.20.227), drawn
// inside [alt_labour_context]. NEW files, GUARDED; callers check function_exists.
foreach (array('labour-trends.php', 'early-warning.php') as $alt_lc_file) {
    if (is_readable(ALT_PLUGIN_DIR . 'includes/' . $alt_lc_file)) {
        require_once ALT_PLUGIN_DIR . 'includes/' . $alt_lc_file;
    }
}
// Dashboard monthly totals table (2.20.254, #446): server-rendered under
// [alt_dashboard]. NEW file, GUARDED; the template checks function_exists.
if (is_readable(ALT_PLUGIN_DIR . 'includes/dashboard-totals.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/dashboard-totals.php';
}
// Related link row on shortcode pages (2.20.255, #446 item 4). NEW file,
// GUARDED; alt_template() checks function_exists.
if (is_readable(ALT_PLUGIN_DIR . 'includes/related-links.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/related-links.php';
}
// Intro + FAQ + FAQPage JSON-LD on shortcode pages (2.20.256, #446 items 2
// and 3). NEW file, GUARDED; alt_template() checks function_exists.
if (is_readable(ALT_PLUGIN_DIR . 'includes/page-faq.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/page-faq.php';
}
// Public /corrections/ and /update-log/ pages (2.20.308). NEW file, GUARDED
// with is_readable for the FTP-deploy race; nothing else calls into it.
if (is_readable(ALT_PLUGIN_DIR . 'includes/public-logs.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/public-logs.php';
}
// AI exposure by job and city (2.20.231): [alt_ai_exposure] at the end of the
// Sources page. NEW file, GUARDED; callers check function_exists.
if (is_readable(ALT_PLUGIN_DIR . 'includes/ai-exposure.php')) {
    require_once ALT_PLUGIN_DIR . 'includes/ai-exposure.php';
}
// Growth modules (2.20.210): monthly report timing + press summary, the
// admin-only press list, the author box. NEW files, so GUARDED with
// is_readable for the FTP-deploy race described above; every caller checks
// function_exists. Runbook: docs/RUNBOOK_GROWTH.md.
foreach (array('monthly-report.php', 'press-list.php', 'author-box.php', 'follows.php', 'subscriber-prefs.php', 'state-warn.php', 'digest-open-roles.php', 'digest-near-you.php') as $alt_growth_file) {
    if (is_readable(ALT_PLUGIN_DIR . 'includes/' . $alt_growth_file)) {
        require_once ALT_PLUGIN_DIR . 'includes/' . $alt_growth_file;
    }
}
// Where the signup renders beyond the two tracker pages (blog posts, company
// profiles, the facet pages, entry permalinks). GUARDED with is_readable for
// the reason spelled out below: this file is NEW, so the deploy that
// introduces it can land this main file first. Its absence must degrade to
// "the signup is on the tracker pages only", which is exactly where it was
// yesterday, and never to a white screen. It declares no function anything
// else calls, so there is no stub accessor to leave behind.
$alt_subscribe_placements = ALT_PLUGIN_DIR . 'includes/subscribe-placements.php';
if (is_readable($alt_subscribe_placements)) {
    require_once $alt_subscribe_placements;
}
// The ATR sign-up line on the employer pages and the phone bar (owner
// 2026-11-17). GUARDED with is_readable: a NEW file can land after this one.
$alt_atr_cta = ALT_PLUGIN_DIR . 'includes/atr-signup-cta.php';
if (is_readable($alt_atr_cta)) {
    require_once $alt_atr_cta;
}
// The keyed, allowlisted whole-table read behind the weekly off-host backup.
// GUARDED with is_readable for the reason spelled out above: this file is NEW,
// so the deploy that introduces it can land this main file first, and a hard
// require of a not-yet-uploaded include fatals the ENTIRE plugin on every
// request until it arrives (2.19.20). Its absence must degrade to "this week's
// backup run gets a 404 and says so", which is a loud UNKNOWN in a job that
// runs weekly, and never to a white screen. It registers routes and declares
// no function any other include calls.
$alt_backup = ALT_PLUGIN_DIR . 'includes/backup.php';
if (is_readable($alt_backup)) {
    require_once $alt_backup;
}
// The ONE route that may read wp_alt_subscribers, and it can only ever emit
// ciphertext sealed to a public key the owner holds the private half of. It is
// the off-host copy of the consent records, which existed nowhere but this host
// until 2.20.174, and it is DISARMED until a recipient key is deployed.
// GUARDED with is_readable for the same reason as the file above: this file is
// NEW, so the deploy that introduces it can land this main file first, and a
// hard require of a not-yet-uploaded include fatals the ENTIRE plugin. Its
// absence must degrade to "those two routes 404", never to a white screen.
$alt_subscriber_backup = ALT_PLUGIN_DIR . 'includes/subscriber-backup.php';
if (is_readable($alt_subscriber_backup)) {
    require_once $alt_subscriber_backup;
}
// Listmonk contact mirror of confirmed digest subscribers (2026-12-03). GUARDED
// with is_readable like every new include; absent or unconfigured it is a
// silent no-op. The Brevo contact mirror was removed 2026-12-09 (owner: all
// sign-ups off Brevo).
$alt_ses_mail = ALT_PLUGIN_DIR . 'includes/ses-mail.php';
if (is_readable($alt_ses_mail)) {
    require_once $alt_ses_mail;
}
$alt_listmonk_sync = ALT_PLUGIN_DIR . 'includes/listmonk-sync.php';
if (is_readable($alt_listmonk_sync)) {
    require_once $alt_listmonk_sync;
}
// Read-only, keyed access to the Rank Math 404 log and redirect table, so the
// question "which links are dead and what is generating redirect traffic" can
// be measured from outside wp-admin instead of guessed. GUARDED with
// is_readable for the same reason as the file below: it is NEW, so the deploy
// that introduces it can land this main file first, and a hard require of a
// not-yet-uploaded include fatals the ENTIRE plugin on every request until it
// arrives (2.19.20). Its absence must degrade to "those two routes 404", never
// to a white screen. It registers itself on rest_api_init and declares no
// function anything else calls, so there is no stub accessor to leave here.
$alt_seo_diagnostics = ALT_PLUGIN_DIR . 'includes/seo-diagnostics.php';
if (is_readable($alt_seo_diagnostics)) {
    require_once $alt_seo_diagnostics;
}
// The blog's reading surface (single posts only). GUARDED with is_readable for
// the same reason build-stamp.php and the WARN partial are: this file is NEW,
// so on the deploy that introduces it this main file can land BEFORE it does,
// and a hard require of a not-yet-uploaded include fatals the ENTIRE plugin on
// every request until it arrives (2.19.20). Its absence must degrade to
// "articles keep the old type", never to a white screen. Nothing outside the
// file calls into it - it wires itself to wp_enqueue_scripts - so there is no
// stub accessor to declare here.
// Featured image shown twice on blog posts (2026-10-05): render-time strip of
// the in-content duplicate + keyed cleanup route. GUARDED with is_readable like
// every NEW include (the deploy can land this file first, 2.19.20).
$alt_blog_dup_images = ALT_PLUGIN_DIR . 'includes/blog-dup-images.php';
if (is_readable($alt_blog_dup_images)) {
    require_once $alt_blog_dup_images;
}
$alt_blog_typography = ALT_PLUGIN_DIR . 'includes/blog-typography.php';
if (is_readable($alt_blog_typography)) {
    require_once $alt_blog_typography;
}
// The site CSS rescued out of a plugin masquerading as Hello Dolly, which
// WordPress would overwrite on the next update to the real Hello Dolly, taking
// the blog card grid, the article typography and the mobile fixes with it. Same
// is_readable guard as the file above and for the same reason.
//
// LOAD ORDER IS LOAD-BEARING HERE. It attaches to `wp-block-library` at
// priority 99 exactly as the original did, because blog-reading.css above is
// enqueued at priority 20 as its own later sheet and OVERRIDES this. Print this
// any later and the two-column heading defect returns. See the file's own
// header and docs/LEGACY-hello-dolly-css.md.
$alt_blog_legacy_css = ALT_PLUGIN_DIR . 'includes/blog-legacy-css.php';
if (is_readable($alt_blog_legacy_css)) {
    require_once $alt_blog_legacy_css;
}
// The applause control on single blog posts. GUARDED with is_readable for the
// same reason as the two files above: this file is NEW, so the deploy that
// introduces it can land this main file first, and a hard require of a
// not-yet-uploaded include fatals the ENTIRE plugin on every request until it
// arrives (2.19.20). Its absence must degrade to "articles carry no applause
// control", which is where they were yesterday, and never to a white screen. It
// wires itself to the_content, rest_api_init and wp_enqueue_scripts, so nothing
// outside it calls in and there is no stub accessor to leave behind.
$alt_blog_claps = ALT_PLUGIN_DIR . 'includes/blog-claps.php';
if (is_readable($alt_blog_claps)) {
    require_once $alt_blog_claps;
}
// The "Check your resume" box at the end of every blog article (owner request
// 2026-12-26). GUARDED with is_readable like every NEW include (2.19.20): its
// absence means articles end without the box, which is where they were, never a
// white screen. It wires itself to the_content and wp_enqueue_scripts.
$alt_blog_app_cta = ALT_PLUGIN_DIR . 'includes/blog-app-cta.php';
if (is_readable($alt_blog_app_cta)) {
    require_once $alt_blog_app_cta;
}
// The layoff-to-resume click counter (todo#2983). GUARDED with is_readable like
// every NEW include (2.19.20): without it the resume line links straight to
// /resume-score, which is where it was before, never a white screen.
$alt_resume_click = ALT_PLUGIN_DIR . 'includes/resume-click.php';
if (is_readable($alt_resume_click)) {
    require_once $alt_resume_click;
}
// Roo, the floating feedback widget, on every /blog page (owner ruling
// 2026-10-21). GUARDED with is_readable like every NEW include: the deploy can
// land this main file first (2.19.20), and its absence must degrade to "no Roo
// on the blog", never to a white screen. It wires itself to wp_enqueue_scripts
// and wp_footer; nothing outside it calls in.
$alt_roo_feedback = ALT_PLUGIN_DIR . 'includes/roo-feedback.php';
if (is_readable($alt_roo_feedback)) {
    require_once $alt_roo_feedback;
}
// The header CTA's UTM source on tracker pages (todo#1881 item 2). GUARDED.
$alt_header_cta_utm = ALT_PLUGIN_DIR . 'includes/header-cta-utm.php';
if (is_readable($alt_header_cta_utm)) {
    require_once $alt_header_cta_utm;
}
// Signed-in app users see "Dashboard" in the blog header (Dk 2026-12-23). GUARDED.
$alt_header_dashboard = ALT_PLUGIN_DIR . 'includes/header-dashboard-link.php';
if (is_readable($alt_header_dashboard)) {
    require_once $alt_header_dashboard;
}
// One top bar for the whole site, off by default (Dk 2026-12-30). GUARDED.
$alt_site_bar = ALT_PLUGIN_DIR . 'includes/site-bar-2027.php';
if (is_readable($alt_site_bar)) {
    require_once $alt_site_bar;
}
// Links to the same company, country or sector in the hiring tracker
// (todo#1881 item 5). GUARDED.
$alt_cross_links = ALT_PLUGIN_DIR . 'includes/cross-links.php';
if (is_readable($alt_cross_links)) {
    require_once $alt_cross_links;
}
// A smaller cookie banner on phones (todo#1881 item 3). GUARDED.
$alt_cookie_compact = ALT_PLUGIN_DIR . 'includes/cookie-banner-compact.php';
if (is_readable($alt_cookie_compact)) {
    require_once $alt_cookie_compact;
}
// Shared site footer (blog + trackers), collapsible like the app footer. GUARDED.
$alt_site_footer = ALT_PLUGIN_DIR . 'includes/site-footer.php';
if (is_readable($alt_site_footer)) {
    require_once $alt_site_footer;
}
// The one "Source: how we count" line per page (finish-line rule). GUARDED.
$alt_source_line = ALT_PLUGIN_DIR . 'includes/source-line.php';
if (is_readable($alt_source_line)) {
    require_once $alt_source_line;
}
// 2027 look, OFF until the owner approves (option alt_look_2027, preview ?look=2027). GUARDED.
$alt_look_2027 = ALT_PLUGIN_DIR . 'includes/look-2027.php';
if (is_readable($alt_look_2027)) {
    require_once $alt_look_2027;
}
// 2027 look for the blog, ON by default, off with option alt_blog_look_2027 = 'off' (preview ?bloglook=2027). GUARDED.
$alt_blog_look_2027 = ALT_PLUGIN_DIR . 'includes/blog-look-2027.php';
if (is_readable($alt_blog_look_2027)) {
    require_once $alt_blog_look_2027;
}
// New-look blog covers: nothing changes until the workflow "Blog covers" enables them. GUARDED.
$alt_blog_covers_2027 = ALT_PLUGIN_DIR . 'includes/blog-covers-2027.php';
if (is_readable($alt_blog_covers_2027)) {
    require_once $alt_blog_covers_2027;
}
$alt_blog_covers_share_2027 = ALT_PLUGIN_DIR . 'includes/blog-covers-share-2027.php';
if (is_readable($alt_blog_covers_share_2027)) {
    require_once $alt_blog_covers_share_2027;
}
// Reach (audit 2026-11-10): RSS feed discovery, GA4 funnel events, share
// buttons. GUARDED like every new include; absent, the pages lose only these.
$alt_reach = ALT_PLUGIN_DIR . 'includes/reach.php';
if (is_readable($alt_reach)) {
    require_once $alt_reach;
}
// Generated map of official state WARN list pages (source: railway/sources/warn.py).
// GUARDED: FTP deploys upload files one at a time, so this main plugin file can
// land BEFORE the generated partial does (the mid-upload race the iron rules
// warn about). A hard `require` of a not-yet-uploaded file fatals the ENTIRE
// plugin on every request until the partial arrives (WP recovery-mode email,
// 2.19.20). Include it only if present, and always define the accessor as a
// stub fallback so no caller ever hits an undefined function — WARN rows simply
// omit the state-list link until the real map lands on the next request/deploy.
$alt_warn_urls_partial = ALT_PLUGIN_DIR . 'templates/partials/warn-state-urls.php';
if (is_readable($alt_warn_urls_partial)) {
    require_once $alt_warn_urls_partial;
}
if (!function_exists('alt_state_warn_list_url')) {
    function alt_state_warn_list_url($state) { return ''; }
}
if (!function_exists('alt_state_warn_urls')) {
    function alt_state_warn_urls() { return array(); }
}

/**
 * Schema.org Dataset markup so search + answer engines (Google AI Overviews,
 * ChatGPT, Perplexity) can cite the dataset WITH attribution. Shared by the
 * tracker, press and report pages.
 */
function alt_dataset_jsonld() {
    $now = gmdate('Y-m-d');
    $org = array('@type' => 'Organization', 'name' => 'AskTheRecruiter', 'url' => home_url('/'));
    $publisher = array('@type' => 'Organization', 'name' => 'Ask The Recruiter Research', 'url' => home_url('/'));
    // dateModified is the last real data write, never the render time
    // (2026-11-18: every page carried the build clock). No write recorded,
    // no date claimed: alt_data_date_modified() returns null and the key drops.
    return array_filter(array(
        'dateModified' => alt_data_date_modified(),
        '@context' => 'https://schema.org', '@type' => 'Dataset',
        'name' => 'AI Layoff Tracker', 'alternateName' => 'AskTheRecruiter AI Layoff Tracker',
        'description' => 'A continuously updated, source-linked database of documented job cuts worldwide, flagging cuts the tracker links to AI or automation. Sources include SEC filings, state WARN notices, employer statements and news reports. Some news links lead to Google News index records.',
        'url' => home_url('/ai-layoff-tracker/'),
        'keywords' => array('layoffs', 'AI layoffs', 'job cuts', 'tech layoffs', 'WARN notices', 'workforce reduction', 'AI job losses', 'layoff tracker', '2026 layoffs'),
        'license' => 'https://creativecommons.org/licenses/by/4.0/', 'isAccessibleForFree' => true,
        'creator' => $org, 'publisher' => $publisher,
        'isBasedOn' => array('@type' => 'WebPage', 'name' => 'AI Layoff Tracker sources',
                            'url' => home_url('/ai-layoff-tracker/sources/')),
        'temporalCoverage' => (function_exists('alt_live_numbers') ? alt_live_numbers()['start'] : '2015') . '-01-01/' . $now,
        'measurementTechnique' => 'The tracker checks SEC EDGAR filings, official state WARN notices and EU restructuring records. It also uses reporting from reviewed news outlets.',
        'variableMeasured' => array(
            array('@type' => 'PropertyValue', 'name' => 'Documented job cuts', 'description' => 'Layoffs with a filing, an employer statement, or a named source report behind each figure.'),
            array('@type' => 'PropertyValue', 'name' => 'AI-attributed job cuts', 'description' => 'The tracker classifies cuts in the strict count only when the employer cites AI or automation as a cause. A report may paraphrase the employer, so the wording is not necessarily a direct employer quote. A reporter’s own interpretation belongs only in the broad count.'),
            array('@type' => 'PropertyValue', 'name' => 'Announced job cuts', 'description' => 'Company plans at announcement stage, in a separate labeled tier.'),
        ),
        'distribution' => array(
            array('@type' => 'DataDownload', 'encodingFormat' => 'application/json', 'contentUrl' => rest_url('layoffs/v1/query')),
            array('@type' => 'DataDownload', 'encodingFormat' => 'text/csv', 'contentUrl' => admin_url('admin-post.php?action=alt_export_csv')),
        ),
    ), function ($v) { return $v !== null; });
}

/**
 * The date the DATA last changed (the last real write to the table, the same
 * alt_last_write the on-page "Last updated" label reads), as Y-m-d. Null when
 * no write was ever recorded: a dateModified we cannot evidence is omitted,
 * never replaced by the render clock.
 */
function alt_data_date_modified() {
    $ts = (int) get_option('alt_last_write', 0);
    return $ts > 0 ? gmdate('Y-m-d', $ts) : null;
}
/**
 * ONE server-rendered citation line, for the pages a citer actually lands on.
 *
 * WHY THIS EXISTS. The tracker's whole differentiator is that every number is
 * traceable, and until 2.20.97 the citation affordance did not survive being
 * read by a machine. Two defects, both measured on the live site:
 *
 * 1. The tracker page's own "Cite this tracker" box filled its access date from
 *    JavaScript (`#alt-cite-date`, layoffs.js). Fetched with a crawler UA the
 *    box read "AI Layoff Tracker, AskTheRecruiter.com. Accessed . Data from
 *    ...": a citation with no date. It also carried no URL at all, so anything
 *    that copied it produced a reference nobody can follow back to a row.
 * 2. The ~7,600 durable landing pages -- company, country, US state, city,
 *    industry -- carried no citation affordance whatsoever. They are the URLs a
 *    journalist reaches from a search for one employer or one state, they are
 *    fully server-rendered with their figures in prose, they already carry a
 *    correct Dataset node naming the licence, and a human reading one had no
 *    pasteable reference and no statement of the licence in words.
 *
 * So the line is built in PHP, on the server, with no JavaScript in the path.
 * Everything in it is literally true of the page it sits on: the page's own
 * title, its own canonical URL, the access date, and the CC BY 4.0 licence the
 * Dataset node on the same page already declares. Nothing is asserted that the
 * page does not contain.
 *
 * The access date is the SERVER's date. A citer in another timezone may be a
 * day off, which is why the tracker page still lets layoffs.js overwrite the
 * date with the reader's own: JS makes it more accurate for a human, and its
 * absence no longer makes it wrong for a crawler.
 */
function alt_cite_line($name, $url, $accessed = '') {
    if ($accessed === '') $accessed = wp_date('M j, Y');
    return sprintf(
        '%s. AI Layoff Tracker, AskTheRecruiter.com. Accessed %s. %s Licensed CC BY 4.0; every entry links to the filing, notice or report behind it.',
        $name, $accessed, $url
    );
}

/**
 * The block form, for the facet and company pages. `alt-cite-box` is the class
 * the tracker page's box already uses, so this inherits its layout and its
 * 375px behaviour rather than introducing a second look for the same thing.
 */
function alt_cite_box_html($name, $url) {
    return '<div class="alt-cite-box"><span class="alt-detail-h">Cite this page</span><code>'
        . esc_html(alt_cite_line($name, $url)) . '</code></div>';
}

/**
 * WHERE THE RESUME TOOL LIVES TODAY. One definition, on purpose.
 *
 * The tool is real and reachable, and it is NOT launched: asktherecruiter.com
 * still serves a "coming soon" landing page, and the working app answers on a
 * Railway hostname that belongs to a sandbox environment. That hostname is not
 * a promise. It can change the next time the environment is rebuilt, and the
 * company page block that links it renders on ~7,500 URLs.
 *
 * So the destination is a function rather than a literal in a template, and it
 * is filterable. Repointing it at the real domain on launch day is one edit
 * here, and because every page is server-rendered no stale link survives it.
 *
 * DO NOT describe this URL as a launched product anywhere in reader copy. What
 * is true today is that a first draft is free and the tool is still in testing,
 * and that is exactly what the copy says.
 */
function alt_next_step_tool_url() {
    return apply_filters('alt_next_step_tool_url', alt_resume_cta_url('company'));
}

/**
 * THE RESUME CALL TO ACTION: ONE BASE URL, TAGGED PER SURFACE.
 *
 * Owner decision 2026-09-24: a quiet "Laid off? Tailor your resume" link on the
 * report pages, company pages, digest footer and chart embeds, pointing at
 * asktherecruiter.com. The base is this constant, overridable by the
 * `alt_resume_cta_base` option; railway/digest_layout.py mirrors the literal for
 * the relay footer and tests/test_resume_cta.py fails on a difference.
 *
 * Every link carries utm_source/medium/campaign so the owner can tell which
 * surface sends people. A junk option value falls back to the default rather
 * than printing it into ~10,000 pages.
 */
define('ALT_RESUME_CTA_DEFAULT_BASE', 'https://asktherecruiter.com');

function alt_resume_cta_base() {
    $base = trim((string) get_option('alt_resume_cta_base', ALT_RESUME_CTA_DEFAULT_BASE));
    $ok = $base !== '' && preg_match('#^https?://[^/\s]+#i', $base)
        && wp_http_validate_url($base);
    return apply_filters('alt_resume_cta_base', $ok ? $base : ALT_RESUME_CTA_DEFAULT_BASE);
}

function alt_resume_cta_url($surface) {
    $surface = preg_replace('/[^a-z0-9_-]/', '', strtolower((string) $surface));
    return add_query_arg(array(
        'utm_source'   => 'ai-layoff-tracker',
        'utm_medium'   => 'referral',
        'utm_campaign' => $surface !== '' ? $surface : 'tracker',
    ), alt_resume_cta_base());
}

/**
 * The lines the block rotates through. NOT LAYOFF-ONLY (owner, 2026-09-24):
 * the readers who can use a resume tool include job seekers, career changers,
 * new graduates and people returning to work. Each is [lead, rest].
 */
function alt_resume_cta_lines() {
    return array(
        array('Changing jobs?', 'Tailor your resume to the role you want.'),
        array('Laid off?', 'Tailor your resume for the next role.'),
        array('Returning to work?', 'Tailor your resume to the job in front of you.'),
        array('New grad or student?', 'Tailor your first resume to the role.'),
    );
}

/**
 * The small block itself. A plain link in a bordered line, never a popup, a
 * modal, a timer or a script. nofollow for the reason test_next_step_block.py
 * gives: a data page must not pass ranking signal to a product it owns.
 *
 * The line is chosen by crc32(surface|seed), not at random: the page cache
 * would otherwise freeze one arbitrary variant per URL anyway, and a
 * deterministic pick lets a test see every variant. Callers pass the period,
 * slug or chart id as the seed so different pages show different lines.
 */
function alt_resume_cta_html($surface, $seed = '') {
    $lines = alt_resume_cta_lines();
    $pick = $lines[abs(crc32((string) $surface . '|' . (string) $seed)) % count($lines)];
    return '<aside class="alt-resume-cta" aria-label="Resume help">'
        . '<b>' . $pick[0] . '</b> ' . $pick[1] . ' '
        . '<a href="' . esc_url(alt_resume_cta_url($surface)) . '" target="_blank" rel="noopener nofollow">'
        . 'Try the Ask The Recruiter resume tool</a></aside>';
}

function alt_output_jsonld($blocks) {
    foreach ((array) $blocks as $b) {
        echo '<script type="application/ld+json">' . wp_json_encode($b, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG) . "</script>\n";
    }
}

/**
 * The US states with no usable public WARN register, and WHY. These stay dark on
 * the layoff map; we instead show their official BLS unemployment rate (a clearly
 * separate metric) so the map is complete and the gap is explained on click.
 */
function alt_no_register_states() {
    return array(
        'AR' => 'Arkansas treats WARN filings as confidential employer records under its FOIA exemption, so there is no public list to import.',
        'WY' => 'Wyoming tracks filings internally and does not host a public, centralized WARN register.',
        'NH' => 'New Hampshire handles WARN filings as internal business-compliance records, with no usable public feed.',
        'OK' => 'Oklahoma publishes WARN notices through a portal, but with no affected-employee counts, so they cannot become countable rows.',
    );
}

/**
 * Official monthly state unemployment rate (BLS LAUS, seasonally adjusted) for the
 * no-register states — a SEPARATE metric from our verified layoff counts, shown
 * only to give the dark states an authoritative number and a source link. One
 * keyless BLS request (6 series), cached ~2 weeks. Empty on failure (the map then
 * shows the reason + BLS link without a number).
 */
function alt_state_unemployment() {
    $cached = get_transient('alt_state_unemp');
    if (is_array($cached)) return $cached;
    // FIPS-coded BLS LAUS unemployment-rate series -> state code.
    $series = array(
        'LASST050000000000003' => 'AR', 'LASST560000000000003' => 'WY',
        'LASST330000000000003' => 'NH',
        'LASST400000000000003' => 'OK',
    );
    $y = (int) gmdate('Y');
    $resp = wp_remote_post('https://api.bls.gov/publicAPI/v1/timeseries/data/', array(
        'timeout' => 20,
        'headers' => array('Content-Type' => 'application/json'),
        'body' => wp_json_encode(array('seriesid' => array_keys($series),
            'startyear' => (string) ($y - 1), 'endyear' => (string) $y)),
    ));
    $out = array();
    if (!is_wp_error($resp)) {
        $data = json_decode(wp_remote_retrieve_body($resp), true);
        if (isset($data['Results']['series']) && is_array($data['Results']['series'])) {
            foreach ($data['Results']['series'] as $s) {
                $code = isset($series[$s['seriesID']]) ? $series[$s['seriesID']] : '';
                if (!$code || empty($s['data'][0])) continue;
                $latest = $s['data'][0]; // BLS returns most-recent first
                $out[$code] = array(
                    'rate'   => (float) $latest['value'],
                    'period' => trim(($latest['periodName'] ?? '') . ' ' . ($latest['year'] ?? '')),
                );
            }
        }
    }
    set_transient('alt_state_unemp', $out, 15 * DAY_IN_SECONDS);
    return $out;
}

/**
 * IndexNow: PUSH url changes to Bing (which powers ChatGPT search) + Yandex the
 * moment data lands, instead of waiting to be crawled. The tracker's figures
 * change every day, so a crawl-driven index is always behind what the page
 * actually says — this closes that gap and is the single most direct lever on
 * "get cited with current numbers".
 *
 * KEY HANDLING: the spec says "only you and the search engines should know the
 * key and your file key location", so it must NOT sit in this repo (it is
 * public). The plugin mints its own 32-hex key on first use and keeps it in the
 * DB; wp-config.php can override with ALT_INDEXNOW_KEY. Rotation is safe: drop
 * the alt_indexnow_key option and the next request mints a fresh one.
 *
 * SCOPE: a key hosted at /blog/<key>.txt may only submit URLs under /blog/
 * (protocol Option 2 — the key's directory bounds what it can claim). Every
 * tracker surface lives under /blog/, so that is exactly right here; a
 * root-level URL would need the file at the domain root, a separate app.
 */
function alt_indexnow_key() {
    if (defined('ALT_INDEXNOW_KEY') && ALT_INDEXNOW_KEY) return ALT_INDEXNOW_KEY;
    $k = get_option('alt_indexnow_key');
    if (!is_string($k) || !preg_match('/^[a-zA-Z0-9-]{8,128}$/', $k)) {
        $k = bin2hex(random_bytes(16));           // 32 hex chars, inside spec
        update_option('alt_indexnow_key', $k, false);
    }
    return $k;
}

function alt_indexnow_key_url() {
    return home_url('/' . alt_indexnow_key() . '.txt');
}

/** Serve the ownership key file (mirrors the llms.txt handler). */
function alt_serve_indexnow_key() {
    $uri = isset($_SERVER['REQUEST_URI']) ? (string) $_SERVER['REQUEST_URI'] : '';
    if (strpos($uri, '.txt') === false) return;   // cheap bail before any DB read
    $key = alt_indexnow_key();
    if (!preg_match('#/' . preg_quote($key, '#') . '\.txt/?($|\?)#', $uri)) return;
    header('Content-Type: text/plain; charset=utf-8');
    header('X-Robots-Tag: noindex');
    echo $key;
    exit;
}
add_action('init', 'alt_serve_indexnow_key', 0);

/** The public surfaces whose CONTENT changes when new layoffs land. */
function alt_indexnow_urls() {
    $t = home_url('/ai-layoff-tracker/');
    $urls = array($t, $t . 'press/', $t . 'sources/',
                  $t . 'ai-quotes/', $t . 'ai-tracker-health/', $t . 'us-warn-registry/');
    // The latest complete monthly reports (2.20.267): /report/2026-09/ was
    // unknown to Google two weeks after it closed. function_exists: FTP race.
    if (function_exists('alt_report_latest_months')) {
        $months = alt_sitemap_lastmod_by('month');
        foreach (alt_report_latest_months(2) as $r) {
            if (isset($months[basename($r[0])])) $urls[] = $r[0];
        }
    }
    return $urls;
}

/**
 * Submit to IndexNow, at most once per day. Throttled deliberately: the
 * protocol asks for submissions when content actually changes, and spraying
 * the same URLs repeatedly is the one way to get a domain ignored. Fire-and-
 * forget (non-blocking) so no visitor request ever waits on it.
 */
function alt_indexnow_ping($force = false) {
    if (!$force && get_transient('alt_indexnow_sent')) return false;
    set_transient('alt_indexnow_sent', 1, DAY_IN_SECONDS);
    alt_indexnow_submit_urls(alt_indexnow_urls(), 'alt_indexnow_last');
    alt_indexnow_submit_new_facet_urls();
    return true;
}

/**
 * The country / state / industry pages and the industry-in-place pages (about
 * 570 URLs) were only ever offered through the sitemaps. Bing sends most of
 * this site's search clicks, and Bing takes IndexNow pushes. Each such URL is
 * pushed ONCE (a stored hash set), at most 500 a day, so a new page is
 * announced the first day it exists and nothing is ever sprayed twice.
 */
function alt_indexnow_new_facet_batch($limit = 500) {
    $urls = array();
    if (function_exists('alt_facet_sitemap_entries')) {
        foreach (alt_facet_sitemap_entries() as $e) $urls[] = (string) $e['url'];
    }
    if (function_exists('alt_facet_combo_index')) {
        foreach (alt_facet_combo_index() as $c) $urls[] = (string) $c['url'];
    }
    $seen = get_option('alt_indexnow_facets_seen', array());
    if (!is_array($seen)) $seen = array();
    $batch = array();
    foreach (array_unique($urls) as $u) {
        if ($u === '' || strpos($u, home_url('/')) !== 0) continue;
        if (isset($seen[md5($u)])) continue;
        $batch[] = $u;
        if (count($batch) >= $limit) break;
    }
    return array($batch, $seen);
}

function alt_indexnow_submit_new_facet_urls() {
    list($batch, $seen) = alt_indexnow_new_facet_batch();
    if (!$batch) return 0;
    // A failed request leaves the URLs unseen, so the next daily ping retries them.
    if (!alt_indexnow_submit_urls($batch, 'alt_indexnow_last_facets', true)) return 0;
    foreach ($batch as $u) $seen[md5($u)] = 1;
    update_option('alt_indexnow_facets_seen', $seen, false);
    return count($batch);
}

/** One non-blocking IndexNow submission; outcome recorded in $log_option. */
function alt_indexnow_submit_urls(array $urls, $log_option, $wait = false) {
    $body = array(
        'host'        => wp_parse_url(home_url('/'), PHP_URL_HOST),
        'key'         => alt_indexnow_key(),
        'keyLocation' => alt_indexnow_key_url(),
        'urlList'     => array_values($urls),
    );
    $res = wp_remote_post('https://api.indexnow.org/IndexNow', array(
        'timeout'  => $wait ? 10 : 5,
        'blocking' => (bool) $wait,               // false: never block a page render
        'headers'  => array('Content-Type' => 'application/json; charset=utf-8'),
        'body'     => wp_json_encode($body),
    ));
    update_option($log_option, array(
        'at'    => time(),
        'urls'  => count($body['urlList']),
        'error' => is_wp_error($res) ? $res->get_error_message() : '',
        'http'  => is_wp_error($res) || !$wait ? 0 : (int) wp_remote_retrieve_response_code($res),
    ), false);
    if (is_wp_error($res)) return false;
    // Fire-and-forget callers cannot see a status. A waiting caller counts only 200/202 as accepted,
    // so a 403 (key not found at keyLocation) or 429 leaves its URLs for the next daily attempt.
    return $wait ? in_array((int) wp_remote_retrieve_response_code($res), array(200, 202), true) : true;
}

/**
 * A blog post's FIRST publish submits that one permalink (2.20.235). Updates
 * to an already-published post do not re-submit (the protocol asks for real
 * changes, not every save); password-protected posts are never submitted.
 */
function alt_indexnow_on_publish($new, $old, $post) {
    if ($new !== 'publish' || $old === 'publish') return;
    if (!$post || $post->post_type !== 'post' || $post->post_password !== '') return;
    $url = get_permalink($post);
    if (!$url || strpos($url, home_url('/')) !== 0) return;   // key scope is /blog/
    alt_indexnow_submit_urls(array($url), 'alt_indexnow_last_post');
}
add_action('transition_post_status', 'alt_indexnow_on_publish', 10, 3);

/** New data landed -> tell the engines (throttled to once a day). */
function alt_indexnow_on_write() { alt_indexnow_ping(); }
add_action('alt_data_written', 'alt_indexnow_on_write');

/**
 * Serve /blog/llms.txt — a plain-text map of the dataset + API for LLMs (an
 * emerging convention). The site root's robots.txt already invites AI input.
 */
/**
 * The llms.txt body (an emerging convention: a plain-text map of the dataset +
 * API for answer engines). Built here so both the file writer and the request
 * handler emit exactly the same text.
 */
function alt_llms_txt_content() {
    $tk = home_url('/ai-layoff-tracker/');
    $out = '';
    $out .= "# AI Layoff Tracker (AskTheRecruiter.com)\n\n";
    $out .= "> A continuously updated, source-linked database of documented job cuts worldwide, flagging cuts the tracker links to AI or automation. Sources include SEC filings, state WARN notices, employer statements and news reports. Some news links lead to Google News index records. License: CC BY 4.0. Attribute to \"the AI Layoff Tracker by AskTheRecruiter.com\".\n\n";
    $out .= "## Key pages\n";
    $out .= "- Live tracker: $tk\n";
    $out .= "- Monthly / quarterly / yearly reports: {$tk}report/\n";
    $out .= "- Data sources & methodology: {$tk}sources/\n";
    $out .= "- Press kit with ready-to-cite figures: {$tk}press/\n\n";
    $out .= "## Public API (same data, live)\n";
    $out .= "- Query rows: " . rest_url('layoffs/v1/query') . " (params: years, quarters, months, industry, country, state, sources, reasons, roles, company, from, to, ai, ai_broad)\n";
    $out .= "- Aggregates & totals: " . rest_url('layoffs/v1/aggregate') . "\n\n";
    $out .= "## Metric definitions\n";
    $out .= "- Verified: a filing or named report is behind each figure (the headline number).\n";
    $out .= "- AI-attributed (strict): The tracker classifies cuts in the strict count only when the employer cites AI or automation as a cause. A report may paraphrase the employer, so the wording is not necessarily a direct employer quote. A reporter’s own interpretation belongs only in the broad count.\n";
    $out .= "- AI-linked (broad): includes the strict count and cuts that news reports link to AI without employer attribution.\n";
    $out .= "- Announced: company plans at announcement stage, in a separate labeled tier, never mixed into documented cuts.\n\n";
    $out .= "## How to cite\n";
    $out .= "\"According to the AI Layoff Tracker by AskTheRecruiter.com.\" Figures are live and change as new sources are verified.\n";
    return $out;
}

/**
 * ONE llms.txt for asktherecruiter.com (owner request 2026-11-02): the app
 * builds it (product, guides, free tools and the tracker sections above,
 * verbatim) and serves it at /.well-known/llms.txt. /blog/llms.txt publishes
 * that same text so both URLs match. That path is used because Cloudflare
 * still 301s the apex /llms.txt to /blog/llms.txt, which would loop.
 * Redirects are not followed; anything that is not a 200 plain-text llms.txt
 * carrying the tracker summary falls back to alt_llms_txt_content().
 */
define('ALT_LLMS_SOURCE_URL', 'https://asktherecruiter.com/.well-known/llms.txt');

/** Pure check: is $body a usable site llms.txt? */
function alt_llms_remote_ok($code, $body) {
    if ((int) $code !== 200 || !is_string($body)) return false;
    if (strlen($body) < 200 || strlen($body) > 200000) return false;
    if (strpos($body, "# ") !== 0) return false;
    return strpos($body, 'AI Layoff Tracker by AskTheRecruiter.com') !== false;
}

/** The text /blog/llms.txt publishes: the app's file, else our own. */
function alt_llms_txt_published() {
    $r = wp_remote_get(ALT_LLMS_SOURCE_URL, array('timeout' => 10, 'redirection' => 0));
    if (!is_wp_error($r) && alt_llms_remote_ok(wp_remote_retrieve_response_code($r), wp_remote_retrieve_body($r))) {
        return wp_remote_retrieve_body($r);
    }
    return alt_llms_txt_content();
}

/** Hourly: rewrite llms.txt on disk when the app's text changed. */
function alt_llms_sync() {
    $content = alt_llms_txt_published();
    $path = trailingslashit(ABSPATH) . 'llms.txt';
    if (@file_get_contents($path) === $content) return;
    $wrote = @file_put_contents($path, $content);
    update_option('alt_llms_sync', ($wrote === false ? 'failed ' : 'ok ') . gmdate('c'), false);
}
add_action('alt_llms_sync_cron', 'alt_llms_sync');
function alt_llms_schedule() {
    if (!wp_next_scheduled('alt_llms_sync_cron')) wp_schedule_event(time() + 120, 'hourly', 'alt_llms_sync_cron');
}
add_action('init', 'alt_llms_schedule', 20);

/**
 * Answer .../llms.txt requests that reach PHP. On this host a .txt FILE that
 * exists on disk is served by Apache (the site-wide /blog/llms.txt, written by
 * alt_write_static_files() below), but a .txt path with no file DOES reach
 * WordPress: measured 2026-11-18, /blog/ai-layoff-tracker/llms.txt answered
 * with this handler's X-Robots-Tag. The tracker's own file depends on this
 * handler; never write it to disk (a real ai-layoff-tracker/ directory would
 * stop WordPress routing the hub). Guard: railway/tests/test_llms_tracker.py.
 */
function alt_serve_llms_txt() {
    $uri = isset($_SERVER['REQUEST_URI']) ? (string) $_SERVER['REQUEST_URI'] : '';
    $path = rtrim((string) parse_url($uri, PHP_URL_PATH), '/');
    $file = basename($path);
    $full = $file === 'llms-full.txt';
    if (!$full && $file !== 'llms.txt') return;
    // Only the short map has a site-wide fallback.
    if ($full && !alt_llms_is_tracker_request($uri)) return;
    header('Content-Type: text/plain; charset=utf-8');
    header('X-Robots-Tag: noindex');
    if (alt_llms_is_tracker_request($uri)) {
        $ps = get_transient(alt_figure_cache_key('press_statements'));
        if (!is_array($ps)) $ps = get_option('alt_llms_press_figures');  // last good, still dated
        echo alt_tracker_llms_txt_content($ps);
        if ($full) {
            echo "\n## Checking a figure\n";
            echo "Cite the reporting period and whether the count uses filing or effective dates. "
               . "Keep announced plans separate from documented job cuts.\n";
            echo "Corrections: " . home_url('/ai-layoff-tracker/corrections/') . "\n";
        }
        exit;
    }
    echo alt_llms_txt_published();
    exit;
}

/** PURE. Is this request the tracker's own llms.txt (not the site-wide one)? */
function alt_llms_is_tracker_request($uri) {
    $path = rtrim((string) parse_url((string) $uri, PHP_URL_PATH), '/');
    $base = (string) parse_url(home_url('/ai-layoff-tracker/'), PHP_URL_PATH);
    return $path === $base . 'llms.txt' || $path === $base . 'llms-full.txt';
}

/**
 * /blog/ai-layoff-tracker/llms.txt (dk-forge/todo#1853, AI search): the
 * tracker map plus quotable sentences, each with its "as of" date and the page
 * that shows the same figure. The figures are the press page's own cached
 * bundle ($alt_pstats, 'press_statements'), which is what the cite line, the
 * FAQ and every press statement quote, so this file cannot become a third
 * total. A cold cache prints no figures rather than computing different ones.
 * Guard: tests/test_llms_tracker.py.
 */
function alt_tracker_llms_txt_content($ps) {
    $out = alt_llms_txt_content();
    $out .= "\n## Corrections\n- Report a data issue: " . home_url('/contact/') . "\n";
    if (function_exists('alt_atr_cta_url')) {
        $out .= "\n## For job seekers\n- Free resume match check: " . alt_atr_cta_url('llms_txt') . "\n";
    }
    $sp = (is_array($ps) && isset($ps['split']) && is_array($ps['split'])) ? $ps['split'] : null;
    if (!$sp || empty($sp['as_of']) || (int) ($sp['to_date'] ?? 0) <= 0 || (int) ($sp['year'] ?? 0) <= 0) {
        return $out;
    }
    $press = home_url('/ai-layoff-tracker/press/');
    $asof = (string) $sp['as_of'];
    $out .= "\n## Quotable figures (as of $asof)\n";
    foreach (alt_key_number_lines($ps) as $line) $out .= "- $line Source: $press\n";
    return $out;
}

/**
 * PURE. The tracker's quotable figure(s) as sentences, each opening with its
 * "as of" date. ONE builder for llms.txt and the hub's "Key numbers" block
 * (todo#1881 item 10), so the two cannot print different numbers. The figure
 * is the press page's cached bundle; a cold cache gives no lines, never a
 * different computation.
 */
function alt_key_number_lines($ps) {
    $sp = (is_array($ps) && isset($ps['split']) && is_array($ps['split'])) ? $ps['split'] : null;
    if (!$sp || empty($sp['as_of']) || (int) ($sp['to_date'] ?? 0) <= 0 || (int) ($sp['year'] ?? 0) <= 0) {
        return array();
    }
    $asof = (string) $sp['as_of'];
    $year = (int) $sp['year'];
    // One figure, its basis named. The AI tiers are a calendar-year count on a
    // different definition from the tracker's AI box, and the home page
    // headlines a filing-date total: both need the press page's explanation,
    // so they are linked, not restated without it.
    return array("As of $asof, the AI Layoff Tracker by AskTheRecruiter.com documents "
        . number_format((int) $sp['to_date']) . " documented job cuts that took effect in $year so far, "
        . "counted by the date each cut takes effect (the tracker home page counts by notice date, "
        . "so its headline differs).");
}

/** The press bundle llms.txt reads (alt_serve_llms_txt): live cache, else the last good copy. */
function alt_key_numbers_bundle() {
    $ps = get_transient(alt_figure_cache_key('press_statements'));
    if (!is_array($ps)) $ps = get_option('alt_llms_press_figures');
    return $ps;
}

/** The hub's dated "Key numbers" block (todo#1881 item 10). Empty when cold. */
function alt_key_numbers_html($ps) {
    $lines = alt_key_number_lines($ps);
    if (!$lines) return '';
    $asof = (string) $ps['split']['as_of'];
    // as_of is the press bundle's human date ("Nov 18, 2026"); <time datetime>
    // needs ISO 8601, so it is parsed once and omitted when it cannot be.
    $ts = strtotime($asof);
    $label = $ts ? date('F j, Y', $ts) : $asof;
    $time = $ts ? '<time datetime="' . esc_attr(date('Y-m-d', $ts)) . '">' . esc_html($label) . '</time>' : esc_html($label);
    $out = '<section class="alt-key-numbers" aria-labelledby="alt-key-numbers-h" data-own-totals>'
         . '<h2 id="alt-key-numbers-h">Key numbers (updated ' . $time . ')</h2>'
         . (function_exists('alt_source_line_html') ? alt_source_line_html() : '') . '<ul>';
    // The press bundle has one effective-date figure. Keep its link stable across updates.
    $out .= '<li id="alt-figure-effective-cuts">' . esc_html($lines[0])
          . ' <a href="' . esc_url(home_url('/ai-layoff-tracker/#alt-figure-effective-cuts'))
          . '">Link to this figure</a></li>';
    $out .= '</ul><p>Cite as: "According to the AI Layoff Tracker by AskTheRecruiter.com." '
          . '<a href="' . esc_url(home_url('/ai-layoff-tracker/press/')) . '">Press kit and soundbites</a></p></section>';
    return $out;
}

add_action('init', 'alt_serve_llms_txt', 0);

/**
 * Write llms.txt and the IndexNow key file as REAL FILES in the WordPress root.
 *
 * Why files and not hooks: this host lets Apache serve .txt straight from disk
 * and never hands those requests to WordPress (verified 2026-07-25 — a missing
 * .txt returns Apache's raw 404 while a missing normal path returns WP's). So
 * the init handlers above can never fire here, and the IndexNow key file MUST
 * exist on disk or ownership verification fails and no submission is accepted.
 *
 * Rewritten whenever the plugin version or the key changes; verified by reading
 * the file back, and the state records success/failure so a read-only
 * filesystem is visible instead of silent.
 */
function alt_write_static_files() {
    $key   = alt_indexnow_key();
    $stamp = ALT_VERSION . '|' . $key;
    if (get_option('alt_static_files') === $stamp) return;

    $root    = trailingslashit(ABSPATH);
    $targets = array(
        'llms.txt'      => alt_llms_txt_published(),
        $key . '.txt'   => $key,
    );
    $failed = array();
    foreach ($targets as $name => $content) {
        $path = $root . $name;
        $wrote = @file_put_contents($path, $content);
        if ($wrote === false || @file_get_contents($path) !== $content) {
            $failed[] = $name;
        }
    }
    update_option('alt_static_files', $failed ? 'failed:' . implode(',', $failed) : $stamp, false);
}
add_action('init', 'alt_write_static_files', 5);

/**
 * Activation: register the CPT + custom feed before flushing rewrite rules,
 * and auto-generate the API key so the Railway pipeline can be wired up
 * without running code in the theme editor.
 */
function alt_activate() {
    alt_register_cpt();
    alt_register_feed();
    alt_db_install();
    flush_rewrite_rules();

    if (!get_option('alt_api_key')) {
        update_option('alt_api_key', bin2hex(random_bytes(32)), false);
    }
}
register_activation_hook(__FILE__, 'alt_activate');

function alt_deactivate() {
    flush_rewrite_rules();
}
register_deactivation_hook(__FILE__, 'alt_deactivate');

/**
 * The plugin is deployed via FTP, which bypasses WordPress's updater hooks — so
 * a new version's template/asset changes would otherwise sit behind the stale
 * WP-Super-Cache page cache. On the first PHP request after a version bump,
 * flush our transients plus the WP-Super-Cache and Autoptimize caches so
 * changes go live without a manual purge. (On a cache HIT PHP is skipped, but
 * any cache-missing request — logged-in user, query string, REST call — trips
 * this and clears the whole page cache.)
 */
function alt_flush_caches_on_deploy() {
    global $wpdb;
    if (get_option('alt_deployed_version') === ALT_VERSION) return;
    update_option('alt_deployed_version', ALT_VERSION, false);

    // Create/upgrade the fast-query table on every deploy (dbDelta is a no-op
    // when the schema already matches).
    if (function_exists('alt_db_install')) {
        alt_db_install();
    }
    delete_transient('alt_all_cache');
    delete_transient('alt_stats_cache');
    delete_transient('alt_faq_numbers');
    delete_transient('alt_coverage_counts');
    // The press page's figure caches are NOT deleted here, and these three
    // lines used to try. They named 'alt_press_sb_groups' and friends; the
    // real keys have carried a suffix for a long time, so all three were
    // no-ops that read like protection. Those caches now go through
    // alt_figure_cache_key() (db.php), which folds in ALT_VERSION and
    // alt_data_ver, so a deploy AND every data write orphan them by changing
    // the key. Nothing to delete, and nothing to keep in step by hand.
    // The .htaccess header block is guarded by a 12h "verified" transient, so a
    // deploy that CHANGES those rules (cache lifetimes, endpoint list) sat
    // unapplied for up to 12 hours while every other cache updated instantly
    // (found 2026-07-25). A version bump means the desired block may differ:
    // clear the guard so alt_htaccess_ensure() re-verifies on this deploy.
    delete_transient('alt_htaccess_ok');
    // Public endpoint cache keys contain this value. A schema/API deployment
    // must advance it too, otherwise callers can receive a five-minute-old
    // response shape even after dbDelta has added the new columns.
    update_option('alt_data_ver', (int) get_option('alt_data_ver', 1) + 1, false);
    if (function_exists('alt_record_dataset_release')) alt_record_dataset_release(ALT_VERSION);
    // Flush the PAGE cache too, not just our transients. Bing indexed a
    // 2.19.128 copy of the tracker (and its old meta description) long after
    // 2.19.136 had shipped, because WP Super Cache kept serving the previously
    // generated HTML: crawlers request the bare URL, so unlike our own checks
    // they never get a cache-busting query string. Clearing transients alone
    // updated the DATA while leaving the stale <head> in front of it.
    if (function_exists('wp_cache_clear_cache')) {
        wp_cache_clear_cache();               // WP Super Cache: drop all cached pages
    }
    if (function_exists('w3tc_flush_all')) {
        w3tc_flush_all();
    }
    if (has_action('litespeed_purge_all')) {
        do_action('litespeed_purge_all');
    }
    // Newfold performance module (from the previous host; a no-op when absent).
    do_action('nfd_purge_all');
    if (function_exists('wp_cache_flush')) {
        wp_cache_flush();                     // object cache, harmless otherwise
    }
    // The SEO plugin caches its sitemap INDEX, so a sitemap this plugin newly
    // appends to that index stays invisible until the cache turns over. Found
    // 2026-07-28: /layoff-reports-sitemap.xml served 200 with 62 URLs while
    // sitemap_index.xml still listed only the older set, so nothing in the
    // report archive was discoverable. Invalidate through the plugin's own API
    // where it exists, then sweep the transients directly, because the class
    // and method names have moved between Rank Math versions and a missed
    // rename must not silently skip the flush.
    if (class_exists('\RankMath\Sitemap\Cache')
        && method_exists('\RankMath\Sitemap\Cache', 'invalidate_storage')) {
        \RankMath\Sitemap\Cache::invalidate_storage();
    }
    if (class_exists('\RankMath\Sitemap\Cache_Watcher')
        && method_exists('\RankMath\Sitemap\Cache_Watcher', 'invalidate_storage')) {
        \RankMath\Sitemap\Cache_Watcher::invalidate_storage();
    }
    // The two sweeps below are the expensive half of this hook: a LIKE scan
    // over wp_options and a correlated self-join over the whole layoffs table
    // (then a wp_trash_post per hit). They are idempotent and nothing in a
    // deploy makes them more necessary than they were yesterday, so they run
    // at most once per calendar day. Three deploys in one night ran them
    // three times on 2026-09-12/13 and each first request held a worker while
    // the Cloudflare purge sent every reader to that same origin. The guard is
    // written AFTER they run, so a request that dies mid-sweep retries.
    $sweep_day = gmdate('Y-m-d');
    $run_sweeps = get_option('alt_deploy_sweeps_ran_on') !== $sweep_day;
    if ($run_sweeps) {
        $wpdb->query(
            "DELETE FROM $wpdb->options
             WHERE option_name LIKE '\_transient\_rank\_math\_sitemap%'
                OR option_name LIKE '\_transient\_timeout\_rank\_math\_sitemap%'
                OR option_name LIKE '\_transient\_wpseo\_sitemap%'
                OR option_name LIKE '\_transient\_timeout\_wpseo\_sitemap%'");
    }
    // Compact the historical wall of identical automated-enrichment log rows
    // into single accumulating entries (idempotent).
    if (function_exists('alt_compact_corrections_log')) alt_compact_corrections_log();
    // Strip em-dashes from historical corrections-log notes (data, not code copy,
    // so the site-wide em-dash sweep couldn't reach them). Idempotent.
    if (function_exists('alt_normalize_corrections_dashes')) alt_normalize_corrections_dashes();
    // Remove undated news/SEC rows that duplicate a dated same-size event
    // (they bypassed the date-gated dedup guard). Idempotent.
    if ($run_sweeps) {
        if (function_exists('alt_dedup_undated_cleanup')) alt_dedup_undated_cleanup();
        update_option('alt_deploy_sweeps_ran_on', $sweep_day, false);
    }
    // Refresh the Nevada WARN mirror ten minutes from now, from a request that
    // is not the deploy storm. Until 2.20.193 this was an inline wp_remote_get
    // to detr.nv.gov with a 45 second timeout, downloading a multi-MB PDF
    // inside the first visitor's request. The importer reads NV from the
    // mirror, so it still refreshes on deploy; it just does not hold the
    // worker that every purged reader is about to queue behind. The daily
    // cron on the same hook is untouched.
    if (!wp_next_scheduled('alt_nv_mirror_cron')) {
        wp_schedule_single_event(time() + 600, 'alt_nv_mirror_cron');
    }
    if (function_exists('wp_cache_clear_cache')) {
        wp_cache_clear_cache();
    }
    // Do NOT call autoptimizeCache::clearall() here. AO filenames are content
    // hashes, so a changed asset gets a NEW aggregate automatically — deleting
    // the old files only opens a window where in-flight HTML references a file
    // that 410s, and Cloudflare then caches that 410 for 24h (incident
    // 2026-07-15, v2.7.2). Old aggregates are harmless; AO prunes its own cache.
}
add_action('init', 'alt_flush_caches_on_deploy');

/**
 * One rewrite flush per request, not one per module. Five modules each keep a
 * per-version option that says "my rewrite rules changed, flush once", and
 * until 2.20.193 each of them ran its own rewrite flush from
 * init priority 99, so the first request after a deploy rebuilt and saved the
 * rewrite table five times over. Each caller keeps its own option (that is
 * its signal, and a module must not depend on another module's flush) but
 * raises this flag instead, and the priority-100 hook flushes once.
 */
function alt_request_rewrite_flush() {
    $GLOBALS['alt_rewrite_flush_requested'] = true;
}
function alt_rewrite_flush_if_requested() {
    if (empty($GLOBALS['alt_rewrite_flush_requested'])) return;
    $GLOBALS['alt_rewrite_flush_requested'] = false;
    flush_rewrite_rules(false);
}
add_action('init', 'alt_rewrite_flush_if_requested', 100);

// Newest column in the wp_alt_layoffs schema. UPDATE THIS on every schema
// change: the guard below re-runs dbDelta until this column really exists,
// because the version-gated flush can fire mid-FTP-upload and run against
// the previous includes/db.php (deploy race, 2026-07-19: role_categories
// never got created and every roles query silently returned nothing).
// Kept for reference only. One sentinel was not enough: 2.20.306 added
// created_at, this stayed on updated_at, and every INSERT failed for a day.
// The guard now compares EVERY declared column with the live table.
define('ALT_SCHEMA_SENTINEL_COLUMN', 'created_at');

function alt_db_schema_verified() {
    global $wpdb;
    if (!function_exists('alt_db_table') || !function_exists('alt_db_missing_columns')) return false;
    $any = $wpdb->get_var($wpdb->prepare(
        "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
         WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s LIMIT 1", alt_db_table()));
    if (empty($any)) return false;
    return alt_db_missing_columns() === array();
}

function alt_ensure_schema_once() {
    if (get_option('alt_schema_ok_ver') === ALT_VERSION) return;
    if (!function_exists('alt_db_install')) return;
    if (!alt_db_schema_verified()) {
        alt_db_install();
        // Schema changed under cached responses: advance the data version so
        // no five-minute-old empty result outlives the repair.
        update_option('alt_data_ver', (int) get_option('alt_data_ver', 1) + 1, false);
    }
    // Record success ONLY once verified; otherwise every request retries
    // (the includes may still be mid-upload; a later request will succeed).
    if (alt_db_schema_verified()) {
        update_option('alt_schema_ok_ver', ALT_VERSION, false);
    }
}
add_action('init', 'alt_ensure_schema_once');

/**
 * Strip em-dashes from historical corrections-log notes, RETRYING until verified.
 *
 * This cannot live in the version-gated flush: an FTP deploy uploads files one at
 * a time, so that flush can fire before includes/db.php carrying the normalizer
 * has landed -- function_exists() is then false, the work is skipped, and the
 * version gate marks the deploy done so it never retries (the 2.19.20 race that
 * the iron rules warn about; it is exactly what happened on 2.19.127). Records
 * completion ONLY once the stored log actually verifies clean.
 */
function alt_ensure_corrections_dashes_once() {
    if (get_option('alt_corr_dashes_ok') === '1') return;
    if (!function_exists('alt_normalize_corrections_dashes')
        || !function_exists('alt_corrections_dashes_clean')) {
        return; // db.php not uploaded yet — a later request will do it
    }
    alt_normalize_corrections_dashes();
    if (alt_corrections_dashes_clean()) {
        update_option('alt_corr_dashes_ok', '1', false);
    }
}
add_action('init', 'alt_ensure_corrections_dashes_once');

/**
 * Nevada WARN mirror.
 *
 * Nevada DETR's cumulative master WARN PDF sits behind an Akamai bot-wall that
 * 403s data-center IPs, so the GitHub importer (data-center IP) cannot fetch it
 * directly. This host's outbound IP is NOT blocked, so it re-fetches the PDF on
 * a daily cron and mirrors it into uploads; the importer then reads NV from that
 * mirror URL (which CI can reach) with a DETR-direct fallback. This makes NV
 * fully automatic and free — no residential run needed.
 */
define('ALT_NV_MASTER_URL', 'https://detr.nv.gov/content/media/WARN_and_Non_WARN_Master_w_Logo.pdf');

function alt_nv_mirror_path() {
    $u = wp_upload_dir();
    return trailingslashit($u['basedir']) . 'nv-warn-master.pdf';
}

function alt_nv_mirror_url() {
    $u = wp_upload_dir();
    return trailingslashit($u['baseurl']) . 'nv-warn-master.pdf';
}

function alt_nv_mirror_refresh() {
    $headers = array(
        'User-Agent'                => 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
        'Accept'                    => 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language'           => 'en-US,en;q=0.9',
        'Sec-Fetch-Dest'            => 'document',
        'Sec-Fetch-Mode'            => 'navigate',
        'Sec-Fetch-Site'            => 'none',
        'Upgrade-Insecure-Requests' => '1',
    );
    $resp = wp_remote_get(ALT_NV_MASTER_URL, array('headers' => $headers, 'timeout' => 45, 'redirection' => 5));
    if (is_wp_error($resp)) {
        update_option('alt_nv_mirror_status', array('ok' => false, 'error' => $resp->get_error_message(), 'at' => gmdate('c')), false);
        return false;
    }
    $code = wp_remote_retrieve_response_code($resp);
    $body = wp_remote_retrieve_body($resp);
    // Only overwrite the mirror with another VALID PDF, so a transient 403 or a
    // truncated body can never blank out working data.
    if ($code === 200 && strpos($body, '%PDF') === 0 && strlen($body) > 2000) {
        wp_mkdir_p(dirname(alt_nv_mirror_path()));
        file_put_contents(alt_nv_mirror_path(), $body);
        update_option('alt_nv_mirror_status', array('ok' => true, 'bytes' => strlen($body), 'at' => gmdate('c')), false);
        return true;
    }
    update_option('alt_nv_mirror_status', array('ok' => false, 'status' => $code, 'bytes' => strlen($body), 'at' => gmdate('c')), false);
    return false;
}
add_action('alt_nv_mirror_cron', 'alt_nv_mirror_refresh');

function alt_nv_mirror_schedule() {
    // Ask for the RECURRING event specifically. wp_next_scheduled() answers
    // true for any pending event under this hook, and the deploy hook now
    // queues a one-off run of the same hook ten minutes out; on a fresh
    // install that one-off would have satisfied this check and the daily
    // event would never have been registered.
    if (wp_get_schedule('alt_nv_mirror_cron') !== 'daily') {
        wp_schedule_event(time() + 300, 'daily', 'alt_nv_mirror_cron');
    }
}
add_action('init', 'alt_nv_mirror_schedule');

/**
 * Ensure the /contact page exists. Separate from the version-gated flush hook
 * (which can fire mid-FTP-upload before contact.php has landed and then never
 * retry) — this one keeps trying until the page actually exists.
 */
function alt_ensure_contact_page_once() {
    if (get_option('alt_contact_page_done')) return;
    if (!function_exists('alt_ensure_contact_page')) return;
    // Short-lived lock: this runs on public init, so concurrent first requests
    // could otherwise race the check-then-insert and create duplicate pages.
    if (get_transient('alt_contact_page_lock')) return;
    set_transient('alt_contact_page_lock', 1, MINUTE_IN_SECONDS);
    alt_ensure_contact_page();
    if (get_page_by_path('contact')) {
        update_option('alt_contact_page_done', 1, false);
    }
}
add_action('init', 'alt_ensure_contact_page_once');

/**
 * EVERY PAGE HOOK BELOW RECORDS THAT ITS PAGE EXISTS, SINCE 2.20.199.
 *
 * They ran on public init at priority 20 and each called get_page_by_path on
 * every request forever, returning early without writing anything down; the
 * quarterly one had no guard at all and queried twice. Per-request plugin
 * work ranked third among the causes of the host's four outages on
 * 2026-09-12/13. Each hook now has the shape alt_ensure_contact_page_once
 * has: a done-option read first (autoloaded, so it rides the options load
 * every request already does and costs no query of its own), written only
 * once the page is verified to exist, and a short-lived lock around the
 * create so concurrent first requests cannot insert the page twice. What
 * they create is unchanged.
 */

/**
 * The name of a secondary page, read from the template that heads it. Returns
 * '' when the template cannot be read plainly (see alt_template_heading), and
 * every caller below treats '' as "retry on the next request" rather than
 * naming a page from a guess.
 */
function alt_secondary_page_title($template) {
    return function_exists('alt_template_heading') ? alt_template_heading($template) : '';
}

function alt_ensure_tracker_health_page_once() {
    if (get_option('alt_tracker_health_page_done')) return;
    if (get_page_by_path('ai-layoff-tracker/ai-tracker-health')) {
        update_option('alt_tracker_health_page_done', 1, true);
        return;
    }
    if (get_transient('alt_tracker_health_page_lock')) return;
    set_transient('alt_tracker_health_page_lock', 1, MINUTE_IN_SECONDS);
    $parent = get_page_by_path('ai-layoff-tracker');
    if (!$parent) return; // retry later; never create an orphaned health page
    $title = alt_secondary_page_title('page-health.php');
    if ($title === '') return; // retry later; never create a page named by a guess
    wp_insert_post(array('post_type' => 'page', 'post_status' => 'publish',
        'post_parent' => (int) $parent->ID, 'post_title' => $title,
        'post_name' => 'ai-tracker-health', 'post_content' => '[alt_tracker_health]'));
}
add_action('init', 'alt_ensure_tracker_health_page_once', 20);

function alt_ensure_report_page_once() {
    if (get_option('alt_report_page_done')) return;
    $existing = get_page_by_path('ai-layoff-tracker/report');
    if ($existing) {
        // The done-option is written only after the one-time rename below
        // has had its chance, so a page that still carries the old title
        // is renamed before this hook goes quiet for good.
        // One-time rename of the original "Monthly Report" title.
        if ($existing->post_title === 'Monthly Report' && !get_option('alt_report_title_v2')) {
            wp_update_post(array('ID' => $existing->ID, 'post_title' => 'Monthly Job Cuts Report'));
            update_option('alt_report_title_v2', 1, false);
        }
        update_option('alt_report_page_done', 1, true);
        return;
    }
    if (get_transient('alt_report_page_lock')) return;
    set_transient('alt_report_page_lock', 1, MINUTE_IN_SECONDS);
    $parent = get_page_by_path('ai-layoff-tracker');
    if (!$parent) return; // retry later; never create an orphaned report page
    wp_insert_post(array('post_type' => 'page', 'post_status' => 'publish',
        'post_parent' => (int) $parent->ID, 'post_title' => 'Monthly Job Cuts Report',
        'post_name' => 'report', 'post_content' => '[alt_report]'));
}
add_action('init', 'alt_ensure_report_page_once', 20);

function alt_ensure_sources_page_once() {
    if (get_option('alt_sources_page_done')) return;
    if (get_page_by_path('ai-layoff-tracker/sources')) {
        update_option('alt_sources_page_done', 1, true);
        return;
    }
    if (get_transient('alt_sources_page_lock')) return;
    set_transient('alt_sources_page_lock', 1, MINUTE_IN_SECONDS);
    $parent = get_page_by_path('ai-layoff-tracker');
    if (!$parent) return; // retry later; never create an orphaned sources page
    $title = alt_secondary_page_title('page-sources.php');
    if ($title === '') return; // retry later; never create a page named by a guess
    wp_insert_post(array('post_type' => 'page', 'post_status' => 'publish',
        'post_parent' => (int) $parent->ID, 'post_title' => $title,
        'post_name' => 'sources', 'post_content' => '[alt_sources]'));
}
add_action('init', 'alt_ensure_sources_page_once', 20);

function alt_ensure_ai_quotes_page_once() {
    if (get_option('alt_ai_quotes_page_done')) return;
    if (get_page_by_path('ai-layoff-tracker/ai-quotes')) {
        update_option('alt_ai_quotes_page_done', 1, true);
        return;
    }
    if (get_transient('alt_ai_quotes_page_lock')) return;
    set_transient('alt_ai_quotes_page_lock', 1, MINUTE_IN_SECONDS);
    $parent = get_page_by_path('ai-layoff-tracker');
    if (!$parent) return;
    $title = alt_secondary_page_title('page-ai-quotes.php');
    if ($title === '') return; // retry later; never create a page named by a guess
    wp_insert_post(array('post_type' => 'page', 'post_status' => 'publish',
        'post_parent' => (int) $parent->ID, 'post_title' => $title,
        'post_name' => 'ai-quotes', 'post_content' => '[alt_ai_quotes]'));
}
add_action('init', 'alt_ensure_ai_quotes_page_once', 20);

function alt_ensure_methodology_page_once() {
    if (get_option('alt_methodology_page_done')) return;
    if (get_page_by_path('ai-layoff-tracker/methodology')) {
        update_option('alt_methodology_page_done', 1, true);
        return;
    }
    if (get_transient('alt_methodology_page_lock')) return;
    set_transient('alt_methodology_page_lock', 1, MINUTE_IN_SECONDS);
    $parent = get_page_by_path('ai-layoff-tracker');
    if (!$parent) return;
    $title = alt_secondary_page_title('page-methodology.php');
    if ($title === '') return; // retry later; never create a page named by a guess
    wp_insert_post(array('post_type' => 'page', 'post_status' => 'publish',
        'post_parent' => (int) $parent->ID, 'post_title' => $title,
        'post_name' => 'methodology', 'post_content' => '[alt_methodology]'));
}
add_action('init', 'alt_ensure_methodology_page_once', 20);

function alt_ensure_publisher_page_once() {
    if (get_option('alt_publisher_page_done')) return;
    if (get_page_by_path('ai-layoff-tracker/publisher-tools')) {
        update_option('alt_publisher_page_done', 1, true);
        return;
    }
    if (get_transient('alt_publisher_page_lock')) return;
    set_transient('alt_publisher_page_lock', 1, MINUTE_IN_SECONDS);
    $parent = get_page_by_path('ai-layoff-tracker');
    if (!$parent) return; // retry later; never create an orphaned page
    $title = alt_secondary_page_title('page-publisher.php');
    if ($title === '') return; // retry later; never create a page named by a guess
    wp_insert_post(array('post_type' => 'page', 'post_status' => 'publish',
        'post_parent' => (int) $parent->ID, 'post_title' => $title,
        'post_name' => 'publisher-tools', 'post_content' => '[alt_publisher_tools]'));
}
add_action('init', 'alt_ensure_publisher_page_once', 20);

function alt_ensure_press_page_once() {
    if (get_option('alt_press_page_done')) return;
    if (get_page_by_path('ai-layoff-tracker/press')) {
        update_option('alt_press_page_done', 1, true);
        return;
    }
    if (get_transient('alt_press_page_lock')) return;
    set_transient('alt_press_page_lock', 1, MINUTE_IN_SECONDS);
    $parent = get_page_by_path('ai-layoff-tracker');
    if (!$parent) return; // retry later; never create an orphaned page
    $title = alt_secondary_page_title('page-press.php');
    if ($title === '') return; // retry later; never create a page named by a guess
    wp_insert_post(array('post_type' => 'page', 'post_status' => 'publish',
        'post_parent' => (int) $parent->ID, 'post_title' => $title,
        'post_name' => 'press', 'post_content' => '[alt_press_media]'));
}
add_action('init', 'alt_ensure_press_page_once', 20);

/**
 * BRING THE SIX EXISTING POST TITLES TO THE HEADINGS THEY ALREADY RENDER.
 *
 * The creators above only name a page they create. These six pages exist, so
 * nothing above ever touches their titles, and four of them were carrying the
 * name they were born with while the template heading had moved on.
 *
 * SHAPE. Verify-then-fix, retried until the database agrees, exactly the shape
 * alt_ensure_contact_page_once() has for the same reason: an FTP deploy bypasses
 * every WordPress hook, and a one-shot fired on a version bump can land while
 * the templates are still uploading. The done-flag stores ALT_VERSION and is
 * only written once EVERY page verified, so a request that ran mid-upload leaves
 * the flag unset and the next one tries again. A deploy that changes a heading
 * re-runs it, because the plugin version is bumped on every deploy.
 *
 * NARROW, AND IDEMPOTENT BY CONSTRUCTION. It keys on the exact page path, on
 * post_type 'page' (get_page_by_path's default), so no layoffs CPT entry is
 * reachable from here and no loose match exists to widen. The slug alone is not
 * ownership: the page must also still contain the shortcode that renders it, so
 * a page the owner repurposed at that path is left alone. It writes post_title
 * and nothing else, passing the existing post_name back so the URL can never be
 * re-derived from the new title. And it writes only when the two differ, so the
 * second run, and every run after it, changes nothing.
 *
 * COMPARED DECODED, on both sides. WordPress stores one of these titles with a
 * literal &amp; and another with a raw & (measured 2026-08-13 through the REST
 * API: "Methodology &amp; Sources" against "Press &#038; Media"), and which one
 * a write produces depends on whether kses filters are attached to the request
 * doing the writing. Comparing the encoded forms would therefore rewrite the
 * same title on every single request forever. Decoding both sides converges
 * after one write whichever way the encoding lands.
 */
function alt_sync_secondary_page_titles() {
    if (get_option('alt_page_titles_synced') === ALT_VERSION) return;
    if (!function_exists('alt_secondary_pages') || !function_exists('alt_template_heading')) return;

    $plain = function ($s) {
        return trim(preg_replace('/\s+/u', ' ', html_entity_decode((string) $s, ENT_QUOTES, 'UTF-8')));
    };
    $all_verified = true;

    foreach (alt_secondary_pages() as $path => $spec) {
        list($template, $shortcode) = $spec;
        $heading = alt_template_heading($template);
        $page = get_page_by_path($path, OBJECT, 'page');
        if ($heading === '' || !$page) { $all_verified = false; continue; }
        // Ownership is the shortcode, never the slug on its own.
        if (!has_shortcode((string) $page->post_content, $shortcode)) { $all_verified = false; continue; }
        if ($plain($page->post_title) === $plain($heading)) continue; // already agrees

        wp_update_post(array(
            'ID'         => (int) $page->ID,
            'post_title' => $heading,
            'post_name'  => $page->post_name,
        ));
        $fresh = get_post((int) $page->ID);
        if (!$fresh || $plain($fresh->post_title) !== $plain($heading)) $all_verified = false;
    }

    if ($all_verified) update_option('alt_page_titles_synced', ALT_VERSION, false);
}
add_action('init', 'alt_sync_secondary_page_titles', 22);

// The health page is an operations surface for maintainers, deliberately
// unlinked from the public pages (2026-07-19) and kept out of search.
function alt_health_page_noindex($robots) {
    if (alt_page_should_be_noindex()) { $robots['noindex'] = true; $robots['follow'] = true; }
    return $robots;
}
add_filter('wp_robots', 'alt_health_page_noindex');

/**
 * Pages that exist for operators or for one moment in a funnel, not for search.
 *
 * The health page is a scraper-status dashboard (a "site is degraded" snippet in
 * a SERP is the worst possible first impression) and newsletter-confirmed is a
 * post-signup thank-you. Both were live, indexable AND listed in page-sitemap.xml
 * (audit 2026-07-28).
 */
function alt_page_should_be_noindex() {
    return is_page(array('ai-tracker-health', 'newsletter-confirmed'));
}

/**
 * The rule above hooks wp_robots, which is CORE's robots meta. Rank Math and
 * Yoast REPLACE that output with their own, so on this install the health page
 * had been serving "follow, index" the whole time despite the filter above
 * (verified live 2026-07-28). Repeat the decision on their filters, the same
 * dual-hook pattern used for canonicals elsewhere in this plugin.
 */
add_filter('rank_math/frontend/robots', function ($robots) {
    if (alt_page_should_be_noindex()) { return array('noindex' => 'noindex', 'follow' => 'follow'); }
    return $robots;
});
add_filter('wpseo_robots', function ($robots) {
    return alt_page_should_be_noindex() ? 'noindex, follow' : $robots;
});
// Keep them out of the SEO plugin's sitemap too: a noindex URL sitting in a
// sitemap is a contradictory signal, and it is what Search Console reports as
// "Excluded by noindex tag".
foreach (array('rank_math/sitemap/entry', 'wpseo_sitemap_entry') as $alt_sm_hook) {
    add_filter($alt_sm_hook, function ($url, $type = '', $object = null) {
        if (!is_array($url) || empty($url['loc'])) return $url;
        foreach (array('/ai-tracker-health/', '/newsletter-confirmed/') as $slug) {
            if (strpos($url['loc'], $slug) !== false) return false;
        }
        return $url;
    }, 10, 3);
}

function alt_ensure_quarterly_report_page_once() {
    if (get_option('alt_quarterly_report_page_done')) return;
    if (get_page_by_path('ai-layoff-tracker/state-of-layoffs')) {
        update_option('alt_quarterly_report_page_done', 1, true);
        return;
    }
    if (get_transient('alt_quarterly_report_page_lock')) return;
    set_transient('alt_quarterly_report_page_lock', 1, MINUTE_IN_SECONDS);
    $parent = get_page_by_path('ai-layoff-tracker');
    if (!$parent) return; // retry later; never create an orphaned report page
    wp_insert_post(array('post_type' => 'page', 'post_status' => 'publish',
        'post_parent' => (int) $parent->ID, 'post_title' => 'State of Layoffs',
        'post_name' => 'state-of-layoffs', 'post_content' => '[alt_quarterly_report]'));
}
add_action('init', 'alt_ensure_quarterly_report_page_once', 21);

/**
 * A deliberately narrow, iframe-safe widget surface. It is limited to a
 * United States national or state view; metro geography is not yet reliable.
 * The explicit query route avoids a shared-host canonical redirect that cannot
 * reliably serve a virtual child page. The response is noindex by design.
 */
function alt_is_widget_request() {
    return isset($_GET['alt_tracker_widget']) && (string) wp_unslash($_GET['alt_tracker_widget']) === '1';
}

// The host adds SAMEORIGIN before template rendering. Remove it during header
// construction, then repeat after headers are sent for plugins that add it
// late. This applies only to the explicit, noindex widget query.
function alt_widget_response_headers($headers) {
    if (alt_is_widget_request()) {
        unset($headers['X-Frame-Options']);
        $headers['Content-Security-Policy'] = 'frame-ancestors *';
    }
    return $headers;
}
add_filter('wp_headers', 'alt_widget_response_headers');

function alt_widget_remove_frame_header() {
    if (!alt_is_widget_request()) return;
    header_remove('X-Frame-Options');
    header('Content-Security-Policy: frame-ancestors *', true);
}
add_action('send_headers', 'alt_widget_remove_frame_header', PHP_INT_MAX);

function alt_render_widget_route() {
    if (!alt_is_widget_request()) return;
    status_header(200);
    header('X-Robots-Tag: noindex, nofollow', true);
    // This is the only intentionally embeddable route. It has no cookies,
    // forms or account state; do not relax frame protection for tracker pages.
    header_remove('X-Frame-Options');
    header('Content-Security-Policy: frame-ancestors *', true);
    nocache_headers();
    include ALT_PLUGIN_DIR . 'templates/page-widget.php';
    exit;
}
add_action('template_redirect', 'alt_render_widget_route', 1);

// Per-chart embed: a second intentionally-embeddable, frame-safe, noindex route
// that renders ONE filtered chart. Like the widget it has no cookies/forms/
// account state — this does NOT relax frame protection for the tracker page.
function alt_is_chart_embed_request() {
    return isset($_GET['alt_chart_embed']);
}
function alt_chart_embed_response_headers($headers) {
    if (alt_is_chart_embed_request()) {
        unset($headers['X-Frame-Options']);
        $headers['Content-Security-Policy'] = 'frame-ancestors *';
    }
    return $headers;
}
add_filter('wp_headers', 'alt_chart_embed_response_headers');
function alt_chart_embed_remove_frame_header() {
    if (!alt_is_chart_embed_request()) return;
    header_remove('X-Frame-Options');
    header('Content-Security-Policy: frame-ancestors *', true);
}
add_action('send_headers', 'alt_chart_embed_remove_frame_header', PHP_INT_MAX);
function alt_render_chart_embed_route() {
    if (!alt_is_chart_embed_request()) return;
    status_header(200);
    header('X-Robots-Tag: noindex, nofollow', true);
    header_remove('X-Frame-Options');
    header('Content-Security-Policy: frame-ancestors *', true);
    nocache_headers();
    include ALT_PLUGIN_DIR . 'templates/page-chart-embed.php';
    exit;
}
add_action('template_redirect', 'alt_render_chart_embed_route', 1);

/**
 * Only load Chart.js on pages that actually use a plugin shortcode — loading
 * a CDN library on every page of the site would be wasteful.
 * Filter `alt_enqueue_assets` to force-enable on custom templates.
 */
/**
 * Document shell for the plugin's OWN routed pages (company + facet pages).
 *
 * WHY THIS EXISTS, found by rendering the page rather than by any test.
 * `get_header()` in a BLOCK theme has no header.php to load, so WordPress falls
 * back to `wp-includes/theme-compat/header.php` — the legacy shim. On this site
 * (twentytwentyfive) that shipped three defects on every company page from
 * 2.19.233:
 *   1. a SECOND <title>, because the shim prints its own and the SEO plugin
 *      then prints the real one;
 *   2. an <h1> containing the SITE NAME, emitted BEFORE the page's own <h1>,
 *      so the first heading on "Boeing Company layoffs" read
 *      "AskTheRecruiter.com";
 *   3. no site header, footer or navigation at all, just a bare <hr />, which
 *      is also why those pages had no way back into the site.
 * None of it is visible to a status code, a sitemap count or an assertion about
 * the body content, which is why 400 green tests and a verified 7,491-URL
 * sitemap all missed it.
 *
 * In a block theme we therefore emit the document ourselves and render the
 * theme's real header/footer template parts. `wp_head()` still runs, so the SEO
 * plugin, the canonical, the viewport meta core adds for block themes and our
 * own stylesheet all behave exactly as they do on a normal page. Classic themes
 * keep get_header()/get_footer(), which is correct for them.
 */
function alt_render_page_header() {
    if (!function_exists('wp_is_block_theme') || !wp_is_block_theme()
        || !function_exists('block_template_part')) {
        get_header();
        return;
    }
    // RENDER THE TEMPLATE PARTS BEFORE wp_head(), as core's template-canvas
    // does (todo#1881 item 8, review B3). A block that enqueues a script module
    // while it renders (the header's navigation block, a lightbox, a search)
    // must do so before the import map prints in wp_head; rendered after it,
    // the module throws "Failed to resolve module specifier
    // @wordpress/interactivity" on every virtual route.
    ob_start();
    block_template_part('header');
    $alt_header_html = (string) ob_get_clean();
    if (function_exists('alt_header_cta_retag')) $alt_header_html = alt_header_cta_retag($alt_header_html);
    ob_start();
    block_template_part('footer');
    $GLOBALS['alt_prerendered_footer'] = (string) ob_get_clean();
    echo '<!DOCTYPE html>' . "\n";
    echo '<html ' . get_language_attributes() . ">\n<head>\n";
    echo '<meta charset="' . esc_attr(get_bloginfo('charset')) . '" />' . "\n";
    // No viewport meta here on purpose: core adds one for block themes inside
    // wp_head(), and two would be a contradiction rather than a fallback.
    wp_head();
    echo "</head>\n";
    echo '<body ' . alt_body_class_attr() . '>' . "\n";
    if (function_exists('wp_body_open')) wp_body_open();
    echo $alt_header_html;
}

function alt_render_page_footer() {
    if (!function_exists('wp_is_block_theme') || !wp_is_block_theme()
        || !function_exists('block_template_part')) {
        get_footer();
        return;
    }
    if (isset($GLOBALS['alt_prerendered_footer'])) {
        echo $GLOBALS['alt_prerendered_footer'];
        unset($GLOBALS['alt_prerendered_footer']);
    } else {
        block_template_part('footer');
    }
    wp_footer();
    echo "\n</body>\n</html>";
}

/** body_class() writes straight to output; this returns it instead. */
function alt_body_class_attr() {
    ob_start();
    body_class();
    return trim((string) ob_get_clean());
}

function alt_page_needs_assets() {
    if (function_exists('alt_company_directory_is_request') && alt_company_directory_is_request()) return true;
    if (function_exists('alt_facet_is_request') && alt_facet_is_request()) return true;
    if (function_exists('alt_facet_combo_is_request') && alt_facet_combo_is_request()) return true;
    // The employer browse index. Its routes are not `is_singular()` and carry no
    // shortcode, so without this line it rendered at 2.20.110 with NO stylesheet
    // at all: the A-Z strip came out as a bulleted list of underlined links.
    // Every other custom route on this plugin is listed here for the same
    // reason, and a new one has to be added or it silently ships unstyled.
    if (function_exists('alt_company_index_is_request') && alt_company_index_is_request()) return true;
    if (function_exists('alt_ai_year_is_request') && alt_ai_year_is_request()) return true;
    if (!is_singular()) return false;
    if (is_singular('layoffs')) return true;   // per-entry permalink pages
    $post = get_post();
    if (!$post) return false;
    $shortcodes = array(
        'alt_tracker', 'alt_stats_bar', 'alt_dashboard',
        'alt_ai_tracker', 'alt_tracker_health', 'alt_publisher_tools', 'alt_quarterly_report', 'alt_company_history', 'alt_export_buttons',
        'alt_contact', 'alt_press_media', 'alt_sources', 'alt_report', 'alt_ai_quotes', 'alt_methodology',
        'alt_us_registry', 'alt_labour_context', 'alt_ai_exposure',
    );
    foreach ($shortcodes as $shortcode) {
        if (has_shortcode($post->post_content, $shortcode)) return true;
    }
    return false;
}

/**
 * Theme boot: decide light or dark BEFORE the first paint, and own the toggle.
 *
 * This is printed inline in <head> rather than enqueued, and that is the whole
 * point. An external file is fetched after the document starts rendering, so
 * the visitor sees a flash of the wrong theme and then a correction. Stamping
 * the attribute from an inline snippet in the head is the standard fix and the
 * only one that actually removes the flash.
 *
 * It also lives here, rather than in layoffs.js, because the health page loads
 * health.js INSTEAD of layoffs.js (see the early return below). Putting the
 * toggle in this snippet gives every plugin surface the same control, and
 * leaves layoffs.js responsible only for repainting the charts when it hears
 * the event.
 *
 * Precedence: an explicit choice is stored in localStorage and stamped as
 * data-theme. "auto" REMOVES the attribute, which hands the decision back to
 * the prefers-color-scheme media query in layoffs.css.
 */
function alt_theme_boot() {
    if (!apply_filters('alt_enqueue_assets', alt_page_needs_assets())) return;
    ?>
<script id="alt-theme-boot">
(function () {
    var KEY = 'alt-theme', d = document, de = d.documentElement;
    function stored() {
        try { var v = localStorage.getItem(KEY); return (v === 'light' || v === 'dark') ? v : 'auto'; }
        catch (e) { return 'auto'; }
    }
    function apply(mode) {
        if (mode === 'auto') de.removeAttribute('data-theme');
        else de.setAttribute('data-theme', mode);
    }
    // Runs during head parsing, so the attribute is on <html> before the body
    // is painted. No flash.
    apply(stored());

    function resolved() {
        var m = stored();
        if (m !== 'auto') return m;
        try { return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'; }
        catch (e) { return 'light'; }
    }
    function announce() {
        d.dispatchEvent(new CustomEvent('alt:themechange', { detail: { mode: stored(), resolved: resolved() } }));
    }
    window.altTheme = {
        get: stored,
        resolved: resolved,
        set: function (mode) {
            try { mode === 'auto' ? localStorage.removeItem(KEY) : localStorage.setItem(KEY, mode); } catch (e) { }
            apply(mode);
            sync();
            announce();
        }
    };
    // While on auto, follow the OS if it changes under us, and tell the charts.
    try {
        var mq = matchMedia('(prefers-color-scheme: dark)');
        var onMq = function () { if (stored() === 'auto') announce(); };
        mq.addEventListener ? mq.addEventListener('change', onMq) : mq.addListener(onMq);
    } catch (e) { }

    var LABELS = { light: 'Light', dark: 'Dark', auto: 'Auto' };
    var group = null;
    function sync() {
        if (!group) return;
        var mode = stored();
        group.setAttribute('aria-label', 'Colour theme: ' + LABELS[mode].toLowerCase()
            + (mode === 'auto' ? ' (following your device, currently ' + resolved() + ')' : ''));
        [].forEach.call(group.querySelectorAll('button'), function (b) {
            b.setAttribute('aria-pressed', b.getAttribute('data-mode') === mode ? 'true' : 'false');
        });
    }
    function build() {
        var host = d.querySelector('.alt-wrap');
        if (!host || d.getElementById('alt-theme-toggle')) return;
        group = d.createElement('div');
        group.className = 'alt-theme';
        group.id = 'alt-theme-toggle';
        group.setAttribute('role', 'group');
        ['light', 'dark', 'auto'].forEach(function (m) {
            var b = d.createElement('button');
            b.type = 'button';
            b.className = 'alt-theme-b';
            b.setAttribute('data-mode', m);
            b.textContent = LABELS[m];
            b.addEventListener('click', function () { window.altTheme.set(m); });
            group.appendChild(b);
        });
        // On phones the site header already carries a theme toggle, and this
        // second one sat between the title and the headline figure (todo#1881
        // item 3, review B7). It moves to the end of the page there, so the
        // first screen holds the figure and the sign-up line; on wider screens
        // it stays at the top.
        var narrow = window.matchMedia && window.matchMedia('(max-width: 600px)').matches;
        if (narrow) host.appendChild(group); else host.insertBefore(group, host.firstChild);
        sync();
    }
    d.readyState === 'loading' ? d.addEventListener('DOMContentLoaded', build) : build();
})();
</script>
    <?php
}
add_action('wp_head', 'alt_theme_boot', 1);

/**
 * Tracker pages carry no table of contents, yet Easy Table of Contents prints
 * its stylesheets on every page, render-blocking the first paint (Lighthouse
 * 2026-12-12, hub). Drop them on plugin pages only; posts keep theirs.
 */
function alt_dequeue_toc_css_on_tracker_pages() {
    if (is_singular('post') || !function_exists('alt_page_needs_assets') || !alt_page_needs_assets()) return;
    foreach (array('eztoc', 'ez-toc', 'ez-toc-sticky', 'ez-toc-js-icon-com', 'ez-toc-gutenberg') as $h) {
        wp_dequeue_style($h);
    }
}
add_action('wp_enqueue_scripts', 'alt_dequeue_toc_css_on_tracker_pages', 100);

function alt_enqueue_assets() {
    if (!apply_filters('alt_enqueue_assets', alt_page_needs_assets())) return;

    // Version our assets by ALT_VERSION + file mtime, not ALT_VERSION alone.
    // FTPS deploys upload the main PHP (new version string) before the assets,
    // so a request in that window used to let Autoptimize aggregate the OLD
    // asset content under the NEW ver= key — and that stale mapping persisted
    // for the whole release (incident 2026-07-19, v2.18.58). With mtime in the
    // key, the finished upload always mints a fresh cache key by itself.
    $alt_asset_ver = function ($rel) {
        $t = @filemtime(ALT_PLUGIN_DIR . $rel);
        return ALT_VERSION . ($t ? '.' . $t : '');
    };
    wp_enqueue_style('alt-styles', ALT_PLUGIN_URL . 'assets/layoffs.css', array(), $alt_asset_ver('assets/layoffs.css'));
    $alt_page_content = is_singular() ? get_post_field('post_content', get_queried_object_id()) : '';
    $is_health_page = $alt_page_content && (has_shortcode($alt_page_content, 'alt_tracker_health') || has_shortcode($alt_page_content, 'alt_publisher_tools'));
    if ($is_health_page) {
        wp_enqueue_script('alt-health-js', ALT_PLUGIN_URL . 'assets/health.js', array(), $alt_asset_ver('assets/health.js'), array('in_footer' => true, 'strategy' => 'defer'));
        wp_localize_script('alt-health-js', 'altHealthData', array(
            'apiUrl' => esc_url_raw(rest_url('layoffs/v1/')),
            'widgetUrl' => esc_url_raw(home_url('/?alt_tracker_widget=1')),
            'trackerUrl' => esc_url_raw(home_url('/ai-layoff-tracker/')),
            // The per-jurisdiction WARN registry page, linked from every WARN
            // collector label so a reader can go from "warn_us is ok" to
            // which of the 56 jurisdictions that run actually covers.
            'usRegistryUrl' => esc_url_raw(home_url('/ai-layoff-tracker/us-warn-registry/')),
            // Cadence for the Railway-cron collectors, DERIVED from
            // railway.toml. health.js had 'Twice daily' typed into eight
            // collector labels and kept showing it for six days after the cron
            // halved on 2026-08-14. Empty when the schedule is unreadable;
            // health.js renders its own honest placeholder rather than a guess.
            'ingestCadence' => alt_ingest_cadence_phrase(),
        ));
        return;
    }

    // DataTables is GONE as of 2.19.226, and with it a render-blocking
    // stylesheet plus 29KB of script from cdnjs on the flagship page. It was
    // running in serverSide mode, so /query was already doing the ORDER BY and
    // the LIMIT/OFFSET (db.php alt_api_query_compute) — the library only drew
    // the pager and the sortable headers. The results are now a list of cards
    // that layoffs.js renders and pages against the same endpoint, so nothing
    // it was actually doing had to be replaced.
    //
    // jQuery went with it: those six call sites were the only ones in the
    // file, so alt-js no longer declares it as a dependency.

    // LAZY CHART.JS (2026-12-13). On the dashboard page only, Chart.js is not a
    // script tag of its own: layoffs.js injects it after first paint (idle, or
    // when the first chart nears the viewport) and then redraws every chart
    // from the data it already holds. Parsing and running the library before
    // that delayed the cookie banner, the page's LCP element. Any page that
    // also needs Chart.js for something else (sources, labour context, AI
    // tracker, company history, widget) keeps the eager tag below.
    $alt_chart_eager_codes = array('alt_sources', 'alt_labour_context', 'alt_ai_tracker', 'alt_company_history', 'alt_tracker_health', 'alt_publisher_tools', 'alt_report', 'alt_quarterly_report', 'alt_press_media');
    $alt_chart_lazy = $alt_page_content && has_shortcode($alt_page_content, 'alt_tracker') && !alt_is_widget_request();
    if ($alt_chart_lazy) {
        foreach ($alt_chart_eager_codes as $c) {
            if (has_shortcode($alt_page_content, $c)) { $alt_chart_lazy = false; break; }
        }
    }
    $alt_chart_src = 'https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.0/chart.umd.min.js';

    // Chart.js (UMD build, no dependencies)
    if ($alt_chart_lazy) {
        wp_register_script('chartjs', $alt_chart_src, array(), '4.4.0', array('in_footer' => true, 'strategy' => 'defer'));
    } else wp_enqueue_script(
        'chartjs',
        'https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.0/chart.umd.min.js',
        array(),
        '4.4.0',
        // DEFERRED explicitly (reach audit 2026-11-10), not left to
        // Autoptimize: the charts all draw after layoffs.js, which is itself
        // deferred and depends on this handle, so WordPress keeps the order and
        // the parser is never blocked by 200KB the first screen does not draw.
        array('in_footer' => true, 'strategy' => 'defer')
    );

    // d3 v7 + topojson-client: the "map of job cuts" is a hand-built d3
    // proportional-symbol map on an SVG (pan/zoom, hover, click-to-filter),
    // which chartjs-chart-geo's bubbleMap could not do. d3's default bundle
    // ships geo + zoom + scale; topojson-client decodes the same world-atlas /
    // us-atlas topojson the map already fetches. Both are dependency-free UMD
    // globals (window.d3 / window.topojson); only Chart.js drives the other
    // charts now. cdnjs does not mirror these cleanly, so jsdelivr's npm build.
    // d3 + topojson are NO LONGER enqueued eagerly: layoffs.js lazy-injects
    // them (loadMapLibs) only when the map card nears the viewport, because
    // they serve only the below-the-fold map (~95KB gzip saved per visit;
    // perf audit 2026-07-25). URLs live in layoffs.js MAP_LIBS.

    // Main JS
    wp_enqueue_script(
        'alt-js',
        ALT_PLUGIN_URL . 'assets/layoffs.js',
        $alt_chart_lazy ? array() : array('chartjs'),
        $alt_asset_ver('assets/layoffs.js'),
        // Autoptimize defers our remaining dependency (chartjs). Since our
        // file is AO-excluded it MUST defer too, or it executes before the
        // deferred library exists and dies on its first line (2026-07-19
        // blank-page incident). Deferred also means DOMContentLoaded may
        // already have fired when it runs, which is why layoffs.js checks
        // document.readyState rather than only listening for the event.
        array('in_footer' => true, 'strategy' => 'defer')
    );

    // Labour-market context charts: only on the pages that render the section.
    if ($alt_page_content && (has_shortcode($alt_page_content, 'alt_sources') || has_shortcode($alt_page_content, 'alt_labour_context'))) {
        wp_enqueue_script('alt-labour-context-js', ALT_PLUGIN_URL . 'assets/labour-context.js', array('chartjs'),
            $alt_asset_ver('assets/labour-context.js'), array('in_footer' => true, 'strategy' => 'defer'));
    }
    if ($alt_page_content && (has_shortcode($alt_page_content, 'alt_sources') || has_shortcode($alt_page_content, 'alt_ai_exposure'))) {
        wp_enqueue_script('alt-ai-exposure-js', ALT_PLUGIN_URL . 'assets/ai-exposure.js', array(),
            $alt_asset_ver('assets/ai-exposure.js'), array('in_footer' => true, 'strategy' => 'defer'));
    }

    // Pass data to JS
    wp_localize_script('alt-js', 'altData', array(
        'apiUrl'    => esc_url_raw(rest_url('layoffs/v1/')),
        'headlineYear' => alt_headline_year(),
        'currentYear'  => (int) current_time('Y'),
        // Set only when Chart.js is NOT an enqueued tag (see LAZY CHART.JS above).
        'chartSrc'  => $alt_chart_lazy ? $alt_chart_src : '',
        // Self-hosted, pinned map libraries and atlases (assets/vendor,
        // todo#1881 item 7); versioned so a deploy busts the cache.
        'vendorUrl' => esc_url_raw(ALT_PLUGIN_URL . 'assets/vendor/'),
        'vendorVer' => ALT_VERSION,
        // The zone every server-side window is counted in, so the board and
        // the date presets ask for the SITE's today (siteNow() in layoffs.js).
        'siteTz'    => function_exists('alt_site_timezone') ? alt_site_timezone()->getName() : 'America/New_York',
        'ajaxUrl'   => admin_url('admin-ajax.php'),
        'nonce'     => wp_create_nonce('alt_nonce'),
        'exportCsv' => admin_url('admin-post.php?action=alt_export_csv'),
        'exportJson'=> admin_url('admin-post.php?action=alt_export_json'),
        // No-register US states: reason + official BLS unemployment rate, so the
        // map can show a labeled (separate-metric) block and explain the gap.
        'noRegister' => alt_no_register_states(),
        'stateLabor' => alt_state_unemployment(),
        'blsUrl'     => 'https://www.bls.gov/lau/',
        // The REAL ingest cron (data/ingest-schedule.json, generated from
        // railway/railway.toml). nextPullET() derives the "next update" time
        // from this; when it is null the page promises nothing rather than
        // guessing.
        'ingest'     => function_exists('alt_ingest_schedule') ? alt_ingest_schedule() : null,
    ));
}
add_action('wp_enqueue_scripts', 'alt_enqueue_assets');

// Keep this plugin's assets OUT of Autoptimize. Each is already a single
// file, so aggregation buys nothing — and during deploys AO's content-hashed
// bundles go stale or get pruned while cached HTML still references them
// (three broken-page incidents on 2026-07-19 alone). Raw asset URLs always
// resolve: worst case a 5-minute-old page loads a 5-minute-old-but-working
// script.
function alt_autoptimize_exclude_js($exclude) {
    return $exclude . ', ai-layoff-tracker/assets, ALT_BOOTSTRAP';
}
add_filter('autoptimize_filter_js_exclude', 'alt_autoptimize_exclude_js');
function alt_autoptimize_exclude_css($exclude) {
    return $exclude . ', ai-layoff-tracker/assets';
}
add_filter('autoptimize_filter_css_exclude', 'alt_autoptimize_exclude_css');

/**
 * SEO for tracker pages: JSON-LD Dataset structured data (eligible for Google
 * Dataset Search; signals a citable, downloadable dataset) plus Open Graph /
 * Twitter tags for shareable link previews. The OG block is filterable off via
 * `alt_output_og_tags` if an SEO plugin (Yoast/RankMath) already emits them.
 */
/**
 * The <title> tag comes from the WordPress page title, which may contain an
 * em dash. Replace em/en dashes with a colon on tracker pages so the browser
 * tab and search snippet read in plain punctuation (house style: no em dashes
 * in reader-facing copy).
 */
function alt_title_no_emdash($parts) {
    if (alt_page_needs_assets() && !empty($parts['title'])) {
        $parts['title'] = trim(preg_replace('/\s*[\x{2013}\x{2014}]\s*/u', ': ', $parts['title']));
    }
    return $parts;
}
add_filter('document_title_parts', 'alt_title_no_emdash');

// This site runs Yoast, which renders <title> through its own filter and
// bypasses document_title_parts. Catch the final title string on tracker
// pages there too (and RankMath, defensively).
function alt_title_string_no_emdash($title) {
    if (alt_page_needs_assets()) {
        $title = trim(preg_replace('/\s*[\x{2013}\x{2014}]\s*/u', ': ', (string) $title));
    }
    return $title;
}
add_filter('wpseo_title', 'alt_title_string_no_emdash', 99);
add_filter('rank_math/frontend/title', 'alt_title_string_no_emdash', 99);

function alt_seo_head() {
    if (!alt_page_needs_assets()) return;
    // Full preconnect (DNS+TCP+TLS) to both CDNs. Nothing render-blocking is
    // fetched from either any more (the DataTables stylesheet was the last
    // one, removed in 2.19.226); both now serve deferred or lazy-loaded
    // script, so this buys the handshake ahead of the first execution rather
    // than off the critical path.
    echo '<link rel="preconnect" href="https://cdnjs.cloudflare.com" crossorigin>' . "\n";
    echo '<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>' . "\n";

    // The two JSON-LD blocks below describe the TRACKER, and the FAQ answers
    // are only visible on the tracker page. alt_page_needs_assets() is true for
    // every tracker sub-page, every company page and every single-layoff
    // permalink, so both blocks were being emitted on ~1,830 URLs (audit
    // 2026-07-28): the identical FAQPage markup appeared on /press/, the health
    // page and 1,798 entry pages where none of that Q&A text exists, which
    // breaks Google's rule that structured data must match visible content, and
    // ~1,830 Dataset nodes all named "AI Layoff Tracker" with different urls and
    // no shared @id left the engine unable to resolve which URL IS the dataset.
    // Emit both only where the content actually lives.
    $alt_tracker_url = home_url('/ai-layoff-tracker/');
    $on_tracker = is_page() && get_queried_object_id()
        && trailingslashit(get_permalink(get_queried_object_id())) === trailingslashit($alt_tracker_url);
    if (!$on_tracker) return;

    $page_url = $alt_tracker_url;
    $title = alt_tracker_title_text();
    $desc  = 'Documented layoffs worldwide from SEC filings, state WARN notices and news reports, with source links. Filter by employer, location, industry or period and see which cuts employers attribute to AI.';

    $schema = array(
        '@context'            => 'https://schema.org',
        '@type'               => 'Dataset',
        // Stable identity for the dataset entity, so every reference resolves
        // to one node instead of competing per-URL copies.
        '@id'                 => $alt_tracker_url . '#dataset',
        'name'                => 'AI Layoff Tracker',
        'alternateName'       => array('AI Layoffs Tracker', 'AI Job Layoff Tracker', 'Job Layoff Tracker', 'Layoff Tracker', 'Layoffs Tracker ' . gmdate('Y')),
        'description'         => $desc,
        'url'                 => $page_url,
        'keywords'            => array('AI layoffs', 'layoffs', 'layoff tracker', 'job layoff tracker', 'jobs lost to AI', 'AI job losses', 'AI layoff tracker', 'automation layoffs', 'tech layoffs', 'layoffs worldwide', 'global layoffs', 'layoffs by country', 'layoffs ' . gmdate('Y'), 'WARN notices'),
        'license'             => 'https://creativecommons.org/licenses/by/4.0/',
        'isAccessibleForFree' => true,
        'temporalCoverage'    => (function_exists('alt_live_numbers') ? alt_live_numbers()['start'] : '2015') . '-01-01/..',
        'spatialCoverage'     => array('@type' => 'Place', 'name' => 'Worldwide'),
        'dateModified'        => alt_data_date_modified(),
        'variableMeasured'    => array('company', 'job_count', 'layoff_date', 'country', 'US state', 'industry', 'AI attribution', 'source URL'),
        // Merged from the tracker template's former (duplicate) Dataset block —
        // this head emitter is now the ONE Dataset object per page.
        'measurementTechnique' => 'The tracker checks SEC EDGAR filings, official state WARN notices and EU restructuring records. It also uses reporting from reviewed news outlets.',
        'creator'             => array(
            '@type' => 'Organization',
            'name'  => 'AskTheRecruiter',
            'url'   => home_url('/'),
        ),
        'publisher'           => array(
            '@type' => 'Organization',
            'name'  => 'Ask The Recruiter Research',
            'url'   => home_url('/'),
        ),
        'isBasedOn'           => array('@type' => 'WebPage', 'name' => 'AI Layoff Tracker sources',
                                      'url' => home_url('/ai-layoff-tracker/sources/')),
        'includedInDataCatalog' => array(
            '@type' => 'DataCatalog',
            '@id'   => home_url('/') . '#tracker-catalog',
            'name'  => 'Ask The Recruiter trackers',
        ),
        'distribution'        => array(
            array('@type' => 'DataDownload', 'encodingFormat' => 'application/json', 'contentUrl' => rest_url('layoffs/v1/query')),
            array('@type' => 'DataDownload', 'encodingFormat' => 'text/csv',         'contentUrl' => admin_url('admin-post.php?action=alt_export_csv')),
            array('@type' => 'DataDownload', 'encodingFormat' => 'application/json', 'contentUrl' => admin_url('admin-post.php?action=alt_export_json')),
        ),
    );

    if ($schema['dateModified'] === null) unset($schema['dateModified']);
    echo "\n<script type=\"application/ld+json\">" . wp_json_encode($schema, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG) . "</script>\n";

    // FAQ rich results + the same Q/A rendered server-side on the page (so
    // crawlers and LLM bots see real numbers without executing JavaScript).
    $faq_schema = array(
        '@context'   => 'https://schema.org',
        '@type'      => 'FAQPage',
        'mainEntity' => array_map(function ($qa) {
            return array(
                '@type'          => 'Question',
                'name'           => $qa[0],
                'acceptedAnswer' => array('@type' => 'Answer', 'text' => $qa[1]),
            );
        }, alt_faq_items()),
    );
    echo "<script type=\"application/ld+json\">" . wp_json_encode($faq_schema, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_HEX_TAG) . "</script>\n";

    // Defer plain meta/OG tags to a dedicated SEO plugin when one is active.
    // The live page was emitting TWO og:description tags (theirs at 184 chars,
    // ours at 321) because both we and the SEO plugin wrote them - conflicting
    // signals, and crawlers just take the first, so ours was dead weight. Our
    // unique contribution is the Dataset + FAQPage JSON-LD above, which no SEO
    // plugin generates, so that always ships. Override with the filter if the
    // SEO plugin is ever configured not to emit Open Graph.
    $alt_seo_plugin = defined('WPSEO_VERSION') || defined('RANK_MATH_VERSION')
        || defined('AIOSEO_VERSION') || defined('SEOPRESS_VERSION')
        || class_exists('The_SEO_Framework\\Load');
    if (!$alt_seo_plugin) {
        echo '<meta name="description" content="' . esc_attr(alt_tracker_meta_description('')) . '">' . "\n";
    }
    if (apply_filters('alt_output_og_tags', !$alt_seo_plugin)) {
        echo '<meta property="og:type" content="website">' . "\n";
        echo '<meta property="og:title" content="' . esc_attr($title) . '">' . "\n";
        echo '<meta property="og:description" content="' . esc_attr($desc) . '">' . "\n";
        echo '<meta property="og:url" content="' . esc_url($page_url) . '">' . "\n";
        echo '<meta name="twitter:card" content="summary_large_image">' . "\n";
        echo '<meta name="twitter:title" content="' . esc_attr($title) . '">' . "\n";
        echo '<meta name="twitter:description" content="' . esc_attr($desc) . '">' . "\n";
    }
}
add_action('wp_head', 'alt_seo_head', 20);

/** SERP description for the hub. The year and sources only: no totals in snippets (owner ruling 13 Dec 2026). */
function alt_tracker_meta_description($desc) {
    if (!is_page('ai-layoff-tracker')) return $desc;
    // No totals on purpose: the page publishes two bases and a snippet figure
    // is one more number to keep in step. The year is the only figure.
    return sprintf(
        'Verified %d layoffs from SEC 8-K filings, US WARN notices and worldwide news, each with its source link. See which cuts employers attribute to AI.',
        (int) gmdate('Y'));
}
add_filter('rank_math/frontend/description', 'alt_tracker_meta_description', 20);
add_filter('wpseo_metadesc', 'alt_tracker_meta_description', 20);

/** Search title and visible heading for the tracker hub. */
function alt_tracker_title_text() {
    return 'AI Layoff Tracker: Worldwide Layoffs Tracker';
}

/**
 * The SEARCH title, with the year (hub: position 9.0, 705 impressions, 0.4% CTR
 * in the 28 days to 10 Dec; company pages at similar positions get 4 to 33%).
 * The visible H1 stays alt_tracker_title_text(). Both keep the two phrases the
 * page targets, "AI Layoff Tracker" and "Layoffs Tracker".
 */
function alt_tracker_seo_title_text() {
    return 'AI Layoff Tracker ' . gmdate('Y') . ': Worldwide Layoffs Tracker';
}

function alt_tracker_seo_title($title) {
    return is_page('ai-layoff-tracker') ? alt_tracker_seo_title_text() : $title;
}
add_filter('rank_math/frontend/title', 'alt_tracker_seo_title', 5);
add_filter('wpseo_title', 'alt_tracker_seo_title', 5);
add_filter('document_title_parts', function ($parts) {
    return is_page('ai-layoff-tracker') ? array('title' => alt_tracker_seo_title_text()) : $parts;
}, 5);
add_filter('rank_math/opengraph/facebook/og_title', 'alt_tracker_seo_title', 5);
add_filter('rank_math/opengraph/twitter/twitter_title', 'alt_tracker_seo_title', 5);
// Keep the social-card copy identical to the SERP copy.
add_filter('rank_math/opengraph/facebook/og_description', 'alt_tracker_meta_description', 20);
add_filter('rank_math/opengraph/twitter/twitter_description', 'alt_tracker_meta_description', 20);

/**
 * Is this request one of THIS tracker's pages?
 *
 * Everything below narrows on this deliberately. ONE WordPress install serves
 * both trackers and the whole blog, and the wrong og:image is a site-wide
 * default (Rank Math falls back to the site icon, a 512x512 crop, for every
 * page on the site). Fixing the default would silently restyle the sibling
 * tracker and every article. So we override per page, for our own URLs only,
 * and leave the shared default exactly as the owner set it.
 */
function alt_is_tracker_surface() {
    if (is_singular('layoffs')) return true;
    if (!is_page()) return false;
    $id = get_queried_object_id();
    if (!$id) return false;
    $path = wp_parse_url(get_permalink($id), PHP_URL_PATH);
    if (!$path) return false;
    $base = wp_parse_url(home_url('/ai-layoff-tracker/'), PHP_URL_PATH);
    return $base && 0 === strpos(trailingslashit($path), $base);
}

/**
 * The 1200x630 social card. Static by design: a rendered figure inside an image
 * is a number no cache ever refreshes, so the card carries the tracker's name
 * and its promise. The og:description carries the year and sources, no totals.
 */
function alt_social_card_url() {
    return ALT_PLUGIN_URL . 'assets/social-card.png?v=' . ALT_VERSION;
}

/**
 * Serve the real card instead of the shared 512x512 site-icon crop.
 *
 * The page already declared twitter:card=summary_large_image, so every share of
 * this tracker asked for a wide card and handed back a square icon: X and
 * LinkedIn then fall back to the small-summary layout, and the link renders as
 * a generic favicon tile.
 */
function alt_og_image($image) {
    return alt_is_tracker_surface() ? alt_social_card_url() : $image;
}
add_filter('rank_math/opengraph/facebook/og_image', 'alt_og_image', 20);
add_filter('rank_math/opengraph/facebook/og_image_secure_url', 'alt_og_image', 20);
add_filter('rank_math/opengraph/twitter/twitter_image', 'alt_og_image', 20);
add_filter('rank_math/opengraph/facebook/og_image_width', function ($w) {
    return alt_is_tracker_surface() ? 1200 : $w;
}, 20);
add_filter('rank_math/opengraph/facebook/og_image_height', function ($h) {
    return alt_is_tracker_surface() ? 630 : $h;
}, 20);
add_filter('rank_math/opengraph/facebook/og_image_type', function ($t) {
    return alt_is_tracker_surface() ? 'image/png' : $t;
}, 20);

/**
 * "Updated daily" has to be true in the metadata too.
 *
 * The page said "updated daily" four times in its own copy, and its Dataset
 * node carried a live dateModified, while the Article and WebPage nodes beside
 * it were frozen at the day the WordPress page was last hand-edited (2026-07-14)
 * and credited to a Person named "admin". The data changes on the ingest
 * schedule (see data/ingest-schedule.json); the
 * post row does not. So derive the date from the last actual write to the
 * table (alt_last_write, the same timestamp the on-page freshness label uses),
 * and attribute the page to the organisation that publishes it rather than to
 * a WordPress login name.
 *
 * Never invents a date: with no recorded write, every node is left untouched.
 */
function alt_json_ld_freshness($data, $jsonld = null) {
    if (!alt_is_tracker_surface() || !is_array($data)) return $data;
    $ts = (int) get_option('alt_last_write', 0);
    if ($ts <= 0) return $data;
    $iso = gmdate('c', $ts);

    // Prefer the site's existing Organization node so we point at one entity
    // rather than minting a competing publisher.
    $org = null;
    foreach ($data as $node) {
        if (!is_array($node) || empty($node['@type'])) continue;
        $types = (array) $node['@type'];
        if (in_array('Organization', $types, true) && !empty($node['@id'])) {
            $org = array('@id' => $node['@id']);
            break;
        }
    }
    if (null === $org) {
        // The brand, never a person or the WordPress site title (SEO audit 2026-10-12 #5).
        $org = function_exists('alt_publisher_org') ? alt_publisher_org()
             : array('@type' => 'Organization', 'name' => 'Ask The Recruiter', 'url' => 'https://asktherecruiter.com/');
    }

    foreach ($data as $key => $node) {
        if (!is_array($node) || empty($node['@type'])) continue;
        $types = (array) $node['@type'];
        if (!array_intersect($types, array('Article', 'NewsArticle', 'BlogPosting', 'WebPage', 'CollectionPage', 'ItemPage'))) {
            continue;
        }
        $data[$key]['dateModified'] = $iso;
        if (array_intersect($types, array('Article', 'NewsArticle', 'BlogPosting'))) {
            $data[$key]['author']    = $org;
            $data[$key]['publisher'] = $org;
            // The page's own publish date, never the last data write.
            if (empty($data[$key]['datePublished'])) {
                $pub = get_post_time('c', true, get_queried_object_id());
                if ($pub) $data[$key]['datePublished'] = $pub;
            }
            $data[$key]['image']     = array(
                '@type'  => 'ImageObject',
                'url'    => alt_social_card_url(),
                'width'  => 1200,
                'height' => 630,
            );
        }
    }
    return $data;
}
add_filter('rank_math/json_ld', 'alt_json_ld_freshness', 20, 2);

/** The dashboard's editorial byline is independent of the WP account and publisher.
 * Rank Math adds mainEntityOfPage at priority 99. Leave linked articles and other schema intact.
 */
function alt_dashboard_author($data) {
    if (!is_array($data) || !is_page('ai-layoff-tracker')) return $data;
    $page = home_url('/ai-layoff-tracker/') . '#webpage';
    foreach ($data as $key => $node) {
        if (!is_array($node) || ($node['@type'] ?? '') !== 'Article') continue;
        if (($node['mainEntityOfPage']['@id'] ?? '') !== $page) continue;
        $data[$key]['author'] = array('@type' => 'Organization', 'name' => 'Ask The Recruiter Editorial Team');
    }
    return $data;
}
add_filter('rank_math/json_ld', 'alt_dashboard_author', 100);


// og:updated_time is emitted from the post's modified date and was showing the
// same frozen 2026-07-14 stamp. Same source of truth as the JSON-LD above.
function alt_og_modified_time($t) {
    if (!alt_is_tracker_surface()) return $t;
    $ts = (int) get_option('alt_last_write', 0);
    return $ts > 0 ? gmdate('c', $ts) : $t;
}
add_filter('rank_math/opengraph/facebook/og_updated_time', 'alt_og_modified_time', 20);
add_filter('rank_math/opengraph/facebook/article_modified_time', 'alt_og_modified_time', 20);

/**
 * FAQ content shared by the FAQPage JSON-LD (wp_head) and the on-page FAQ
 * section (template) — one source so Google's "must match visible text" rule
 * holds. Numbers come from the live table, cached an hour.
 */
/**
 * Live headline figures (current-year job cuts + the AI-attributed subset),
 * cached an hour. Shared by the on-page FAQ and the SEO meta description so both
 * quote the SAME numbers - Google's "description must reflect the page" rule.
 */
// Declared in the PLUGIN, not a template: a template can be included more
// than once per request, and a function declaration there fatals the second
// time through (it took the press page down with a 500).
if (!function_exists('alt_country_flag')) {
/**
 * Country flag for press copy. Regional-indicator emoji, so it degrades to two
 * letters on platforms without flag glyphs (Windows) rather than to a blank box.
 * The country name is always printed alongside, so the flag is decoration and
 * never the only carrier of meaning.
 */
function alt_country_flag($country) {
    static $map = array(
        'World' => "\xF0\x9F\x8C\x90", 'Worldwide' => "\xF0\x9F\x8C\x90",
        'United States' => 'US', 'Germany' => 'DE', 'United Kingdom' => 'GB',
        'France' => 'FR', 'Canada' => 'CA', 'Australia' => 'AU', 'India' => 'IN',
        'Ireland' => 'IE', 'Netherlands' => 'NL', 'Spain' => 'ES', 'Italy' => 'IT',
        'Poland' => 'PL', 'Sweden' => 'SE', 'Norway' => 'NO', 'Denmark' => 'DK',
        'Finland' => 'FI', 'Belgium' => 'BE', 'Austria' => 'AT', 'Switzerland' => 'CH',
        'Portugal' => 'PT', 'Japan' => 'JP', 'South Korea' => 'KR', 'China' => 'CN',
        'Brazil' => 'BR', 'Mexico' => 'MX', 'Singapore' => 'SG', 'Israel' => 'IL',
        'New Zealand' => 'NZ', 'South Africa' => 'ZA', 'Nigeria' => 'NG',
        'Czechia' => 'CZ', 'Romania' => 'RO', 'Hungary' => 'HU', 'Greece' => 'GR',
    );
    $c = trim((string) $country);
    if (!isset($map[$c])) return '';
    $v = $map[$c];
    if (strlen($v) !== 2 || !ctype_upper($v)) return $v;   // already an emoji
    $flag = '';
    foreach (str_split($v) as $ch) {
        // html_entity_decode, not mb_convert_encoding(HTML-ENTITIES): that
        // idiom is deprecated on PHP 8.2+ and would emit notices on every load.
        $flag .= html_entity_decode('&#' . (127397 + ord($ch)) . ';', ENT_QUOTES, 'UTF-8');
    }
    return $flag;
}
}

function alt_live_numbers() {
    $n = get_transient('alt_faq_numbers');
    if (!is_array($n) || !isset($n['warn_year'])) {
        global $wpdb;
        $t = alt_db_table();
        $y = (int) gmdate('Y');
        // The copy built from this row says "verified ... so far": announced-tier
        // rows are excluded (the FAQ itself promises they are never mixed into
        // documented totals), and future-dated effective dates (WARN files ahead)
        // don't count toward "so far". Keeps this answer consistent with the
        // press page's documented-floor figure for the same window.
        //
        // THE BASIS THIS ANSWER IS COUNTED ON, AND WHY IT IS NOT THE PAGE'S.
        //
        // YEAR(layoff_date) is the EFFECTIVE basis and it is deliberate. The
        // tracker page this FAQ is printed on defaults to the FILING basis
        // (date_basis=notice) since 2.20.4, so these are two answers to two
        // different questions sitting inches apart. Measured live on
        // 2026-08-12, before this comment existed: this query published
        // 479,410 documented job cuts for 2026 inside FAQPage JSON-LD while the
        // cite line a few pixels below published 445,869 for the same year and
        // the same geography. 33,541 apart, 7.5 percent, both worded "so far
        // in 2026 ... worldwide", and the structured-data one is the one a
        // search engine quotes with none of the page around it.
        //
        // Two ways to close that. This is the one taken: KEEP the basis, NAME
        // it, in both places.
        //
        //  * The question is "how many layoffs have there been in <year> so
        //    far", and the plain reading of that is cuts that have happened,
        //    not notices that were filed. That is an effective-date question.
        //    Same reasoning that kept to_date_* on this basis in 2.20.11
        //    instead of moving it along with the default.
        //  * These figures are also the press page's and the report page's
        //    documented floor for the same window, and 2.20.11 pinned those
        //    surfaces' receipt links to date_basis=effective for exactly that
        //    reason. Moving this one alone would put the structured data on a
        //    third footing rather than a shared one.
        //  * This function has no WP_REST_Request to take a basis from. It is
        //    an hour-long transient rendered into the head. "Follow the page
        //    default" would mean following a constant that has already moved
        //    once, silently changing a published, search-quoted number with no
        //    label to explain the move. A basis written down here changes only
        //    when somebody edits here.
        //
        // So the SQL stays and alt_faq_items() states the basis in the answer
        // text, in the same words the hero and the cite line use, and says the
        // page's own totals answer the other question.
        // railway/tests/test_date_basis_default.py section 4b derives the label
        // from THIS column, so the words cannot outlive a change to the SQL.
        $row = $wpdb->get_row($wpdb->prepare(
            "SELECT COUNT(*) entries, COALESCE(SUM(job_count),0) jobs,
                    COALESCE(SUM(CASE WHEN ai_explicit=1 THEN job_count END),0) ai_jobs
             FROM $t WHERE superset_of = 0 AND announced = 0
               AND YEAR(layoff_date) = %d AND layoff_date <= %s",
            $y, gmdate('Y-m-d')));
        // THE SAME WINDOW ON THE PAGE'S OWN BASIS, for the meta description's
        // floor and for nothing else.
        //
        // The FAQ answers an effective-date question and says so (above). The
        // SERP description makes a LOOSER claim, "N+ jobs cut in <year>", with
        // no room in 155 pixels to name a basis, so the only thing that keeps
        // it honest is being a floor under every figure a reader can see on the
        // page. Rounding down 10,000 was doing that against the FAQ's number
        // only. On 2026-08-12 the effective to-date figure was 479,410 and the
        // filed one 445,869: floor-of-479,410 is 470,000, which is ABOVE the
        // cite line. Nothing enforced the gap and nothing measured it.
        //
        // So the same window is measured on both bases here, in the same hour
        // transient (one extra indexed COUNT per hour, and the description then
        // floors on the smaller). COALESCE(announcement_date, layoff_date) is
        // alt_db_date_col()'s 'notice' expression written out: this file cannot
        // call it without a WP_REST_Request, and a hand-typed copy of a date
        // basis is the exact defect 2.20.11 and 2.20.12 were both about, so it
        // is named here and pinned by test_date_basis_default.py section 4b.
        $row_filed = $wpdb->get_row($wpdb->prepare(
            "SELECT COUNT(*) entries, COALESCE(SUM(job_count),0) jobs,
                    COALESCE(SUM(CASE WHEN ai_explicit=1 THEN job_count END),0) ai_jobs
             FROM $t WHERE superset_of = 0 AND announced = 0
               AND YEAR(COALESCE(announcement_date, layoff_date)) = %d
               AND layoff_date <= %s",
            $y, gmdate('Y-m-d')));
        // MIN(layoff_date) is guarded against the sentinel/zero dates that a bad
        // parse can leave behind, so the published coverage start is a real event.
        $all = $wpdb->get_row(
            "SELECT COUNT(*) entries,
                    MIN(CASE WHEN layoff_date > '2000-01-01' THEN layoff_date END) min_date
             FROM $t WHERE superset_of = 0");
        // Coverage counts are NOT recomputed here. This function used to run
        // its own COUNT(DISTINCT country) and COUNT(DISTINCT state) over every
        // row, which produced 58 countries (the "Multiple countries" bucket is
        // not a country) and 50 states (that is every state appearing in ANY
        // row, while the sentence quoting it is about WARN notices). Both went
        // out inside FAQPage JSON-LD. One helper owns these two numbers now.
        $cov = alt_coverage_counts();
        // Two more facts for the FAQ, same cache, same effective-date window as
        // the year figure above: WARN notices dated this year, and this
        // calendar month so far. A partial month is said to be partial by the
        // "as of" date in the sentence that quotes it.
        $warn_year = (int) $wpdb->get_var($wpdb->prepare(
            "SELECT COUNT(*) FROM $t WHERE source_type = 'warn' AND superset_of = 0
               AND announced = 0 AND YEAR(layoff_date) = %d AND layoff_date <= %s",
            $y, gmdate('Y-m-d')));
        $month = $wpdb->get_row($wpdb->prepare(
            "SELECT COUNT(*) entries, COALESCE(SUM(job_count),0) jobs
             FROM $t WHERE superset_of = 0 AND announced = 0
               AND YEAR(layoff_date) = %d AND MONTH(layoff_date) = %d AND layoff_date <= %s",
            $y, (int) gmdate('n'), gmdate('Y-m-d')));
        $n = array(
            'y'         => $y,
            'entries'   => $row ? (int) $row->entries : 0,
            'jobs'      => $row ? (int) $row->jobs : 0,
            'ai_jobs'   => $row ? (int) $row->ai_jobs : 0,
            // The same window counted on the page's own basis. Used ONLY as the
            // meta description's floor; no visible copy quotes these, because a
            // second unlabelled total is the defect, not the fix.
            'jobs_filed'    => $row_filed ? (int) $row_filed->jobs : 0,
            'ai_jobs_filed' => $row_filed ? (int) $row_filed->ai_jobs : 0,
            'all'       => $all ? (int) $all->entries : 0,
            'warn_year'    => $warn_year,
            'month_entries' => $month ? (int) $month->entries : 0,
            'month_jobs'    => $month ? (int) $month->jobs : 0,
            'month_label'   => gmdate('F Y'),
            'asof'          => gmdate('j F Y'),
            'countries' => (int) $cov['countries'],
            'states'    => (int) $cov['states'],
            // The dataset actually reaches back to 2002; every surface used to
            // hardcode 2015, understating our own coverage by 13 years and
            // ~18,000 events. Derive it instead of asserting it.
            'start'     => ($all && $all->min_date) ? substr($all->min_date, 0, 4) : '2015',
        );
        set_transient('alt_faq_numbers', $n, HOUR_IN_SECONDS);
    }
    return $n;
}

function alt_faq_items() {
    $n = alt_live_numbers();
    $f = function ($v) { return number_format((float) $v); };
    return array(
        array('What is the AI Layoff Tracker?',
            'A free, continuously updated layoff tracker covering documented job cuts worldwide across all industries and causes. It flags which layoffs companies explicitly attribute to AI or automation. Every entry links to the source it came from: a SEC 8-K filing, a US state WARN notice, or a named news outlet with the exact quote. A filing and a WARN notice are primary sources; a news report is not, and it is labelled as a source report rather than dressed up as one.'),
        // The basis wording here is not decoration. This answer is the one that
        // ships as FAQPage JSON-LD, and a search engine quotes it with none of
        // the page around it, so it has to carry its own basis the way the
        // hero, the cite line and the at-a-glance board carry theirs. Both
        // phrases are byte-identical to the ones the rest of the page writes
        // ("counted by effective date" is BASIS_COPY.effective.headline in
        // layoffs.js; "counted by notice date" is $alt_hero_basis in
        // page-tracker.php), and "not meant to match" is the board footnote's
        // wording for the same situation. See alt_live_numbers() for why this
        // figure stayed on the effective basis and what the gap measured.
        array('How many layoffs have there been in ' . $n['y'] . ' so far?',
            'So far in ' . $n['y'] . ' the tracker holds ' . $f($n['entries']) . ' documented layoff entries totaling ' . $f($n['jobs']) . ' job cuts worldwide, counted by effective date: the day each cut takes effect, with anything dated later than today left out. Companies cited AI as the cause of ' . $f($n['ai_jobs']) . ' of those cuts. The totals on the tracker page itself are counted by notice date by default, which is a different question and a different number for the same year, so the two are not meant to match; the date basis switch on the page moves between them. Totals update daily as new filings and reports are verified. In ' . $n['month_label'] . ' the tracker holds ' . $f($n['month_jobs']) . ' documented job cuts across ' . $f($n['month_entries']) . ' entries as of ' . $n['asof'] . ', counted by effective date.',
            array(array('ai-layoffs-' . $n['y'] . '/', 'The ' . $n['y'] . ' AI layoffs page &rarr;'),
                  array('ai-layoff-tracker/report/' . gmdate('Y-m') . '/', 'The ' . $n['month_label'] . ' layoffs report &rarr;'))),
        array('Where does the layoff data come from?',
            'Four kinds of sources. SEC 8-K filings, searched ' . (alt_ingest_cadence_phrase() ?: 'on a fixed schedule') . '. Official WARN notices from ' . alt_warn_states_phrase() . ', imported daily with no AI processing: ' . $f($n['warn_year']) . ' WARN notices dated ' . $n['y'] . ' so far, as of ' . $n['asof'] . ', each listed by state with its official source link in the US WARN registry. The European Restructuring Monitor, Eurofound\'s per-company database of announced restructuring across the EU27, Norway and historically the UK, which its national correspondents compile from media reports rather than from government filings (imported daily and credited to Eurofound; because these are announcement-stage figures, they feed the separately labeled "Announced" tier and never the documented totals). And worldwide press coverage in 65+ languages through the GDELT news index plus Google News, read across 45 national editions. The dataset spans ' . $n['start'] . ' to the present across ' . $f($n['countries']) . ' countries, ' . $f($n['all']) . ' entries in total.',
            array('ai-layoff-tracker/us-warn-registry/', 'See the US WARN registry &rarr;')),
        array('What sources do you use?',
            'Official government filings and legally required notices first: every SEC 8-K/6-K filing and official WARN mass-layoff notices from ' . alt_warn_states_phrase() . ' (each a live link on our Data Sources page). For the EU we read Eurofound\'s European Restructuring Monitor, an EU agency database compiled by national correspondents from media reports rather than from the confidential notifications employers file with labour authorities. Worldwide, we add named news coverage in 65+ languages. The GDELT news index is read against an editorially maintained trusted-outlet allowlist. The Google News editions carry no allowlist, so the outlet is whichever publication Google News named, and the entry cites that report. Nothing is estimated; every number links back to one of these. The Data Sources page lists each one, with links to check the raw source yourself.',
            array('ai-layoff-tracker/sources/', 'See the full Data Sources page &rarr;')),
        array('How is this different from other layoff trackers?',
            'Announcement surveys count corporate intentions on the day of the announcement. This job layoff tracker counts what has a verifiable document or quoted primary source behind it, so it is a documented floor rather than an estimate. Announcement-stage cuts are also tracked, but in a separately labeled tier that is never mixed into the documented totals.'),
        array('Why is our number different from other layoff trackers?',
            'Three reasons, and all of them point toward a number you can check. First, we require a document behind every row, so a cut with no filing and no named report never enters the total. Second, we are deliberately conservative and land within about 10 percent of independent WARN trackers, so our figure is a floor you can trust rather than a high estimate. Third, we never inflate a total by counting a company-wide headcount on every state filing: when one notice lists a nationwide figure, we count only the jobs in that state, so one layoff is never summed several times. A tracker reporting several times higher is usually doing exactly that.'),
        array('What if a source only says "up to" a number?',
            'We record the figure the source states and keep its qualifying words with the entry, because inventing a lower number would be a guess and dropping the entry would hide a real cut. So a report of "up to 600 roles" is stored as 600 with that wording retained, which makes it a ceiling rather than a measured total. This is the one place our figures can read high, so we name it rather than bury it. Where a source gives a true range ("400 to 500"), we take the lower bound and keep the upper bound in the data as well.'),
        array('How do you check your own accuracy?',
            'By auditing ourselves against our own sources. Every month an automated audit draws a random, stratified sample of published entries and re-opens every cited source to confirm the company, the number and the date. Entries from official filings and notices consistently match exactly; anything that fails is corrected or removed, usually the same day, and the correction is disclosed in the log below. The latest audit result is always published live on the Tracker Health page, so the number you see there is current, not a snapshot.',
            array('ai-layoff-tracker/ai-tracker-health/', 'See the latest audit result &rarr;')),
        array('Can journalists and researchers use this data?',
            'Yes, free with attribution to asktherecruiter.com (CC BY 4.0). Filtered or full CSV and JSON downloads are on the page, and a public REST API serves the same data. Corrected entries are publicly flagged, and every correction to published figures is disclosed in the on-page corrections log.'),
        array('How often is the tracker updated?',
            'Continuously. News and SEC filings are collected ' . (alt_ingest_cadence_phrase() ?: 'on a fixed schedule') . (alt_ingest_times_label() ? ' (' . alt_ingest_times_label() . ')' : '') . '; official WARN notices and Eurofound ERM records import daily; and the daily summary, stats, charts and table read live data on every page load. The Tracker Health page shows every collector\'s latest run in real time.'),
        array('What is the difference between "documented" and "announced" job cuts?',
            'Documented cuts have a filing or independently reported source behind them: a WARN notice, an SEC filing, or a named outlet\'s report of cuts taking place. Announced cuts are company plans reported at announcement stage, tracked in their own labeled tier and never mixed into the documented totals, because announced plans can shrink, stretch over years, or partially happen through attrition.'),
        array('How do I report an error?',
            'Use the contact page and corrections get priority. Every entry links to the source it came from, so you can check any number against the document or report behind it.'),
    );
}

/**
 * THE coverage counts. Every surface that publishes "N countries" or "N US
 * states" reads this function and nothing else.
 *
 * Why it is written down: the same two claims used to be computed in three
 * places and all three disagreed on the live page. The FAQ (and the FAQPage
 * JSON-LD built from it, so this shipped as structured data) said WARN notices
 * came from 50 US states, because it counted DISTINCT state over EVERY row
 * including news and SEC entries, which is not a WARN claim at all. The
 * methodology block said "48 US states and DC" by counting the configured
 * register map, whose 48 keys ALREADY include DC, so DC was counted twice and
 * no such 48th state exists. The coverage ribbon said 47, from this function,
 * which is the only one of the three that measures what the sentence claims:
 * jurisdictions that have actually produced WARN rows.
 *
 * Countries excludes the "Multiple countries" bucket, which is a placeholder
 * for events we could not localise, not a place.
 *
 * Fields:
 *   countries  real countries present in the data
 *   states     WARN jurisdictions with data, DC included (the ribbon figure)
 *   us_states  the same, minus DC, so copy can say "N states and DC" honestly
 *   dc         whether DC is among them
 *   first      earliest event date, for the coverage ribbon
 * Cached an hour; the write path drops the transient on ingest.
 */
/**
 * The year the tracker opens on. The current site year, except in January,
 * when the new year is nearly empty: it opens on the year just ended (shown
 * as the full year) and the new year is shown beside it as "so far". From 1
 * February it switches to the current year with no manual step.
 */
function alt_headline_year($year = null, $month = null) {
    $y = $year === null ? (int) current_time('Y') : (int) $year;
    $m = $month === null ? (int) current_time('n') : (int) $month;
    return ($m === 1) ? $y - 1 : $y;
}

function alt_coverage_counts() {
    $c = get_transient('alt_coverage_counts');
    // isset() guard: a transient written before a field existed must recompute
    // rather than hand a surface an empty value for up to an hour.
    if (is_array($c) && isset($c['first']) && isset($c['us_states'])) return $c;
    global $wpdb;
    $t = alt_db_table();
    $countries = (int) $wpdb->get_var(
        "SELECT COUNT(DISTINCT country) FROM $t WHERE country <> '' AND country <> 'Multiple countries'");
    $states = (int) $wpdb->get_var(
        "SELECT COUNT(DISTINCT state) FROM $t WHERE source_type = 'warn' AND state <> ''");
    // DC is a WARN jurisdiction but not a state, and the difference is the
    // whole reason the old "48 US states and DC" line was wrong. Derive it.
    $dc = 'DC' === (string) $wpdb->get_var(
        "SELECT state FROM $t WHERE source_type = 'warn' AND state = 'DC' LIMIT 1");
    // First record date for the coverage ribbon. Derived, never typed; the
    // same date bound alt_db_valid_date enforces on the way in.
    $first = (string) $wpdb->get_var(
        "SELECT MIN(layoff_date) FROM $t WHERE layoff_date IS NOT NULL");
    $c = array(
        'countries' => $countries,
        'states'    => $states,
        'us_states' => max(0, $states - ($dc ? 1 : 0)),
        'dc'        => $dc,
        'first'     => $first,
    );
    set_transient('alt_coverage_counts', $c, HOUR_IN_SECONDS);
    return $c;
}

/**
 * The WARN coverage claim as a sentence fragment, so no surface has to
 * reassemble it and get the DC arithmetic wrong again. Returns e.g.
 * "46 US states and DC" (or plain "N US states" if DC ever drops out).
 */
function alt_warn_states_phrase() {
    $c = alt_coverage_counts();
    if (!empty($c['dc'])) {
        return number_format_i18n((int) $c['us_states']) . ' US states and DC';
    }
    return number_format_i18n((int) $c['states']) . ' US states';
}

/**
 * Render single layoff entries (/blog/layoff/{company}-{date}) with the plugin's
 * own template so each event has a clean, citable permalink page.
 */
function alt_single_template($template) {
    if (is_singular('layoffs')) {
        $custom = ALT_PLUGIN_DIR . 'templates/single-layoff.php';
        if (file_exists($custom)) {
            return $custom;
        }
    }
    return $template;
}
add_filter('single_template', 'alt_single_template');

/**
 * Small admin page (Tools → AI Layoff Tracker) showing the API key the
 * Railway pipeline authenticates with, plus entry counts.
 */
function alt_register_admin_page() {
    add_management_page(
        'AI Layoff Tracker',
        'AI Layoff Tracker',
        'manage_options',
        'alt-settings',
        'alt_render_admin_page'
    );
}
add_action('admin_menu', 'alt_register_admin_page');

// Site-admin QoL (2026-07-27): Complianz ("Website Scan") and Rank Math ("SEO
// Details") each add a wide column to the Posts list (edit.php). Under the core
// table-layout:auto they steal all the horizontal space and squeeze the Title
// column until it wraps one word per line. A hard min-width floor on Title is
// the robust lever - the browser can never shrink it below that - plus a cap on
// the two heavy plugin columns. Scoped to admin_head-edit.php ONLY, so it can
// never affect the front end or any other admin screen. Pure CSS, no markup.
add_action('admin_head-edit.php', 'alt_fix_posts_list_column_widths');
function alt_fix_posts_list_column_widths() {
    echo '<style id="alt-posts-list-fix">'
        . '.wp-list-table .column-title{min-width:220px;width:24%;}'
        . '.wp-list-table .column-title a.row-title{word-break:normal;overflow-wrap:anywhere;}'
        . '.wp-list-table .column-cmplz_scan,'
        . '.wp-list-table .column-rank_math_seo_details{max-width:120px;overflow:hidden;text-overflow:ellipsis;}'
        . '</style>';
}

function alt_render_admin_page() {
    if (!current_user_can('manage_options')) return;

    if (isset($_POST['alt_regenerate_key']) && check_admin_referer('alt_regenerate_key')) {
        update_option('alt_api_key', bin2hex(random_bytes(32)), false);
        echo '<div class="notice notice-success"><p>New API key generated. Update WP_API_KEY in Railway.</p></div>';
    }

    $key   = alt_get_api_key();
    $count = wp_count_posts('layoffs');
    $total = isset($count->publish) ? (int) $count->publish : 0;
    ?>
    <div class="wrap">
        <h1>AI Layoff Tracker</h1>
        <p><strong><?php echo esc_html(number_format_i18n($total)); ?></strong> published layoff entries.</p>
        <h2>Pipeline API key</h2>
        <p>Copy this value into the Railway environment variable <code>WP_API_KEY</code>.
           Requests must send it in the <code>X-Layoff-API-Key</code> header.</p>
        <input type="text" readonly class="regular-text code" style="width:520px"
               value="<?php echo esc_attr($key); ?>" onfocus="this.select();">
        <?php if (defined('AI_LAYOFF_API_KEY') && AI_LAYOFF_API_KEY) : ?>
            <p><em>Note: <code>AI_LAYOFF_API_KEY</code> is defined in wp-config.php and overrides the stored option.</em></p>
        <?php endif; ?>
        <form method="post" style="margin-top:12px;">
            <?php wp_nonce_field('alt_regenerate_key'); ?>
            <button type="submit" name="alt_regenerate_key" value="1" class="button"
                    onclick="return confirm('Regenerate the key? The Railway pipeline will stop authenticating until WP_API_KEY is updated.');">
                Regenerate key
            </button>
        </form>
        <h2>Endpoints</h2>
        <ul style="list-style:disc;padding-left:20px;">
            <li><code>POST <?php echo esc_html(rest_url('layoffs/v1/add')); ?></code> (key required)</li>
            <li><code>GET <?php echo esc_html(rest_url('layoffs/v1/check-duplicate')); ?></code> (key required)</li>
            <li><code>GET <?php echo esc_html(rest_url('layoffs/v1/all')); ?></code> (public)</li>
            <li><code>GET <?php echo esc_html(rest_url('layoffs/v1/stats')); ?></code> (public)</li>
            <li><code>GET <?php echo esc_html(rest_url('layoffs/v1/company/{name}')); ?></code> (public)</li>
        </ul>
    </div>
    <?php
}
