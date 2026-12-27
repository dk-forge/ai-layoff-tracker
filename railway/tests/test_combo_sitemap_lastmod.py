"""Industry-in-place sitemap entries carry the newest shown entry date (2.20.516)."""
import re
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker" / "includes" / "facet-combo-pages.php").read_text(encoding="utf-8")


def _fn(name):
    m = re.search(r"\nfunction " + name + r"\s*\(.*?\n\}", SRC, re.S)
    assert m, name + " missing"
    return m.group(0)


class ComboLastmod(unittest.TestCase):
    def test_refresh_stores_the_newest_entry_date_per_cell(self):
        body = _fn("alt_facet_combo_refresh")
        self.assertIn("'d' =>", body)
        self.assertIn("max_date", body)

    def test_sitemap_prints_that_date_and_never_today_by_default(self):
        body = _fn("alt_facet_combo_render_sitemap")
        self.assertIn("['d']", body)
        self.assertIn("alt_sitemap_url_line($c['url'], $mod)", body)
        self.assertNotIn("gmdate", body)
        self.assertLess(body.index("alt_facet_combo_index()"), body.index("get_option('alt_facet_combo_state'"))


if __name__ == "__main__":
    unittest.main()
