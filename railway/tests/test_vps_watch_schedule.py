"""VPS watch must run just after the hourly rate-limit reset."""
import pathlib
import re
import unittest

WORKFLOW = pathlib.Path(__file__).resolve().parents[2] / ".github" / "workflows" / "vps-watch.yml"


class VpsWatchSchedule(unittest.TestCase):
    def test_cron_minute_is_just_after_the_hourly_reset(self):
        text = WORKFLOW.read_text()
        match = re.search(r"^\s*- cron: '(\d+) \* \* \* \*'", text, re.M)
        self.assertIsNotNone(match, "vps-watch.yml must keep an hourly cron")
        self.assertLessEqual(
            int(match.group(1)), 10,
            "a late minute reads the shared PAT after its hourly budget is spent: "
            "four UNKNOWN reds on 25 Dec 2026 at :27")


if __name__ == "__main__":
    unittest.main()
