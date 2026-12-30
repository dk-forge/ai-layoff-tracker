"""Shared site footer (2.20.376): source-level pins, no WordPress needed."""
import os
import pathlib
import re
import unittest

P = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
PHP = (P / "includes" / "site-footer.php").read_text()
CSS = (P / "assets" / "site-footer.css").read_text()
MAIN = (P / "ai-layoff-tracker.php").read_text()
JS = (P / "assets" / "site-footer.js").read_text()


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


class FooterLayout(unittest.TestCase):
    def test_content_sits_in_one_centered_column(self):
        self.assertIn("calc((100% - 1340px)/2)", CSS)

    def test_main_grid_beats_the_theme_important_rule(self):
        # the theme prints `footer > div > div:first-child` as a 2-column grid
        # with !important under 782px; ours must out-rank it.
        self.assertIn(".atr-ft-inner>.atr-ft-main{display:grid!important;grid-template-columns:minmax(0,1fr)!important", CSS)

    def test_newsletter_is_a_wide_row_not_a_side_column(self):
        self.assertIn("  .atr-ft-inner>.atr-ft-main{grid-template-columns:minmax(0,1fr)!important}", CSS)
        self.assertIn(".atr-ft-side>section{grid-column:2", CSS)

    def test_footer_script_never_sends_or_edits_form_data(self):
        self.assertIn("site-footer.js", PHP)
        for banned in ("fetch(", "XMLHttpRequest", ".submit(", ".value", "innerHTML", "FormData", ".checked"):
            self.assertNotIn(banned, JS)
        self.assertIn(".atr-ft-inner .tit-signup-local", JS)
        self.assertNotIn("\u2014", JS)

    def test_slim_form_hides_only_under_the_script_class_and_first_press_only_opens(self):
        # no script, no .atr-ft-slim class: every field and the consent note stay visible
        self.assertIn("form.atr-ft-slim:not(.is-open)>.tit-signup-note{display:none!important}", CSS)
        self.assertNotIn(".tit-signup-note{display:none", CSS.replace("form.atr-ft-slim:not(.is-open)>.tit-signup-note{display:none", ""))
        self.assertIn("e.preventDefault();", JS)
        self.assertIn("form.classList.contains('is-open')", JS)
        for evt in ("focusin", "input"):
            self.assertIn("'%s'" % evt, JS)

    def test_folded_fields_stay_in_markup_without_script(self):
        # fold is a class added by the script; the CSS only hides under it
        self.assertIn(".tit-signup-local.atr-ft-fold:not(.is-open)>:not(legend)", CSS)


if __name__ == "__main__":
    unittest.main()


class CommunityLink(unittest.TestCase):
    def test_company_group_ends_with_a_plain_community_link(self):
        php = open(os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin", "ai-layoff-tracker", "includes", "site-footer.php"), encoding="utf-8").read()
        self.assertRegex(php, r"array\('Changelog'[^\n]*\n\s*array\('Community', 'https://community\.asktherecruiter\.com/', ''\),\n\s*\)\),")
