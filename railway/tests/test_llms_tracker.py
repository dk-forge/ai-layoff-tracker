"""todo#1853 AI search: /blog/ai-layoff-tracker/llms.txt carries quotable
figures with an "as of" date and a source page, taken from the press page's
own cached bundle, never computed a third way."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAIN = ROOT / "wordpress-plugin" / "ai-layoff-tracker" / "ai-layoff-tracker.php"
STUBS = (
    "function home_url($p = '') { return 'https://example.org/blog' . $p; }\n"
    "function alt_atr_cta_url($c) { return 'https://asktherecruiter.com/resume-score?utm_source=ai-layoff-tracker&utm_campaign=' . $c; }\n"
    "function rest_url($p = '') { return 'https://example.org/blog/wp-json/' . $p; }\n"
)
PS = {"split": {"year": 2026, "as_of": "Nov 18, 2026", "to_date": 77526, "calendar": 90000, "later": 12474},
      "tiers": {"t1": 1000, "t2": 2345, "t3": 50, "box": 4000, "year": 2026}}


def _fn(name):
    src = MAIN.read_text()
    m = re.search(r"\nfunction %s\(.*?\n}\n" % name, src, re.S)
    assert m, name
    return m.group(0)


@unittest.skipUnless(shutil.which("php"), "UNKNOWN, NOT RUN: php not installed")
class TrackerLlms(unittest.TestCase):
    def _php(self, expr):
        src = STUBS + "".join(_fn(n) for n in ("alt_llms_txt_content", "alt_llms_is_tracker_request",
                                                "alt_tracker_llms_txt_content",
                                                # the sentence builder it shares with the hub (todo#1881 item 10)
                                                "alt_key_number_lines", "alt_key_numbers_html"))
        p = subprocess.run(["php", "-r", src + expr], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        return p.stdout

    def _txt(self, ps):
        return self._php("echo alt_tracker_llms_txt_content(json_decode(%s, true));" % json.dumps(json.dumps(ps)))

    def test_strict_classification_does_not_identify_the_speaker(self):
        text = self._txt(PS)
        self.assertIn("The tracker classifies", text)
        self.assertIn("the employer cites AI or automation as a cause", text)
        self.assertIn("paraphrase the employer", text)
        self.assertIn("reporter’s own interpretation belongs only in the broad count", text)
        self.assertIn("news reports", text)
        self.assertIn("not necessarily a direct employer quote", text)
        self.assertNotIn("quote on file", text)
        self.assertNotIn("layoffs companies attribute", text)

    def test_quotable_figures_have_date_number_and_source(self):
        out = self._txt(PS)
        self.assertEqual(out.count("https://example.org/blog/contact/"), 1)
        self.assertIn("## Quotable figures (as of Nov 18, 2026)", out)
        self.assertIn("documents 77,526 documented job cuts that took effect in 2026 so far, "
                      "counted by the date each cut takes effect", out)
        self.assertIn("Source: https://example.org/blog/ai-layoff-tracker/press/\n", out)
        # no anchor that the press page only renders sometimes
        self.assertNotIn("#alt-press-period", out)
        # the AI tiers are a calendar-year count on another definition: linked, not restated
        self.assertNotIn("attributed to AI", out)
        self.assertIn("resume-score?utm_source=ai-layoff-tracker&utm_campaign=llms_txt", out)
        for line in out.splitlines():
            if line.startswith("- As of"):
                self.assertIn("Source: https://", line)

    def test_cold_cache_prints_no_figures(self):
        for ps in (False, {}, {"split": {"as_of": "", "to_date": 5}},
                   {"split": {"as_of": "Nov 18, 2026", "to_date": 5}}):  # no year: never "in 0"
            out = self._txt(ps)
            self.assertNotIn("Quotable figures", out)
            self.assertEqual(out.count("https://example.org/blog/contact/"), 1)
            self.assertIn("# AI Layoff Tracker", out)

    def test_cold_cache_falls_back_to_the_last_good_dated_split(self):
        body = _fn("alt_serve_llms_txt")
        self.assertIn("get_option('alt_llms_press_figures')", body)
        press = (ROOT / "wordpress-plugin" / "ai-layoff-tracker" / "templates" / "page-press.php").read_text()
        self.assertIn("update_option('alt_llms_press_figures', array('split' => $alt_ps['split']), false);", press)

    def test_only_the_tracker_path_gets_the_tracker_file(self):
        for uri, want in (("/blog/ai-layoff-tracker/llms.txt", "true"), ("/blog/llms.txt", "false"),
                          ("/blog/talent-intelligence-tracker/llms.txt", "false"), ("/llms.txt", "false"),
                          ("/blog/x/ai-layoff-tracker/llms.txt", "false"),
                          ("/blog/talent-intelligence-tracker/ai-layoff-tracker/llms.txt", "false")):
            self.assertEqual(self._php("var_export(alt_llms_is_tracker_request(%s));" % json.dumps(uri)), want, uri)


class TrackerLlmsIsServedNotWritten(unittest.TestCase):
    """The tracker file is answered by PHP, never written to disk (Codex P2 on #695).

    Measured 2026-11-18: /blog/ai-layoff-tracker/llms.txt reaches PHP on
    production (200, X-Robots-Tag: noindex and charset=utf-8, which only
    alt_serve_llms_txt sends; the static root file carries neither). Writing a
    file there would create a real ai-layoff-tracker/ directory in the WordPress
    root, the hub page's own slug, and the `!-d` rewrite condition would then
    stop WordPress from routing the tracker page at all.
    """

    def test_static_writer_targets_only_root_files(self):
        body = _fn("alt_write_static_files")
        self.assertNotIn("ai-layoff-tracker/", body)
        self.assertNotIn("alt_tracker_llms_txt_content", body)
        self.assertNotIn("ai-layoff-tracker/", _fn("alt_llms_sync"))

    def test_handler_answers_the_tracker_path_first(self):
        body = _fn("alt_serve_llms_txt")
        self.assertLess(body.index("alt_llms_is_tracker_request($uri)"), body.index("echo alt_llms_txt_published();"))


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(shutil.which("php"), "UNKNOWN, NOT RUN: php not installed")
class HubKeyNumbers(TrackerLlms):
    """todo#1881 item 10: the hub block prints the llms.txt sentence, dated."""

    def test_block_matches_llms_and_is_dated(self):
        ps = {"split": {"as_of": "2026-11-18", "to_date": 812345, "year": 2026}}
        enc = json.dumps(json.dumps(ps))
        html = self._php("function esc_attr($s){return htmlspecialchars($s,ENT_QUOTES);} function esc_html($s){return htmlspecialchars($s,ENT_QUOTES);} function esc_url($s){return $s;}"
                         "echo alt_key_numbers_html(json_decode(%s, true));" % enc)
        txt = self._txt(ps)
        self.assertIn('Key numbers (updated <time datetime="2026-11-18">November 18, 2026</time>)', html)
        self.assertIn("812,345 documented job cuts that took effect in 2026 so far", html)
        self.assertEqual(html.count('id="alt-figure-effective-cuts"'), 1)
        self.assertEqual(html.count('href="https://example.org/blog/ai-layoff-tracker/#alt-figure-effective-cuts"'), 1)
        self.assertIn("812,345 documented job cuts that took effect in 2026 so far", txt)

    def test_human_as_of_gets_an_iso_datetime(self):
        # The live bundle's as_of reads "Nov 18, 2026"; datetime must be ISO.
        ps = {"split": {"as_of": "Nov 18, 2026", "to_date": 5, "year": 2026}}
        html = self._php("function esc_attr($s){return $s;} function esc_html($s){return $s;} function esc_url($s){return $s;}"
                         "echo alt_key_numbers_html(json_decode(%s, true));" % json.dumps(json.dumps(ps)))
        self.assertIn('<time datetime="2026-11-18">November 18, 2026</time>', html)

    def test_cold_cache_prints_nothing(self):
        out = self._php("function esc_attr($s){return $s;} function esc_html($s){return $s;} function esc_url($s){return $s;} echo alt_key_numbers_html(false);")
        self.assertEqual(out, "")

    def test_hub_renders_it(self):
        tpl = (Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
               / "templates" / "page-tracker.php").read_text()
        self.assertIn("echo alt_key_numbers_html(alt_key_numbers_bundle());", tpl)


@unittest.skipUnless(shutil.which("php"), "PHP required")
class FullMap(unittest.TestCase):
    def test_full_handler_is_scoped_and_reuses_press_bundle(self):
        src = STUBS + "".join(_fn(n) for n in (
            "alt_serve_llms_txt", "alt_llms_is_tracker_request", "alt_llms_txt_content",
            "alt_tracker_llms_txt_content", "alt_key_number_lines"))
        src += "function alt_figure_cache_key($k){return $k;} function get_transient($k){return false;}"
        src += "function get_option($k){return json_decode(%s,true);}" % json.dumps(json.dumps(PS))
        for uri in ("/blog/ai-layoff-tracker/llms-full.txt?x=1", "/blog/llms-full.txt",
                    "/blog/talent-intelligence-tracker/llms-full.txt", "/blog/foo?x=/llms-full.txt"):
            out = subprocess.check_output(["php", "-r", src + "$_SERVER['REQUEST_URI']=" +
                                           json.dumps(uri) + ";alt_serve_llms_txt();"], text=True)
            if uri.startswith("/blog/ai-layoff-tracker/"):
                self.assertIn("As of Nov 18, 2026", out)
                self.assertIn("77,526", out)
                self.assertIn("https://example.org/blog/ai-layoff-tracker/corrections/", out)
                self.assertEqual(out.count("https://example.org/blog/contact/"), 1)
            else:
                self.assertEqual(out, "")
