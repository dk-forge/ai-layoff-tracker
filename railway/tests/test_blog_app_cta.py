"""The "Check your resume" box at the end of every blog article (owner request 2026-12-26).

Pinned, each for a reason that fails silently otherwise:
- the box is appended to a single post and nowhere else, once per request;
- a post that already links the free match check in the last 30% of its body keeps
  that button and gets no second box;
- the link goes to the public /resume-score with the blog tags and
  utm_content=post_end_box, and never carries an account or invite parameter;
- the copy claims only "free" (no time, no score promise), has no em dash or "!";
- every colour passes AA, recomputed here from the shipped CSS.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "wordpress-plugin" / "ai-layoff-tracker"
MAIN = PLUGIN / "ai-layoff-tracker.php"
INC = PLUGIN / "includes" / "blog-app-cta.php"
CSS = PLUGIN / "assets" / "blog-app-cta.css"


def _run_php(body, singular=True, loop=True, excerpt=False, slug="resume-tips", cats="job-search"):
    main = MAIN.read_text(encoding="utf-8")
    const = re.search(r"define\('ALT_RESUME_CTA_DEFAULT_BASE', '[^']*'\);", main).group(0)
    base = re.search(r"\nfunction alt_resume_cta_base\s*\(.*?\n\}", main, re.S).group(0)
    inc = INC.read_text(encoding="utf-8").replace("<?php", "", 1).replace("if (!defined('ABSPATH')) exit;", "")
    runner = (
        "<?php\n" + const + "\n"
        "define('ALT_VERSION', 'test'); define('ALT_PLUGIN_DIR', '/nonexistent/'); define('ALT_PLUGIN_URL', 'https://x/');\n"
        "function get_option($k, $d = false) { return $d; }\n"
        "function apply_filters($n, $v) { return $v; }\n"
        "function add_action() {}\nfunction add_filter() {}\n"
        "function is_admin() { return false; }\nfunction is_feed() { return false; }\nfunction is_embed() { return false; }\n"
        "function doing_filter($f) { return " + ("true" if excerpt else "false") + "; }\n"
        "function is_singular($t) { return " + ("true" if singular else "false") + "; }\n"
        "function in_the_loop() { return " + ("true" if loop else "false") + "; }\n"
        "function is_main_query() { return true; }\n"
        "function get_the_ID() { return 1; }\n"
        "function get_post_field($f, $id) { return '" + slug + "'; }\n"
        "function has_category($c, $id) { return count(array_intersect((array) $c, explode(',', '" + cats + "'))) > 0; }\n"
        "function esc_url($s) { return htmlspecialchars($s, ENT_QUOTES); }\n"
        "function wp_http_validate_url($u) { return filter_var($u, FILTER_VALIDATE_URL) ? $u : false; }\n"
        "function add_query_arg($a, $u, $url = null) { return $u . (strpos($u, '?') === false ? '?' : '&') . http_build_query($a); }\n"
        + base + "\n" + inc + "\n" + body)
    with tempfile.NamedTemporaryFile("w", suffix=".php", delete=False) as fh:
        fh.write(runner)
    try:
        p = subprocess.run(["php", fh.name], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(fh.name)
    assert p.returncode == 0, p.stderr + p.stdout
    return p.stdout


def _lum(h):
    h = h.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _ratio(a, b):
    hi, lo = sorted([_lum(a), _lum(b)], reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@unittest.skipUnless(shutil.which("php"), "UNKNOWN, NOT RUN: php not installed")
class TheBox(unittest.TestCase):
    BODY = "<p>" + "Advice. " * 80 + "</p>"

    def test_post_gets_one_box_with_the_tagged_free_check_link(self):
        out = _run_php("echo alt_blog_app_cta_append('" + self.BODY + "') . alt_blog_app_cta_append('" + self.BODY + "');")
        self.assertEqual(out.count('data-alt="blog-app-cta"'), 1)
        self.assertIn("Check your resume against a real job ad, free", out)
        (href,) = re.findall(r'href="([^"]+)"', out)
        parts = urllib.parse.urlsplit(href.replace("&amp;", "&"))
        self.assertEqual((parts.netloc, parts.path), ("asktherecruiter.com", "/resume-score"))
        q = dict(urllib.parse.parse_qsl(parts.query))
        self.assertEqual(q, {"utm_source": "blog-resume-tips", "utm_medium": "blog-resume-tips",
                             "utm_campaign": "blog-resume-tips", "utm_content": "post_end_box"})
        self.assertIn('/brand/roo-point.png', out)
        self.assertIn('alt=""', out)

    def test_no_box_off_a_single_post_or_outside_the_article(self):
        for kw in ({"singular": False}, {"loop": False}, {"excerpt": True}):
            out = _run_php("echo alt_blog_app_cta_append('" + self.BODY + "');", **kw)
            self.assertNotIn("blog-app-cta", out, kw)

    def test_only_job_hunting_categories_get_the_box(self):
        data = _run_php("echo alt_blog_app_cta_append('" + self.BODY + "');", cats="career-growth")
        self.assertNotIn("blog-app-cta", data)
        mixed = _run_php("echo alt_blog_app_cta_append('" + self.BODY + "');", cats="career-growth,resume-writing")
        self.assertIn('data-alt="blog-app-cta"', mixed)

    def test_a_post_with_its_own_button_near_the_end_keeps_one_call_to_action(self):
        own = self.BODY + '<a href="https://asktherecruiter.com/resume-score?utm_content=post_cta">Check my match score</a>'
        out = _run_php("echo alt_blog_app_cta_append('" + own + "');")
        self.assertNotIn("blog-app-cta", out)
        early = '<a href="https://asktherecruiter.com/resume-score?utm_content=post_cta">x</a>' + self.BODY * 3
        out = _run_php("echo alt_blog_app_cta_append('" + early + "');")
        self.assertIn('data-alt="blog-app-cta"', out)

    def test_copy_has_no_banned_characters_or_promises(self):
        out = _run_php("echo alt_blog_app_cta_html('resume-tips');")
        text = re.sub(r"<[^>]+>", " ", out)
        for bad in ("\u2014", "\u2013", "!", "minute", "guarantee", "instant"):
            self.assertNotIn(bad, text)
        self.assertNotIn("invite", out.lower())
        self.assertEqual(len(re.findall(r"<a ", out)), 1)


class TheLook(unittest.TestCase):
    def test_colours_pass_aa_and_the_button_is_touch_sized(self):
        css = CSS.read_text(encoding="utf-8")
        def decl(sel, prop):
            blk = re.search(re.escape(sel) + r"\{([^}]*)\}", css).group(1)
            return re.search(prop + r":(#[0-9a-fA-F]{6})", blk).group(1)
        box = decl("body .entry-content .alt-blog-app-cta", "background")
        self.assertGreaterEqual(_ratio(decl("body .entry-content .alt-blog-app-cta div.alt-blog-app-cta__title", "color"), box), 4.5)
        self.assertGreaterEqual(_ratio(decl("body .entry-content .alt-blog-app-cta div.alt-blog-app-cta__sub", "color"), box), 4.5)
        btn = decl("body .entry-content .alt-blog-app-cta a.alt-blog-app-cta__button:visited", "background")
        self.assertGreaterEqual(_ratio("#ffffff", btn), 4.5)
        self.assertGreaterEqual(_ratio("#ffffff", decl("body .entry-content .alt-blog-app-cta a.alt-blog-app-cta__button:hover", "background")), 4.5)
        self.assertGreaterEqual(_ratio(btn, box), 3.0)  # the focus outline uses the button colour
        # the live theme turned the label green on green: the label colour must win over `.entry-content a`
        self.assertRegex(css, r"a\.alt-blog-app-cta__button:visited\{[^}]*color:#fff !important")
        self.assertRegex(css, r"text-decoration:none !important")
        self.assertNotRegex(css, r"(?m)^\.alt-blog-app-cta")
        self.assertIn("min-height:44px", css)
        self.assertIn("flex-wrap:wrap", css)


class TheWiring(unittest.TestCase):
    def test_runs_before_the_components_that_append_after_the_article(self):
        prio = lambda f, fn: int(re.search(r"add_filter\('the_content', '" + fn + r"', (\d+)\)", (PLUGIN / "includes" / f).read_text()).group(1))
        mine = prio("blog-app-cta.php", "alt_blog_app_cta_append")
        self.assertLess(mine, prio("blog-claps.php", "alt_claps_append_to_post"))
        self.assertLess(mine, prio("subscribe-placements.php", "alt_digest_append_to_post"))

    def test_short_article_button_is_found_before_a_14kb_signup_is_appended(self):
        article = "<p>" + "Advice. " * 60 + '</p><a href="https://asktherecruiter.com/resume-score?utm_content=post_cta">Check my match score</a>'
        out = _run_php("echo alt_blog_app_cta_append('" + article + "');")
        self.assertNotIn("blog-app-cta", out)

    def test_main_file_loads_it_guarded_and_version_matches(self):
        main = MAIN.read_text(encoding="utf-8")
        self.assertIn("includes/blog-app-cta.php", main)
        m = re.search(r"\$alt_blog_app_cta = .*?\nif \(is_readable\(\$alt_blog_app_cta\)\)", main, re.S)
        self.assertTrue(m, "the include must be guarded with is_readable")
        head = re.search(r"Version:\s+(\S+)", main).group(1)
        self.assertIn("define('ALT_VERSION', '%s');" % head, main)


if __name__ == "__main__":
    unittest.main()
