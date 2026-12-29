"""The email sign-up form must never refuse a reader who skips place, industry or role."""
import pathlib

PLUGIN = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"


def test_place_industry_and_role_are_never_made_required_by_the_script():
    script = (PLUGIN / "assets" / "signup.js").read_text()
    # enhancePicker copies the select's own required flag; the script must not add any of its own.
    assert "search.required = needed" not in script
    assert "syncProfileRequired" not in script


def test_the_select_itself_is_not_required_in_the_markup():
    markup = (PLUGIN / "includes" / "signup-places.php").read_text()
    assert " required" not in markup.split("function alt_signup_picker")[1].split("function alt_signup_places_fields")[0]


def test_a_sister_plugin_can_choose_where_the_reader_lands_after_confirming():
    source = (PLUGIN / "includes" / "subscribe.php").read_text()
    assert "apply_filters('alt_digest_back_url'" in source
