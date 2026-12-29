"""The email sign-up form must never refuse a reader who skips place, industry or role."""
import pathlib
import unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"


class SignupProfileIsOptional(unittest.TestCase):

    def test_place_industry_and_role_are_never_made_required_by_the_script(self):
        script = (PLUGIN / "assets" / "signup.js").read_text()
        self.assertNotIn("search.required = needed", script)
        self.assertNotIn("syncProfileRequired", script)

    def test_the_select_itself_is_not_required_in_the_markup(self):
        markup = (PLUGIN / "includes" / "signup-places.php").read_text()
        picker = markup.split("function alt_signup_picker")[1].split("function alt_signup_places_fields")[0]
        self.assertNotIn(" required", picker)

    def test_a_sister_plugin_can_choose_where_the_reader_lands_after_confirming(self):
        source = (PLUGIN / "includes" / "subscribe.php").read_text()
        self.assertIn("apply_filters('alt_digest_back_url'", source)


if __name__ == "__main__":
    unittest.main()
