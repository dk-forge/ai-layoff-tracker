"""Shared site footer (2.20.376): source-level pins, no WordPress needed."""
import pathlib
import re
import unittest

P = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
PHP = (P / "includes" / "site-footer.php").read_text()
CSS = (P / "assets" / "site-footer.css").read_text()
MAIN = (P / "ai-layoff-tracker.php").read_text()


class SharedSiteFooter(unittest.TestCase):
    def test_loaded_guarded_from_main_file(self):
        self.assertIn("includes/site-footer.php", MAIN)
        self.assertRegex(MAIN, r"is_readable\(\$alt_site_footer\)")

    def test_filter_only_touches_footer_template_part(self):
        self.assertIn("core/template-part", PHP)
        self.assertIn("'footer'", PHP)
        self.assertIn("add_filter('render_block'", PHP)

    def test_groups_and_links_kept(self):
        for label in ("Product", "For you", "Your account", "Free tools", "Help", "Company"):
            self.assertIn("'%s'" % label, PHP)
        for needle in ("AI Layoff Tracker", "Talent Intelligence Tracker", "Add to Chrome",
                       "Add to Firefox", "TrustPilot", "Privacy", "Terms", "Accessibility"):
            self.assertIn(needle, PHP)

    def test_no_job_source_names(self):
        for name in ("Indeed", "LinkedIn", "Adzuna", "Jooble"):
            self.assertNotIn(name, PHP)

    def test_css_collapse_is_css_only_and_desktop_open(self):
        self.assertIn(".atr-ft-toggle:checked~.atr-ft-panel{display:block}", CSS)
        self.assertIn("@media (min-width:768px)", CSS)
        self.assertIn("min-height:44px", CSS)
        self.assertNotIn("<script", PHP)

    def test_no_em_dashes(self):
        self.assertNotIn("\u2014", PHP)
        self.assertNotIn("\u2014", CSS)


if __name__ == "__main__":
    unittest.main()
