"""The hub's month block and free-dataset section: wired, dated, honest."""
import pathlib, re

P = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
INC = (P / "includes" / "hub-data-blocks.php").read_text()
TPL = (P / "templates" / "page-tracker.php").read_text()
MAIN = (P / "ai-layoff-tracker.php").read_text()


def test_month_uses_effective_basis_and_is_dated_and_partial():
    assert "layoff_date BETWEEN" in INC and "superset_of=0" in INC and "announced=0" in INC
    assert "<time datetime=" in INC
    assert "not over" in INC and "partial" in INC
    assert "SEC 8-K" in INC and "WARN" in INC


def test_dataset_section_answers_the_questions():
    for needle in ("alt_export_csv", "alt_export_json", "layoffs/v1/query", "CC BY 4.0",
                   "According to the AI Layoff Tracker", "verifiable floor", "source_url"):
        assert needle in INC
    assert "blamed" not in INC


def test_wired_into_hub_after_hero_and_before_journalist_block():
    assert "alt_hub_month_html" in TPL and "alt_hub_dataset_html" in TPL
    assert TPL.index("alt_atr_cta_line_html('tracker_home')") < TPL.index("alt_hub_month_html")
    assert TPL.index("alt_key_numbers_html(") < TPL.index("alt_hub_dataset_html") < TPL.index('class="alt-journalist"')


def test_include_is_loaded_guarded():
    assert re.search(r"is_readable\(ALT_PLUGIN_DIR \. 'includes/hub-data-blocks\.php'\)", MAIN)
