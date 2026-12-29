"""Each row of a report's 'Biggest single cuts' table links to the entry's own
original source, not only to our page. The finish-line check
(railway/finish_line.py) accepts an outbound link in the row as the citation."""
import pathlib
import re
import unittest

PAGE = (pathlib.Path(__file__).resolve().parents[2]
        / "wordpress-plugin/ai-layoff-tracker/templates/page-report.php").read_text(encoding="utf-8")


class LargestCutsSource(unittest.TestCase):
    def test_query_selects_source_url(self):
        m = re.search(r"\$alt_largest = \$wpdb->get_results\(\$wpdb->prepare\(\s*\"(SELECT .*?)FROM", PAGE, re.S)
        self.assertIsNotNone(m)
        self.assertIn("source_url", m.group(1))

    def test_row_renders_an_outbound_source_link_only_when_a_url_is_held(self):
        i = PAGE.index("foreach ($alt_largest as $r)")
        row = PAGE[i:i + 1600]
        self.assertIn("!empty($r['source_url'])", row)
        self.assertIn('rel="noopener nofollow">Source</a>', row)


if __name__ == "__main__":
    unittest.main()
