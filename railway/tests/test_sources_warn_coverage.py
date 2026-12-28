"""The Sources page must not advertise unavailable WARN feeds (todo#4361)."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

TESTS = Path(__file__).resolve().parent
PLUGIN = TESTS.parents[1] / "wordpress-plugin" / "ai-layoff-tracker"


@unittest.skipUnless(shutil.which("php"), "PHP CLI required")
class WarnCoverage(unittest.TestCase):
    def test_only_scheduled_available_registries_count(self):
        page = subprocess.check_output(
            ["php", TESTS / "fixtures/sources_page_harness.php", PLUGIN], text=True)
        section = page.split('id="alt-state-warn"')[1].split('id="alt-src-gaps"')[0]
        rows = json.loads((PLUGIN / "data/us-jurisdictions.json").read_text())["rows"]
        expected = {r["code"] for r in rows if r["kind"] == "state" or r["code"] == "DC"
                    if not r.get("unavailable") and any(c["cadence"] for c in r["collectors"])}
        self.assertCountEqual(re.findall(r"\(([A-Z]{2})\)</span>", section), expected)
        count = len(expected - {"DC"})
        self.assertIn(f"{count} states + DC", section)
        self.assertIn(f"{count} US state registries + DC", page)
        self.assertNotIn("So we read the scan", page)
        self.assertNotIn("notices themselves do carry affected-employee counts", page)

    def test_missing_inventory_does_not_fall_back_to_link_count(self):
        page = subprocess.check_output(
            ["php", TESTS / "fixtures/sources_page_harness.php", PLUGIN, "no-inventory"], text=True)
        self.assertIn("US state WARN registries we read (coverage unavailable)", page)
        self.assertNotIn("states + DC", page)
        self.assertNotIn("US state registries + DC", page)
