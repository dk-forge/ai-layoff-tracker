"""The theme's nested header landmarks and keyboard-dead scroll tables are fixed by the plugin (WCAG 1.3.1, 2.1.1)."""
import os
import shutil
import subprocess
import textwrap
import unittest

PLUGIN = os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin", "ai-layoff-tracker")
SRC = os.path.join(PLUGIN, "includes", "a11y-landmarks.php")
PHP = shutil.which("php")


def _run(fn, html):
    code = textwrap.dedent("""
        define('ABSPATH', '/');
        function add_filter() {}
        require %r;
        echo %s(%r);
    """) % (SRC, fn, html)
    return subprocess.run([PHP, "-r", code], capture_output=True, text=True, check=True).stdout


@unittest.skipUnless(PHP, "php not installed")
class A11yLandmarks(unittest.TestCase):
    def test_inner_header_loses_banner_role_but_keeps_its_tag_whatever_the_block_type(self):
        h = '<header class="wp-block-template-part">\n<header class="wp-block-group atr-header x"><nav>a</nav></header></header>'
        out = _run("alt_a11y_fix_html", h)
        self.assertIn('<header role="none" class="wp-block-group atr-header x">', out)
        self.assertTrue(out.startswith('<header class="wp-block-template-part">'))
        self.assertEqual(_run("alt_a11y_fix_html", out), out)

    def test_other_headers_untouched(self):
        h = '<header class="wp-block-group other"><p>x</p></header>'
        self.assertEqual(_run("alt_a11y_fix_html", h), h)

    def test_every_table_figure_in_post_content_is_keyboard_reachable_once(self):
        h = '<p>a</p><figure class="wp-block-table"><table></table></figure><figure class="wp-block-table is-style-stripes"></figure>'
        out = _run("alt_a11y_fix_tables", h)
        self.assertEqual(out.count('<figure tabindex="0" class="wp-block-table'), 2)
        self.assertNotIn("role=", out)
        self.assertEqual(_run("alt_a11y_fix_tables", out), out)

    def test_wired_into_main_file_with_is_readable_guard(self):
        main = open(os.path.join(PLUGIN, "ai-layoff-tracker.php"), encoding="utf-8").read()
        self.assertIn("is_readable(ALT_PLUGIN_DIR . 'includes/a11y-landmarks.php')", main)


if __name__ == "__main__":
    unittest.main()
