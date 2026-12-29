"""THE GUARD THAT WOULD HAVE CAUGHT THE UNREADABLE DARK PAGE.

Nothing in either repository evaluated what a page RENDERS AS in a non-default
theme. reader_freshness.py proves which VERSION of the bytes a reader is
served; every other front-end check reads the stylesheet as text. A site-level
rule living in the WordPress database - not in this repo, not in the sibling -
declared `color:#1a1a1a !important` on `.entry-content h2` and beat every token
the plugin owns. In light that is 16:1 and invisible as a problem. In dark it
put ~173 text elements between 1.06:1 and 1.28:1, which does not read as low
contrast, it reads as a page that failed to load. Every check in the repo was
green the entire time, because the defect only exists once the cascade
resolves, and nothing resolved a cascade.

So this file does two different jobs, and the second is the one that matters.

  1. It measures the CONTRACT: given the real layoffs.css and a faithful
     reproduction of the site override, does every text element clear WCAG AA
     in dark? That is the regression test for the fix.

  2. It measures the CHECKER: with the plugin's winning declarations removed,
     does the audit actually FAIL? A guard that cannot be made to fail is not
     evidence of anything, and this suite has already caught five checks that
     passed against defective code for the wrong reason.

Everything runs against a LOCAL fixture, so it needs no network and is safe in
CI. The live-site sweep is `railway/contrast_audit.py`, which is the same probe
pointed at the real pages; see .github/workflows/contrast-audit.yml.

No Chrome, no measurement: this SKIPS loudly rather than passing. Absence of a
signal is not a pass (CLAUDE.md).
"""
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "railway"))

from cdp import Browser, CDPUnavailable, find_chrome  # noqa: E402
import contrast_audit  # noqa: E402

CSS = ROOT / "wordpress-plugin/ai-layoff-tracker/assets/layoffs.css"

# Copied verbatim off the live document head on 2026-08-10. This is the rule
# that lives in the WordPress database, and reproducing it exactly is the whole
# point: a fixture that omits it measures a page nobody is served.
SITE_OVERRIDE = """
.entry-content p ,.wp-block-post-content p  { font-size:1.05rem !important; line-height:1.78 !important; color:#2a2a2a !important; margin-bottom:1.2rem !important }
.entry-content h2,.wp-block-post-content h2 { font-size:1.45rem !important; font-weight:700 !important; color:#1a1a1a !important; border-bottom:2px solid #eef3ee !important }
.entry-content h3,.wp-block-post-content h3 { font-size:1.15rem !important; font-weight:600 !important; color:#222 !important }
"""

# The theme paints <body> from its own custom properties, which the plugin
# re-points under dark. Reproduced here because that indirection is exactly
# what made the defect survive: the background flipped and the ink did not.
THEME_SHIM = """
body { background-color: var(--wp--preset--color--base, #ffffff);
       color: var(--wp--preset--color--contrast, #16181d);
       margin: 0; font-family: system-ui, sans-serif; }
"""

FIXTURE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>%(plugin)s</style>
<style>%(theme)s</style>
<style>%(site)s</style>
</head>
<body class="wp-singular page-template-default page">
<div class="wp-site-blocks"><main class="wp-block-group has-global-padding">
<div class="wp-block-group alignfull"><div class="entry-content alignfull">
<div class="alt-wrap alt-tracker-wrap">
  <h2>Where the cuts are</h2>
  <h2 class="alt-why-summary">Why our number is lower, and why it is the one to cite</h2>
  <h3>How it is trending</h3>
  <h3 class="alt-browse-heading">By country</h3>
  <p class="alt-hero-thesis">Every entry links to the filing, notice or report it came from.</p>
  <p class="alt-chart-note">Figures are documented job cuts on the filing basis.</p>
  <p class="alt-why-quality">Counts parse the first number in the filing only.</p>
  <p>A plain paragraph with <b>a bold lead in</b> and a sentence after it.</p>
</div></div></div></main></div>
</body></html>
"""


def _strip_the_fix(css):
    """Return layoffs.css with the plugin's winning colour declarations gone.

    This reconstructs the DEFECT, so the test below can prove the audit sees
    it. It removes whole rule blocks whose selector list reaches
    `.alt-wrap p|h2|h3` inside the site rule's own scope - i.e. exactly the
    declarations added to beat the override, and nothing else.
    """
    out, i, removed = [], 0, 0
    for m in re.finditer(r"([^{}]*)\{([^{}]*)\}", css):
        sel = m.group(1)
        if re.search(r"\.(entry-content|wp-block-post-content)\s+\.alt-wrap\s+(p|h2|h3)\b", sel):
            out.append(css[i:m.start()])
            i = m.end()
            removed += 1
    out.append(css[i:])
    assert removed >= 2, "found %d blocks to strip; the fix moved" % removed
    return "".join(out)


class _Measured(unittest.TestCase):
    """Loads a fixture in headless Chrome and returns the audit's own rows."""

    @classmethod
    def setUpClass(cls):
        if not find_chrome():
            raise unittest.SkipTest(
                "no Chrome/Chromium on this machine, so rendered contrast could "
                "not be measured. This is UNKNOWN, not a pass: run "
                "`python3 railway/contrast_audit.py` where a browser exists.")

    def _rows(self, css, theme="dark"):
        html = FIXTURE % {"plugin": css, "theme": THEME_SHIM, "site": SITE_OVERRIDE}
        try:
            with Browser(width=1280, height=900) as page:
                page.call("Emulation.setEmulatedMedia", {
                    "features": [{"name": "prefers-color-scheme", "value": theme}]})
                page.call("Page.navigate", {"url": "about:blank"})
                page.eval_js(
                    "(function(){document.open();document.write(%s);"
                    "document.close();return true;})()" % json.dumps(html))
                page.eval_js("document.documentElement.setAttribute("
                             "'data-theme', %s)" % json.dumps(theme))
                rows = page.eval_js(contrast_audit.PROBE_JS)
        except CDPUnavailable as exc:
            raise unittest.SkipTest("could not launch Chrome: %s" % exc)
        self.assertTrue(rows, "the fixture rendered no text at all, so this "
                              "measured nothing")
        return rows


class DarkContrastTests(_Measured):

    def test_the_shipped_stylesheet_clears_aa_under_the_site_override(self):
        rows = self._rows(CSS.read_text(), "dark")
        bad = contrast_audit.violations(rows)
        self.assertEqual(
            [], [(b["sel"], b["color"], b["bg"], b["ratio"]) for b in bad],
            "text below WCAG AA in dark, with the site override applied")

    def test_light_is_not_regressed_by_the_dark_fix(self):
        rows = self._rows(CSS.read_text(), "light")
        bad = contrast_audit.violations(rows)
        self.assertEqual(
            [], [(b["sel"], b["color"], b["bg"], b["ratio"]) for b in bad],
            "the dark fix darkened light text")

    def test_the_headings_and_paragraphs_are_actually_being_measured(self):
        # Guards the fixture itself. If a selector change ever stops these from
        # rendering, the two tests above would pass by measuring nothing.
        rows = self._rows(CSS.read_text(), "dark")
        sels = " ".join(r["sel"] for r in rows)
        for needle in ("h2.alt-why-summary", "h3.alt-browse-heading",
                       "p.alt-hero-thesis", "p.alt-chart-note"):
            self.assertIn(needle, sels, "fixture no longer renders %s" % needle)


# An <svg> <text> paints with `fill`, not `color`. The live audit
# (run 41060622435, 2026-10-30) reported `rgb(64,72,88)` ("text", the
# selector an unlabelled SVG <text> gets) on `rgb(45,45,44)` for the
# /how-long-should-a-resume-be/ article in dark: 1.50:1, well under AA. That
# element's `color` never gets touched by the plugin's footer-ink overrides
# in layoffs.css - only `fill` does, via `fill: currentColor` - so a probe
# that reads `color` reports the stale pre-override value forever, whether
# or not the glyph actually repainted. These two fixtures pin the fix: an
# element whose fill is genuinely wrong must still fail, and one whose fill
# was correctly overridden (color left stale, exactly the production shape)
# must not.
SVG_TEXT_BROKEN = """<!doctype html>
<html><head><style>.wrap{background:#2d2d2c}</style></head>
<body><div class="wrap"><svg width="140" height="30">
<text x="0" y="20" style="fill:#404858">unreadable</text>
</svg></div></body></html>
"""

SVG_TEXT_FIXED_VIA_FILL = """<!doctype html>
<html><head><style>.wrap{background:#2d2d2c}
#fixed{fill:#e3e7ef !important}</style></head>
<body><div class="wrap">
<div style="color:#404858"><svg width="140" height="30">
<text id="fixed" x="0" y="20" style="fill:currentColor">readable</text>
</svg></div></div></body></html>
"""


class SVGTextPaintsWithFillNotColorTests(_Measured):

    def _probe(self, html):
        try:
            with Browser(width=400, height=300) as page:
                page.call("Page.navigate", {"url": "about:blank"})
                page.eval_js(
                    "(function(){document.open();document.write(%s);"
                    "document.close();return true;})()" % json.dumps(html))
                return page.eval_js(contrast_audit.PROBE_JS)
        except CDPUnavailable as exc:
            raise unittest.SkipTest("could not launch Chrome: %s" % exc)

    def test_svg_text_with_a_genuinely_unconverted_fill_still_fails(self):
        rows = self._probe(SVG_TEXT_BROKEN)
        bad = contrast_audit.violations(rows)
        self.assertTrue(bad, "an SVG <text> painted at 1.5:1 via `fill` was "
                             "not flagged - the probe is blind to `fill`")

    def test_svg_text_whose_fill_was_overridden_is_not_a_false_positive(self):
        # Same literal `color:#404858` sitting on the element as production's
        # footer markup carries; only `fill` was ever repainted. Reading
        # `color` here used to report this as 1.5:1 when the pixels the
        # reader sees are ~11:1.
        rows = self._probe(SVG_TEXT_FIXED_VIA_FILL)
        bad = contrast_audit.violations(rows)
        self.assertEqual(
            [], [(b["sel"], b["color"], b["bg"], b["ratio"]) for b in bad],
            "a correctly-overridden `fill` was reported as a violation "
            "because the probe read the stale `color` instead")


# An SVG <text> can sit on a <rect>/<circle>/<path> painted earlier in the
# SAME <svg>, which is not a CSS background at all - `backdrop()` walks DOM
# ancestors only, so it cannot see it and falls through to whatever is behind
# the whole <svg>. The live site's "atr" logo mark is exactly this: a 48x48
# `<rect fill="#4F7257">` with a `<text fill="#FAFAF8">` on top of it, a
# self-contained icon that is never painted on the page background at all.
# The run that broke (41309554129, 2026-11-01) reported `rgb(250,250,248)` on
# `rgb(250,250,248)` (1.00:1) and on `rgb(244,241,234)` (1.08:1) - the PAGE's
# background, not the icon's own green tile, which is really ~5.18:1.
SVG_TEXT_ON_ITS_OWN_SHAPE = """<!doctype html>
<html><head></head>
<body style="background:#fafaf8">
<svg width="48" height="48">
<rect width="48" height="48" fill="#4F7257"></rect>
<text x="24" y="32" text-anchor="middle" fill="#FAFAF8">atr</text>
</svg>
</body></html>
"""

SVG_TEXT_WITH_NO_COVERING_SHAPE = """<!doctype html>
<html><head></head>
<body style="background:#fafaf8">
<svg width="48" height="48">
<text x="0" y="32" fill="#FAFAF8">atr</text>
</svg>
</body></html>
"""


class SVGTextOnAPaintedShapeTests(_Measured):

    def _probe(self, html):
        try:
            with Browser(width=400, height=300) as page:
                page.call("Page.navigate", {"url": "about:blank"})
                page.eval_js(
                    "(function(){document.open();document.write(%s);"
                    "document.close();return true;})()" % json.dumps(html))
                return page.eval_js(contrast_audit.PROBE_JS)
        except CDPUnavailable as exc:
            raise unittest.SkipTest("could not launch Chrome: %s" % exc)

    def test_text_painted_on_its_own_opaque_shape_is_not_a_false_positive(self):
        rows = self._probe(SVG_TEXT_ON_ITS_OWN_SHAPE)
        bad = contrast_audit.violations(rows)
        self.assertEqual(
            [], [(b["sel"], b["color"], b["bg"], b["ratio"]) for b in bad],
            "a logo mark painted on its own tile (~5.18:1) was reported "
            "against the page background behind the whole icon instead")
        self.assertEqual("rgb(79,114,87)", rows[0]["bg"],
                          "expected the measured backdrop to be the rect's "
                          "own fill, not the page background")

    def test_text_with_no_covering_shape_still_fails(self):
        # Same foreground colour as the fixture above, but nothing paints
        # behind it within the <svg> - this is a real 1:1 defect and must
        # still be caught; the fix must not blind the probe to SVG text in
        # general, only teach it about a shape that genuinely covers it.
        rows = self._probe(SVG_TEXT_WITH_NO_COVERING_SHAPE)
        bad = contrast_audit.violations(rows)
        self.assertTrue(bad, "SVG text with no backdrop shape at all and a "
                             "foreground matching the page was not flagged")


class TheGuardCanActuallyFailTests(_Measured):
    """With the fix removed, the audit MUST report the original defect.

    This is the half that makes the two tests above mean something. It is also
    the reproduction of the live incident: same override, same tokens, same
    markup, and the plugin's winning declarations taken back out.
    """

    def test_removing_the_fix_reproduces_the_unreadable_page(self):
        rows = self._rows(_strip_the_fix(CSS.read_text()), "dark")
        bad = contrast_audit.violations(rows)
        self.assertTrue(bad, "the audit passed a page whose headings and "
                             "paragraphs are hard-coded #1a1a1a/#2a2a2a on a "
                             "#12141a background: it cannot catch the defect "
                             "it exists for")
        worst = min(b["ratio"] for b in bad)
        self.assertLess(worst, 1.5, "expected the reproduction to land near "
                                    "1:1, got %.2f" % worst)

    def test_it_names_the_elements_a_reader_lost(self):
        rows = self._rows(_strip_the_fix(CSS.read_text()), "dark")
        flagged = {b["sel"] for b in contrast_audit.violations(rows)}
        for needle in ("h2.alt-why-summary", "p.alt-hero-thesis"):
            self.assertIn(needle, flagged,
                          "%s vanished for the reader and the audit did not "
                          "flag it" % needle)


class ProbeArithmeticTests(unittest.TestCase):
    """The ratio maths, on values with a known answer. No browser needed.

    The first run of the audit reported twenty violations that were entirely
    its own measurement: `.alt-btn` carries `transition: background .15s`, so
    reading a computed background in the same task that flipped the theme
    returned the PREVIOUS colour. A guard that invents failures gets muted as
    fast as one that misses them, so the freeze is asserted here.
    """

    def test_the_thresholds_are_the_wcag_aa_ones(self):
        self.assertEqual(contrast_audit.AA_NORMAL, 4.5)
        self.assertEqual(contrast_audit.AA_LARGE, 3.0)

    def test_violations_uses_the_large_text_threshold_for_large_text(self):
        rows = [
            {"sel": "h1", "ratio": 3.2, "large": True, "color": "", "bg": ""},
            {"sel": "p", "ratio": 3.2, "large": False, "color": "", "bg": ""},
        ]
        got = [v["sel"] for v in contrast_audit.violations(rows)]
        self.assertEqual(got, ["p"])

    def test_the_audit_disables_transitions_before_measuring(self):
        self.assertIn("transition: none !important", contrast_audit.FREEZE_CSS)
        self.assertIn("animation: none !important", contrast_audit.FREEZE_CSS)

    def test_it_measures_both_matched_and_mismatched_theme_combinations(self):
        # A reader on a dark OS who picks Light exercises a different half of
        # the stylesheet than either matched combination.
        combos = {(os_s, attr) for _, os_s, attr in contrast_audit.THEMES}
        self.assertIn(("dark", None), combos, "the default for a dark-OS "
                                              "reader is not being measured")
        self.assertIn(("dark", "light"), combos)
        self.assertIn(("light", "dark"), combos)

    def test_an_unmeasurable_run_is_not_a_pass(self):
        src = (ROOT / "railway/contrast_audit.py").read_text()
        self.assertIn("return 3", src, "no UNKNOWN exit path")
        self.assertRegex(src, r"RESULT: UNKNOWN")


class ATransientLaunchFlakeIsRetriedNotReportedUnknown(unittest.TestCase):
    """The deploy contrast step reddened main twice on 2026-08-26 (runs
    32946362017 and its retry) with "Chrome never exposed a debug target: timed
    out" at ONE viewport width while every other width PASSED — a fresh headless
    Chrome that wedged on launch and would have come straight up on a clean
    relaunch. So the launch is retried. The bar this must clear: a transient
    launch flake heals, but a Chrome that genuinely will not come up STAYS
    UNKNOWN (CDPUnavailable -> exit 3), never a pass.
    """

    def _browser(self):
        import cdp
        b = cdp.Browser(width=1280, height=900)
        return cdp, b

    def test_a_transient_connect_timeout_is_retried_and_then_succeeds(self):
        cdp, b = self._browser()
        calls = {"n": 0}

        def flaky_launch(self, chrome):
            calls["n"] += 1
            if calls["n"] == 1:
                # Exactly the failure the real _wait_for_target raises.
                raise cdp.CDPUnavailable(
                    'Chrome never exposed a debug target: timed out')
            return None  # a clean relaunch connects

        with mock.patch.object(cdp, "find_chrome", lambda: "/usr/bin/chrome"), \
                mock.patch.object(cdp.Browser, "_launch", flaky_launch), \
                mock.patch.object(cdp.Browser, "_teardown", lambda self: None), \
                mock.patch.object(cdp.time, "sleep", lambda *_a: None):
            entered = b.__enter__()
        self.assertIs(entered, b, "a retried launch that connects must succeed")
        self.assertEqual(calls["n"], 2, "the launch was not retried")

    def test_a_persistent_launch_failure_stays_unknown(self):
        cdp, b = self._browser()
        calls = {"n": 0}

        def dead_launch(self, chrome):
            calls["n"] += 1
            raise cdp.CDPUnavailable(
                'Chrome never exposed a debug target: timed out')

        with mock.patch.object(cdp, "find_chrome", lambda: "/usr/bin/chrome"), \
                mock.patch.object(cdp.Browser, "_launch", dead_launch), \
                mock.patch.object(cdp.Browser, "_teardown", lambda self: None), \
                mock.patch.object(cdp.time, "sleep", lambda *_a: None):
            with self.assertRaises(cdp.CDPUnavailable):
                b.__enter__()
        self.assertEqual(calls["n"], cdp.LAUNCH_ATTEMPTS,
                         "every attempt must be spent before giving up")

    def test_the_retry_never_turns_unknown_into_a_pass(self):
        """A persistent launch failure surfaces as CDPUnavailable, which
        contrast_audit routes to UNKNOWN (exit 3), the same as before this
        change. The retry only ever heals a flake or preserves the UNKNOWN."""
        cdp, b = self._browser()
        with mock.patch.object(cdp, "find_chrome", lambda: "/usr/bin/chrome"), \
                mock.patch.object(cdp.Browser, "_launch",
                                  lambda self, chrome: (_ for _ in ()).throw(
                                      cdp.CDPUnavailable('timed out'))), \
                mock.patch.object(cdp.Browser, "_teardown", lambda self: None), \
                mock.patch.object(cdp.time, "sleep", lambda *_a: None):
            with self.assertRaises(cdp.CDPUnavailable) as ctx:
                b.__enter__()
        self.assertIn("UNKNOWN", str(ctx.exception))

    def test_a_missing_chrome_is_not_retried(self):
        """A missing browser is not a transient launch flake — it is UNKNOWN
        immediately, and _launch is never even reached."""
        cdp, b = self._browser()
        launched = {"n": 0}

        def counted_launch(self, chrome):
            launched["n"] += 1

        with mock.patch.object(cdp, "find_chrome", lambda: None), \
                mock.patch.object(cdp.Browser, "_launch", counted_launch), \
                mock.patch.object(cdp.time, "sleep", lambda *_a: None):
            with self.assertRaises(cdp.CDPUnavailable):
                b.__enter__()
        self.assertEqual(launched["n"], 0, "a missing Chrome must not be retried")


if __name__ == "__main__":
    unittest.main()
