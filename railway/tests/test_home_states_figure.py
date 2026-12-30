"""home.stat_states compares what the page prints, which is the states without DC.

2026-12-30: the page showed 50 with the label "US states + DC" and /aggregate answered
states=51 (50 states + DC), so data-integrity failed a correct page the day DC got its
first 2026 row. The page prints us_states when dc is set (layoffs.js, page-tracker.php)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import published_figures as pf  # noqa: E402


def api_value(totals):
    fig = next(f for f in pf.HOME_FIGURES if f.key == "home.stat_states")
    return fig.recompute(totals)


class HomeStates(unittest.TestCase):
    def test_with_dc_the_figure_is_the_states_without_dc(self):
        self.assertEqual(api_value({"states": 51, "us_states": 50, "dc": 1}), 50)

    def test_without_dc_states_and_us_states_agree_and_states_is_used(self):
        self.assertEqual(api_value({"states": 49, "us_states": 49, "dc": 0}), 49)
        self.assertEqual(api_value({"states": 49}), 49)

    def test_a_real_miscount_still_differs_from_the_page(self):
        # the page printing 50 against 49 states + DC must still be a mismatch
        self.assertNotEqual(api_value({"states": 50, "us_states": 49, "dc": 1}), 50)


if __name__ == "__main__":
    unittest.main()
