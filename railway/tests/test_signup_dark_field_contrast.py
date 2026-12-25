"""The sign-up card is a light panel; its fields must stay light in dark mode (WCAG 1.4.3).

The theme paints every select with `background: var(--atr-surface) !important`, which in dark mode put
the card's dark text on a dark field (axe measured 1.02:1). The card needs its own !important field colours.
"""
import os
import re
import unittest

CSS = open(os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin", "ai-layoff-tracker",
                        "assets", "signup.css"), encoding="utf-8").read()


class SignupFieldsStayLight(unittest.TestCase):
    def test_select_and_inputs_pin_a_light_background_and_dark_text_with_important(self):
        m = re.search(r"\.tit-signup :is\(input:not\(\[type=checkbox\]\), select\)\s*\{([^}]*)\}", CSS)
        self.assertIsNotNone(m, "no dark-mode-proof field rule for the sign-up card")
        body = m.group(1)
        self.assertRegex(body, r"background:\s*#fff\s*!important")
        self.assertRegex(body, r"color:\s*#1d2a24\s*!important")


if __name__ == "__main__":
    unittest.main()
