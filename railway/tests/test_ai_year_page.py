"""/ai-layoffs-<year>/ (includes/ai-year-page.php): no totals in the title or
description, a zero drops its sentence, noindex under ten entries, wired in."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "wordpress-plugin/ai-layoff-tracker"
MOD = PLUGIN / "includes/ai-year-page.php"
STUB = ("define('ABSPATH','/');function add_action(...$a){}function add_filter(...$a){}"
        "function home_url($p='/'){return 'https://x.example/blog'.$p;}"
        "function alt_breadcrumbs_root(){return [['name'=>'Blog','url'=>'u'],['name'=>'T','url'=>'t']];}"
        f"require '{MOD}';")


def run(code):
    return subprocess.run(["php", "-r", STUB + code], capture_output=True, text=True, check=True).stdout


class Wiring(unittest.TestCase):
    def test_loaded_and_template_exists(self):
        self.assertIn("includes/ai-year-page.php';", (PLUGIN / "ai-layoff-tracker.php").read_text())
        self.assertTrue((PLUGIN / "templates/page-ai-year.php").exists())

    def test_the_virtual_route_gets_the_shared_assets(self):
        # A route that is not is_singular() ships with NO stylesheet unless it is
        # listed in alt_page_needs_assets() (Codex finding on #863).
        self.assertIn("alt_ai_year_is_request()) return true",
                      (PLUGIN / "ai-layoff-tracker.php").read_text())

    def test_rewrite_flush_is_keyed_on_version_and_year(self):
        self.assertIn("ALT_VERSION . '|' . alt_ai_year_value()", MOD.read_text())

    def test_sitemap_and_route_registered(self):
        src = MOD.read_text()
        self.assertIn("layoff-ai-year-sitemap", src)
        self.assertIn("add_rewrite_rule('^ai-layoffs-(", src)


@unittest.skipUnless(shutil.which("php"), "UNKNOWN, NOT RUN: no php binary")
class Behaviour(unittest.TestCase):
    def test_title_and_description_carry_no_digits_but_the_year(self):
        t = run("echo alt_ai_year_title(2026);")
        d = run("echo alt_ai_year_description(2026);")
        self.assertEqual(t, "AI Layoffs 2026: Job Cuts by Company and Industry")
        self.assertIn("the tracker classifies", d)
        self.assertNotIn("employers attributed", d)
        self.assertLess(len(t), 60)
        self.assertEqual("".join(c for c in d if c.isdigit()), "2026")

    def test_intro_states_figures_and_basis(self):
        s = run("echo alt_ai_year_intro(['year'=>2026,'entries'=>40,'jobs'=>69031,'verified_jobs'=>1000000]);")
        self.assertIn("40 documented layoff entries", s)
        self.assertIn("69,031 jobs", s)
        self.assertIn("7%", s)
        self.assertIn("effective date", s)

    def test_annual_copy_distinguishes_classification_from_speaker(self):
        s = run("echo alt_ai_year_intro(['year'=>2026,'entries'=>1,'jobs'=>500,'verified_jobs'=>2000]);")
        self.assertIn("The tracker classifies", s)
        self.assertIn("who cited AI", s)
        self.assertNotIn("employer itself said", s)
        template = (PLUGIN / "templates/page-ai-year.php").read_text()
        self.assertNotIn("Employer-attributed", template)
        self.assertNotIn("the employer attributed", template)

    def test_small_share_is_not_inflated_to_one_percent(self):
        s = run("echo alt_ai_year_intro(['year'=>2026,'entries'=>1,'jobs'=>1,'verified_jobs'=>10000]);")
        self.assertIn("less than 1% of the 10,000", s)

    def test_intro_drops_a_zero_instead_of_printing_it(self):
        s = run("echo alt_ai_year_intro(['year'=>2026,'entries'=>0,'jobs'=>0,'verified_jobs'=>0]);")
        self.assertNotIn(" 0 ", s)
        self.assertNotIn("0 jobs", s)
        self.assertIn("effective date", s)

    def test_indexable_at_ten_entries_only(self):
        self.assertEqual(run("var_export(alt_ai_year_indexable(9));"), "false")
        self.assertEqual(run("var_export(alt_ai_year_indexable(10));"), "true")

    def test_trail_ends_on_the_page(self):
        t = run("echo json_encode(alt_ai_year_trail(['year'=>2026,'url'=>'https://x.example/blog/ai-layoffs-2026/']));")
        self.assertIn("AI layoffs 2026", t)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(shutil.which("php"), "UNKNOWN, NOT RUN: no php binary")
class Years(unittest.TestCase):
    def test_the_next_year_has_a_page_before_it_starts(self):
        now = "strtotime('2026-12-24')"
        self.assertEqual(run(f"echo implode(',', alt_ai_years({now}));"), "2026,2027")
        self.assertEqual(run(f"echo alt_ai_year_status(2026, {now});"), "current")
        self.assertEqual(run(f"echo alt_ai_year_status(2027, {now});"), "upcoming")

    def test_a_finished_year_stays_listed_as_an_archive(self):
        now = "strtotime('2027-03-01')"
        self.assertEqual(run(f"echo implode(',', alt_ai_years({now}));"), "2026,2027,2028")
        self.assertEqual(run(f"echo alt_ai_year_status(2026, {now});"), "archive")

    def test_each_year_has_its_own_address(self):
        self.assertEqual(run("echo alt_ai_year_url(2027);"), "https://x.example/blog/ai-layoffs-2027/")

    def test_rewrite_rule_lists_every_year(self):
        self.assertIn("implode('|', alt_ai_years())", MOD.read_text())
