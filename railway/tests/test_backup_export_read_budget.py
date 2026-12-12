"""The weekly backup walk must be allowed enough authenticated reads to finish.

backup_export.py pages every exportable table at PAGE_LIMIT rows. The per-run
authenticated read budget defaults to 200, and the walk (about 363,000 rows, so about 190
pages, plus the manifest and retries) ran out of it on 29 Nov and 6 Dec 2026
(RequestBudgetExceeded). The workflow therefore sets ALT_AUTH_READ_BUDGET for that
step. This pins that the setting exists and leaves room for twice today's row count.
"""
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "backup-export.yml"
ROWS_TODAY = 363_000  # layoffs + events + source_reports + archive, 6 Dec 2026
PAGE_LIMIT = int(re.search(r"^PAGE_LIMIT = (\d+)", (ROOT / "railway" / "backup_export.py").read_text(), re.M).group(1))


class BackupExportReadBudgetTest(unittest.TestCase):
    def test_walk_step_budget_covers_twice_todays_pages(self):
        steps = yaml.safe_load(WORKFLOW.read_text())["jobs"]["export"]["steps"]
        walk = next(s for s in steps if s.get("id") == "export")
        budget = int(walk["env"]["ALT_AUTH_READ_BUDGET"])
        needed = 2 * (ROWS_TODAY // PAGE_LIMIT + 1)
        self.assertGreaterEqual(budget, needed, f"budget {budget} is below {needed} requests for the walk")


if __name__ == "__main__":
    unittest.main()
