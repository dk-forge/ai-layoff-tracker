"""todo#3906: the sign-up click-through is wired to deploy and to a daily schedule, and sends nothing."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = (ROOT / "railway/signup_clickthrough.py").read_text()
DEPLOY = (ROOT / ".github/workflows/deploy-plugin.yml").read_text()
DAILY = (ROOT / ".github/workflows/signup-clickthrough.yml").read_text()


class Wiring(unittest.TestCase):
    def test_the_deploy_runs_it_and_fails_only_on_exit_2(self):
        step = DEPLOY[DEPLOY.index("Click through the live sign-up form"):]
        step = step[:step.index("\n      - name:", 10) if "\n      - name:" in step[10:] else len(step)]
        self.assertIn("python3 railway/signup_clickthrough.py", step)
        self.assertIn('"$STATUS" = "2"', step)
        self.assertIn("exit 1", step)
        self.assertIn('"$STATUS" = "3"', step)
        self.assertIn('"$STATUS" != "0"', step)  # any other exit code is announced, not silent

    def test_the_contrast_step_keeps_its_own_comment(self):
        i = DEPLOY.index("Verify the deployed page is readable in both themes")
        self.assertLess(DEPLOY.rindex("Exit 2 (a violation is LIVE) fails the deploy", 0, i), i)
        self.assertLess(DEPLOY.index("Verify the deployed page is readable"), DEPLOY.index("Click through the live sign-up form"))

    def test_a_daily_schedule_exists_and_is_read_only(self):
        self.assertRegex(DAILY, r"cron: '\d+ 13 \* \* \*'")
        self.assertIn("contents: read", DAILY)
        self.assertNotIn("secrets.", DAILY)
        self.assertIn("persist-credentials: false", DAILY)

    def test_it_never_sends_anything(self):
        self.assertIn("e.preventDefault()", SCRIPT)
        self.assertNotIn("requests.", SCRIPT)
        self.assertNotRegex(SCRIPT, r"urlopen|XMLHttpRequest|fetch\(")

    def test_it_only_runs_against_the_production_host(self):
        self.assertIn("asktherecruiter.com", SCRIPT)
        self.assertRegex(SCRIPT, r"scheme != 'https'")


if __name__ == "__main__":
    unittest.main()
