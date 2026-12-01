

import unittest  # noqa: E402


class InlineInkFollowsDarkMode(unittest.TestCase):
    """Owner review 2026-11-11: bold employer names, the glance title and the
    italic caveat carried inline #111827 and stayed dark on the dark card."""

    def test_strong_b_em_i_are_recoloured_in_dark_mode(self):
        import email_theme as t
        block = t.dark_style_block()
        for tag in ("strong", "b", "em", "i"):
            self.assertIn(f".{t.CLASSES['card']} {tag}", block)


class GmailEmojiStaysInline(unittest.TestCase):
    """Owner review 2026-12-01: Gmail turns an emoji into a block image that
    sits above its heading. The inline rule must be in the one style block the
    transport allows, or the send would refuse the whole message."""

    def test_goomoji_rule_present_and_accepted_by_the_transport_guard(self):
        import email_theme as t
        import digest_transport as d
        block = t.dark_style_block()
        self.assertIn("img.goomoji{display:inline!important", block)
        inner = block[len("<style>"):-len("</style>")]
        self.assertTrue(d._DARK_ONLY_RE.fullmatch(inner), inner[:200])
