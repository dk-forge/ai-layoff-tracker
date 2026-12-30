"""The blog look is switchable (on by default, option off = old look), light-only, scoped to blog pages and readable."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "wordpress-plugin/ai-layoff-tracker"
CSS = (PLUGIN / "assets/blog-look-2027.css").read_text()
PHP = (PLUGIN / "includes/blog-look-2027.php").read_text()
MAIN = (PLUGIN / "ai-layoff-tracker.php").read_text()


class BlogLook2027(unittest.TestCase):
    def test_it_is_on_unless_the_option_is_off(self):
        self.assertIn("get_option('alt_blog_look_2027', 'on') !== 'off'", PHP)
        self.assertIn("$_GET['bloglook'] === '2027'", PHP)
        self.assertIn("if (!alt_blog_look_2027_on()) return;", PHP)  # no stylesheet when off

    def test_only_blog_pages_get_it(self):
        self.assertIn("is_singular('post')", PHP)
        self.assertNotIn("alt_look_2027_is_tracker_page", PHP)

    def test_the_include_is_guarded(self):
        self.assertRegex(MAIN, r"is_readable\(\$alt_blog_look_2027\)")

    def test_every_rule_is_behind_a_light_selector(self):
        # the stylesheet is the same rules twice: light by media query, light by explicit theme
        for line in CSS.splitlines():
            m = re.match(r"^(html[^{]*)\{", line)
            if m:
                self.assertTrue('data-theme="dark"' in m.group(1) or 'data-theme="light"' in m.group(1), line[:80])
        # dark is only touched for the front-page hero (red phrase on a tinted background); nothing else
        for blk in re.findall(r"@media \(prefers-color-scheme: dark\) \{(.*?)\n\}\n", CSS, re.S):
            for line in blk.splitlines():
                if line.startswith("html"):
                    self.assertIn("section.wp-block-group.alignfull:first-child", line)
        for line in CSS.splitlines():
            if line.startswith('html[data-theme="dark"]') or line.startswith('html:not([data-theme="light"])'):
                self.assertIn("section.wp-block-group.alignfull:first-child", line)

    def test_it_changes_no_content(self):
        self.assertIsNone(re.search(r"(?<![\w-])content:", CSS))
        hidden = [l for l in CSS.splitlines()
                  if "display: none" in l and ":empty" not in l and ".atr-nav-newsletter" not in l]  # only the new menu item gives way
        self.assertEqual(hidden, [])  # nothing is hidden except an empty list

    def test_nothing_traps_the_fixed_phone_menu(self):
        # backdrop-filter, filter or transform on an ancestor of the header makes the full-screen
        # menu overlay (position: fixed) collapse into the header box (bug found live 2026-12-29)
        self.assertNotIn("backdrop-filter", CSS)
        self.assertIsNone(re.search(r"(?<![\w-])(filter|transform|perspective|will-change):", CSS))

    def test_header_hooks_of_the_dashboard_bar_are_not_redefined(self):
        for hook in ("atr-nav-phone-only", "atr-has-community", "data-alt-phone-menu"):
            self.assertNotIn(hook, CSS)

    def test_front_headline_swap_is_exact_and_goes_back_with_the_switch(self):
        self.assertIn("'Resume drafts adapted to every job.' => 'Tailor your resume for <em class=\"alt-hero-em\">the job you want.</em>'", PHP)
        self.assertIn("'Tailor your resume for the job you want.' => 'Tailor your resume for <em class=\"alt-hero-em\">the job you want.</em>'", PHP)
        self.assertNotIn("Check my resume", PHP)  # /check-my-match is still not live
        self.assertIn("(is_front_page() || is_home()) || !alt_blog_look_2027_on()", PHP)
        self.assertIn("core/heading", PHP)
        self.assertNotIn("href", PHP.split("function alt_blog_look_2027_front_copy()")[1].split("function alt_blog_look_2027_front_copy_filter")[0])  # link untouched


    def test_front_button_says_what_it_does_and_goes_to_the_free_match_check(self):
        fn = PHP.split("function alt_blog_look_2027_front_button_filter")[1].split("add_filter('render_block', 'alt_blog_look_2027_front_button_filter'")[0]
        self.assertIn("'core/button'", fn)
        self.assertIn("(is_front_page() || is_home()) || !alt_blog_look_2027_on()", fn)
        self.assertIn("/resume-score", fn)
        self.assertIn(">See my match score</a>", fn)
        self.assertNotIn("check-my-match", fn)

    def test_flag_file_is_a_second_way_off_and_outside_the_plugin_folder(self):
        wf = (ROOT / ".github/workflows/blog-look-switch.yml").read_text()
        self.assertIn("uploads/alt-switches/blog-look-off", PHP)
        self.assertIn("uploads/alt-switches/blog-look-off", wf)
        self.assertIn("if (alt_blog_look_2027_flag_off()) return false;", PHP)
        self.assertNotIn("plugins/ai-layoff-tracker/blog-look-off", wf)  # the deploy mirrors with --delete
        self.assertIn("workflow_dispatch", wf)
        self.assertNotIn("${{ inputs.state }}", wf.split("run: |")[1])  # input only reaches the shell through env


    def test_flag_flip_flushes_page_caches_and_the_check_rejects_failed_fetches(self):
        wf = (ROOT / ".github/workflows/blog-look-switch.yml").read_text()
        self.assertIn("alt_blog_look_2027_flush_on_flip", PHP)
        self.assertIn("wp_cache_clear_cache", PHP)
        self.assertIn("curl -s --fail", wf)
        self.assertNotIn("|| true)\"", wf.split("Check the live blog front page")[1])
        self.assertIn("wp-site-blocks", wf)
        self.assertIn("cb=$RANDOM", wf)

    def test_menu_newsletter_item_runs_after_the_header_script_and_only_scrolls_to_the_footer(self):
        js = (ROOT / "wordpress-plugin/ai-layoff-tracker/assets/blog-newsletter-link.js").read_text()
        self.assertIn("data-alt-newsletter-link", js)
        self.assertIn("#atr-newsletter", js)
        for banned in ("fetch(", "XMLHttpRequest", "localStorage", "data-alt-phone-menu", "data-alt-jobs-link"):
            self.assertNotIn(banned, js)
        self.assertIn("array('alt-header-dashboard-link')", PHP)
        self.assertIn("if (!alt_blog_look_2027_on()) return;", PHP.split("newsletter_link_enqueue")[1])
        self.assertIn('id="atr-newsletter"', (ROOT / "wordpress-plugin/ai-layoff-tracker/includes/site-footer.php").read_text())

    def test_new_covers_are_off_by_default_outside_the_plugin_folder_and_never_touch_the_share_image(self):
        php = (ROOT / "wordpress-plugin/ai-layoff-tracker/includes/blog-covers-2027.php").read_text()
        wf = (ROOT / ".github/workflows/blog-covers.yml").read_text()
        self.assertIn("uploads/alt-covers/enabled", php)
        self.assertIn("if (!alt_blog_covers_2027_flag_on()) return $html;", php)
        self.assertIn("alt_blog_look_2027_on()", php)
        self.assertIn("post_thumbnail_html", php)
        for banned in ("og:image", "wpseo", "rank_math", "update_post_meta", "set_post_thumbnail"):
            self.assertNotIn(banned, php)
        self.assertIn("uploads/alt-covers", wf)
        self.assertNotIn("plugins/ai-layoff-tracker/alt-covers", wf)
        self.assertNotIn("--reverse --delete", wf)
        self.assertNotIn(" --delete ", wf.split("COMMON=")[1])
        self.assertNotIn("${{ inputs.action }}", wf.split("run: |")[1])  # input reaches the shell through env only
        self.assertIn("curl -s --fail", wf)
        self.assertNotIn("include-glob", wf)  # filter order is easy to get wrong; a copy folder holds only the PNGs
        self.assertIn("cp blog-covers/*.png covers-upload/", wf)
        enable = wf.split("enable)")[1].split("disable)")[0]
        self.assertNotIn("mkdir", enable)  # lftp exits 1 on a folder that exists, even with -p (run 52659863003); upload makes it
        ids = {"12014", "12011", "12008", "11291", "11288", "11285", "11306", "11303", "11300", "14984",
               "14111", "14110", "11336", "11333", "11330", "14052", "11351", "11348"}  # the 18 on the front page (Dk 2026-12-30)
        have = {f.stem for f in (ROOT / "blog-covers").glob("*.png")}
        self.assertEqual(have, ids)
        for f in ids:  # real 1200x675 PNGs
            head = (ROOT / "blog-covers" / (f + ".png")).read_bytes()[:24]
            self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(int.from_bytes(head[16:20], "big"), 1200)
            self.assertEqual(int.from_bytes(head[20:24], "big"), 675)
        for f in ("reader_freshness", "blog_read_cache", "authenticated_blog_reads"):
            self.assertIn(f"railway/{f}.py", wf)

    def test_purge_step_checkout_holds_every_module_reader_freshness_imports(self):
        wf = (ROOT / ".github/workflows/blog-look-switch.yml").read_text()
        for f in ("reader_freshness", "blog_read_cache", "authenticated_blog_reads"):
            self.assertIn(f"railway/{f}.py", wf)


if __name__ == "__main__":
    unittest.main()


class CoverShareImage(unittest.TestCase):
    SRC = (ROOT / "wordpress-plugin/ai-layoff-tracker/includes/blog-covers-share-2027.php").read_text()
    MAIN = (ROOT / "wordpress-plugin/ai-layoff-tracker/ai-layoff-tracker.php").read_text()

    def test_share_image_follows_the_cover_only_on_one_post_with_a_file_and_the_flag(self):
        self.assertIn("is_singular('post')", self.SRC)
        self.assertIn("alt_blog_look_2027_on()", self.SRC)  # look off also restores the old share image
        self.assertIn("alt_blog_covers_2027_flag_on()", self.SRC)  # same flag: disable brings the old share image back
        self.assertIn("file_exists($file)", self.SRC)
        for f in ("rank_math/opengraph/' . $alt_net . '/image", "twitter_image", "og:image:width", "og:image:height", "og:image:type"):
            self.assertIn(f, self.SRC)

    def test_it_never_writes_data_or_touches_structured_data(self):
        for banned in ("update_post_meta", "set_post_thumbnail", "rank_math/snippet", "ld+json", "wpseo"):
            self.assertNotIn(banned, self.SRC)

    def test_it_is_loaded_guarded_from_the_main_file(self):
        self.assertIn("is_readable($alt_blog_covers_share_2027)", self.MAIN)

