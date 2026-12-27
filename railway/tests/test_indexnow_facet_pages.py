"""Facet and industry-in-place pages are pushed to IndexNow once each (2.20.515)."""
import re
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker" / "ai-layoff-tracker.php").read_text(encoding="utf-8")


def _fn(name):
    m = re.search(r"\nfunction " + name + r"\s*\(.*?\n\}", SRC, re.S)
    assert m, name + " missing"
    return m.group(0)


class FacetPush(unittest.TestCase):
    def test_daily_ping_also_pushes_new_facet_urls(self):
        self.assertIn("alt_indexnow_submit_new_facet_urls()", _fn("alt_indexnow_ping"))

    def test_each_url_is_marked_seen_and_batch_is_capped(self):
        batch = _fn("alt_indexnow_new_facet_batch")
        self.assertIn("$limit = 500", batch)
        self.assertIn("isset($seen[md5($u)])", batch)
        self.assertIn("alt_facet_sitemap_entries", batch)
        self.assertIn("alt_facet_combo_index", batch)
        sub = _fn("alt_indexnow_submit_new_facet_urls")
        self.assertIn("$seen[md5($u)] = 1", sub)
        self.assertIn("alt_indexnow_facets_seen", sub)
        self.assertIn("if (!alt_indexnow_submit_urls($batch, 'alt_indexnow_last_facets', true)", sub)
        self.assertIn("array(200, 202)", _fn("alt_indexnow_submit_urls"))
        self.assertIn("if (is_wp_error($res)) return false;", _fn("alt_indexnow_submit_urls"))


if __name__ == "__main__":
    unittest.main()
