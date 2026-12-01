"""Shared site footer (2.20.376): source-level pins, no WordPress needed."""
import pathlib, re

P = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
PHP = (P / "includes" / "site-footer.php").read_text()
CSS = (P / "assets" / "site-footer.css").read_text()
MAIN = (P / "ai-layoff-tracker.php").read_text()


def test_loaded_guarded_from_main_file():
    assert "includes/site-footer.php" in MAIN
    assert re.search(r"is_readable\(\$alt_site_footer\)", MAIN)


def test_filter_only_touches_footer_template_part():
    assert "core/template-part" in PHP and "'footer'" in PHP
    assert "add_filter('render_block'" in PHP


def test_groups_and_links_kept():
    for label in ("Product", "For you", "Your account", "Free tools", "Help", "Company"):
        assert f"'{label}'" in PHP, label
    for needle in ("AI Layoff Tracker", "Talent Intelligence Tracker", "Add to Chrome",
                   "Add to Firefox", "TrustPilot", "Privacy", "Terms", "Accessibility"):
        assert needle in PHP, needle


def test_no_job_source_names():
    for name in ("Indeed", "LinkedIn", "Adzuna", "Jooble"):
        assert name not in PHP


def test_css_collapse_is_css_only_and_desktop_open():
    assert ".atr-ft-toggle:checked~.atr-ft-panel{display:block}" in CSS
    assert "@media (min-width:768px)" in CSS
    assert ".atr-ft-panel{display:block}" in CSS
    assert "min-height:44px" in CSS
    assert "<script" not in PHP


def test_no_em_dashes():
    assert "—" not in PHP and "—" not in CSS
