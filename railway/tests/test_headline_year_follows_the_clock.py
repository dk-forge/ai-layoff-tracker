"""The tracker leads with the full previous year in January and flips to the
new year on 1 February with no manual step. The helper and the page's own
period lines are run in PHP under a stubbed clock (Dec 2026, Jan 2027,
Feb 2027), so the turn of the year is exercised, not just read."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent.parent / "wordpress-plugin" / "ai-layoff-tracker"


def _helper():
    src = (PLUGIN / "ai-layoff-tracker.php").read_text()
    m = re.search(r"function alt_headline_year\(.*?\n\}\n", src, re.S)
    assert m, "alt_headline_year() is missing"
    return m.group(0)


def _page_period_lines():
    tpl = (PLUGIN / "templates" / "page-tracker.php").read_text()
    lines = [l for l in tpl.splitlines() if re.match(r"\$alt_(period|period_ann|hero_period)\s*=", l)]
    assert len(lines) == 3, lines
    return "\n".join(lines)


@unittest.skipUnless(shutil.which("php"), "php unavailable")
class TheTurnOfTheYear(unittest.TestCase):
    def _run(self, year, month):
        code = (
            "function current_time($f){ return $f==='Y' ? %d : %d; }\n%s\n$alt_sv = 1;\n%s\n"
            "echo json_encode(array(alt_headline_year(), $alt_period, $alt_period_ann, $alt_hero_period));"
            % (year, month, _helper(), _page_period_lines())
        )
        out = subprocess.run(["php", "-r", code], capture_output=True, text=True, check=True)
        import json
        return json.loads(out.stdout)

    def test_december_leads_with_the_current_year(self):
        y, period, ann, hero = self._run(2026, 12)
        self.assertEqual((y, period, hero), (2026, 2026, "calendar year 2026"))

    def test_january_leads_with_the_full_previous_year_and_says_so(self):
        y, period, ann, hero = self._run(2027, 1)
        self.assertEqual(y, 2026)
        self.assertEqual(hero, "calendar year 2026 (full year)")
        self.assertEqual(ann, "2026 · includes future-dated plans")

    def test_february_leads_with_the_new_year(self):
        y, period, ann, hero = self._run(2027, 2)
        self.assertEqual((y, period, hero), (2027, 2027, "calendar year 2027"))

    def test_the_bootstrap_year_uses_the_same_helper(self):
        db = (PLUGIN / "includes" / "db.php").read_text()
        self.assertIn("alt_headline_year((int) current_time('Y'), (int) current_time('n'))", db)


if __name__ == "__main__":
    unittest.main()
