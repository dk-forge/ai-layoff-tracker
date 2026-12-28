"""The 2027 look is off by default, light-only, built from the drawn tokens, and readable."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "wordpress-plugin/ai-layoff-tracker"
CSS = (PLUGIN / "assets/look-2027.css").read_text()
BASE = (PLUGIN / "assets/layoffs.css").read_text()
PHP = (PLUGIN / "includes/look-2027.php").read_text()
MAIN = (PLUGIN / "ai-layoff-tracker.php").read_text()


def lum(hex_):
    h = hex_.lstrip("#")
    ch = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    ch = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in ch]
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def first_block_tokens():
    block = CSS.split("\nbody.alt-look-2027 { font-family")[0]
    return dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", block))


class Look2027(unittest.TestCase):
    def test_the_shared_tint_and_accent_tokens_are_not_overridden(self):
        # Links, tags and stars sit on these; the drawn values failed WCAG AA there on the live page.
        names = first_block_tokens()
        for name in ("--alt-blue-tint", "--alt-tint", "--alt-red-tint", "--alt-accent"):
            self.assertNotIn(name, names)

    def test_it_is_on_unless_the_option_is_off(self):
        self.assertIn("get_option('alt_look_2027', 'on') !== 'off'", PHP)
        self.assertIn("$_GET['look'] === '2027'", PHP)
        self.assertIn("!alt_look_2027_on()", PHP)  # the stylesheet is skipped when off

    def test_only_tracker_pages_get_it(self):
        self.assertIn("if (!alt_look_2027_is_tracker_page()) return false;", PHP)
        self.assertIn("strpos($content, '[alt_')", PHP)

    def test_the_include_is_guarded_like_every_new_include(self):
        self.assertRegex(MAIN, r"is_readable\(\$alt_look_2027\)")

    def test_every_overridden_alt_token_exists_in_the_base_palette(self):
        for name in first_block_tokens():
            if name.startswith("--alt-"):
                self.assertIn(name + ":", BASE, name + " is not a base token")

    def test_dark_theme_keeps_its_palette(self):
        self.assertIn('html:not([data-theme="dark"]) body.alt-look-2027', CSS)
        self.assertNotIn("prefers-color-scheme: dark", CSS)

    def test_the_tokens_are_the_drawn_home_v5_values(self):
        t = first_block_tokens()
        self.assertEqual(t["--alt-page"].lower(), "#fbf7f0")
        self.assertEqual(t["--alt-ink"].lower(), "#1d1a16")
        self.assertEqual(t["--look-sky"].lower(), "#dcebfc")

    def test_text_is_readable_on_the_page_and_on_every_tint(self):
        t = first_block_tokens()
        for ink in ("--alt-ink", "--alt-ink-2", "--alt-muted"):
            for ground in ("--alt-page", "--alt-surface", "--look-butter", "--look-coral",
                           "--look-sky", "--look-lilac", "--look-mint"):
                self.assertGreaterEqual(contrast(t[ink], t[ground]), 4.5, ink + " on " + ground)

    def test_figures_are_sized_to_their_card_so_a_seven_digit_total_is_not_clipped(self):
        self.assertIn("container-type: inline-size", CSS)
        self.assertRegex(CSS, r"font-size:\s*clamp\(\d+px,\s*\d+cqw,")

    def test_round_two_puts_the_figure_first_and_keeps_one_black_button(self):
        self.assertRegex(CSS, r"\.alt-hero \{ order: -5;")
        self.assertRegex(CSS, r"\.alt-datastrip-top \{ order: -4;")
        self.assertIn(".alt-hero-cta-m { display: none !important; }", CSS)
        self.assertIn("background: var(--alt-ink);", CSS)
        self.assertIn(".alt-hero-actions .alt-btn:not(.alt-btn-primary)", CSS)
        self.assertRegex(CSS, r"h1\.wp-block-post-title \{[^}]*margin-left: auto !important;")

    def test_round_three_drops_the_page_theme_switch_because_the_header_has_one(self):
        self.assertIn(".alt-wrap.alt-dashboard > .alt-theme { display: none; }", CSS)

    def test_round_two_hides_no_source_or_method_link(self):
        # the ribbon (sources, corrections) and the byline stay visible; only the robot
        # drawing and the repeated "resting until" line are hidden
        self.assertNotRegex(CSS, r"alt-ribbon[^{]*\{[^}]*display:\s*none")
        self.assertNotRegex(CSS, r"alt-fine-say[^{]*\{[^}]*display:\s*none")
        self.assertIn(".alt-roo-wrap", CSS)

    def test_no_figure_is_typed_into_the_look(self):
        self.assertNotRegex(CSS + PHP, r"\b\d{1,3},\d{3}\b")


if __name__ == "__main__":
    unittest.main()
