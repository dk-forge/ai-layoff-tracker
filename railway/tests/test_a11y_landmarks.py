"""The theme's nested header landmarks and keyboard-dead scroll tables are fixed by the plugin (WCAG 1.3.1, 2.1.1)."""
import os
import shutil
import subprocess
import textwrap
import unittest

PLUGIN = os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin", "ai-layoff-tracker")
SRC = os.path.join(PLUGIN, "includes", "a11y-landmarks.php")
PHP = shutil.which("php")


def _run(html, name):
    code = textwrap.dedent("""
        define('ABSPATH', '/');
        function add_filter() {}
        require %r;
        echo alt_a11y_fix_block(%r, ['blockName' => %r]);
    """) % (SRC, html, name)
    return subprocess.run([PHP, "-r", code], capture_output=True, text=True, check=True).stdout


@unittest.skipUnless(PHP, "php not installed")
class A11yLandmarks(unittest.TestCase):
    def test_inner_header_loses_banner_role_but_keeps_its_tag(self):
        out = _run('<header class="wp-block-group atr-header x"><nav>a</nav></header>', "core/group")
        self.assertEqual(out, '<header role="none" class="wp-block-group atr-header x"><nav>a</nav></header>')

    def test_other_groups_untouched(self):
        h = '<header class="wp-block-group other"><p>x</p></header>'
        self.assertEqual(_run(h, "core/group"), h)

    def test_table_figure_is_keyboard_reachable_once(self):
        out = _run('<figure class="wp-block-table"><table></table></figure>', "core/table")
        self.assertTrue(out.startswith('<figure tabindex="0" class="wp-block-table"'))
        self.assertNotIn("role=", out)
        self.assertEqual(_run(out, "core/table"), out)

    def test_wired_into_main_file_with_is_readable_guard(self):
        main = open(os.path.join(PLUGIN, "ai-layoff-tracker.php"), encoding="utf-8").read()
        self.assertIn("is_readable(ALT_PLUGIN_DIR . 'includes/a11y-landmarks.php')", main)


if __name__ == "__main__":
    unittest.main()
