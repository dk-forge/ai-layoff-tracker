"""The year-count FAQ answer links the year page and this month's report (28 Dec 2026)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
MAIN = (ROOT / "ai-layoff-tracker.php").read_text()
TPL = (ROOT / "templates" / "page-tracker.php").read_text()


class FaqYearMonthLinks(unittest.TestCase):
    def test_the_year_answer_carries_both_links(self):
        i = MAIN.index("'So far in ' . $n['y'] . ' the tracker holds '")
        item = MAIN[i:MAIN.index("function ", i) if "function " in MAIN[i:] else len(MAIN)]
        item = item[:item.index("array('Where does") if "array('Where does" in item else len(item)]
        self.assertIn("'ai-layoffs-' . $n['y'] . '/'", item)
        self.assertIn("'ai-layoff-tracker/report/' . gmdate('Y-m') . '/'", item)

    def test_the_template_prints_every_link_of_an_answer(self):
        self.assertRegex(TPL, r"foreach \(\$faq_links as \$fl\)")
        self.assertRegex(TPL, r"is_array\(\$qa\[2\]\[0\]\) \? \$qa\[2\] : array\(\$qa\[2\]\)")


if __name__ == "__main__":
    unittest.main()
