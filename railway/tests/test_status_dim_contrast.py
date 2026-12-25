"""The dimmed "Live" pill must stay readable in dark mode (WCAG 1.4.3).

At opacity .45 the green status text measured 2.52:1 on the dark card; .75 keeps it above 4.5:1.
"""
import os
import re
import unittest

CSS = open(os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin", "ai-layoff-tracker",
                        "assets", "layoffs.css"), encoding="utf-8").read()


class StatusDimStaysReadable(unittest.TestCase):
    def test_dimmed_status_opacity_is_at_least_075(self):
        m = re.search(r"\.alt-status-dim\s*\{\s*opacity:\s*([\d.]+)", CSS)
        self.assertIsNotNone(m)
        self.assertGreaterEqual(float(m.group(1)), 0.75)


if __name__ == "__main__":
    unittest.main()
