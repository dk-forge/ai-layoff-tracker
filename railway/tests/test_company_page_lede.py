"""The company page's first paragraph answers "<company> layoffs <year>" (todo#3476).

Behavioural: the PHP helpers are extracted from the plugin source and run
under the php CLI, so a change to the sentence is caught by what it prints and
not by a grep. Skipped when php is not installed (deployment CI lints PHP).
"""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "wordpress-plugin/ai-layoff-tracker"
MODULE = (PLUGIN / "includes/company-directory.php").read_text()
TEMPLATE = (PLUGIN / "templates/page-company-directory.php").read_text()


def _function(name):
    m = re.search(r"^function %s\(.*?^}\n" % name, MODULE, re.S | re.M)
    assert m, name
    return m.group(0)


def _run(data_php, label="Rockstar Games"):
    code = "<?php\n" + _function("alt_company_directory_headline_year") + _function("alt_company_evidence_label") + _function("alt_company_directory_lede") + \
        "$data = %s;\necho json_encode(array(alt_company_directory_headline_year($data), alt_company_directory_lede($data, %r)));\n" % (data_php, label)
    out = subprocess.run(["php", "-r", code[5:]], capture_output=True, text=True, check=True).stdout
    import json
    return json.loads(out)


@unittest.skipUnless(shutil.which("php"), "php not installed")
class LedeTests(unittest.TestCase):
    def test_latest_dated_entry_leads_with_count_date_evidence_and_ai(self):
        year, lede = _run("""array('last_date'=>'2026-11-27','total_jobs'=>1688,'ai_events'=>1,'events'=>array(
            array('layoff_date'=>'2026-11-27','job_count'=>1600,'source_type'=>'news','verification_level'=>'bronze'),
            array('layoff_date'=>'2025-10-30','job_count'=>34,'verification_level'=>'warn')))""")
        self.assertEqual(year, "2026")
        self.assertTrue(lede.startswith("Rockstar Games layoffs 2026: the latest recorded entry is dated 2026-11-27, 1,600 jobs"))
        self.assertIn("backed by a news report", lede)
        self.assertIn("1,688 jobs across 2 recorded entries", lede)
        self.assertIn("1 entry is attributed to AI by the employer", lede)
        self.assertLess(len(lede.split()), 100, "the answer must sit inside the first 100 words")

    def test_evidence_names_follow_the_source_even_when_levels_overlap(self):
        for kind, level, evidence in (
            ("erm", "silver", "the European Restructuring Monitor"),
            ("news", "gold", "a news report"),
            ("8K", "gold", "an SEC filing"),
            ("press_release", "silver", "a press release"),
            ("", "bronze", ""),
            ("warn", "gold", "a government notice"),
            ("unknown", "silver", ""),
        ):
            with self.subTest(source=kind):
                _, lede = _run(f"""array('last_date'=>'2026-10-07','events'=>array(
                    array('layoff_date'=>'2026-10-07','source_type'=>'{kind}',
                          'verification_level'=>'{level}','job_count'=>253)))""")
                if evidence:
                    self.assertIn("backed by " + evidence + " with the source linked below.", lede)
                else:
                    self.assertNotIn("backed by", lede)

    def test_event_evidence_uses_document_type_not_verification_level(self):
        self.assertIn("$alt_level = alt_company_evidence_label($alt_event);", TEMPLATE)
        self.assertNotIn("$alt_verif[", TEMPLATE)
        for kind, country, expected in (
            ("erm", "Finland", "European Restructuring Monitor"),
            ("press_release", "", "Press release"),
            ("warn", "Canada", "Government notice"),
            ("warn", "United States", "State WARN notice"),
            ("8K", "", "SEC filing"),
            ("news", "", "News report"),
            ("federal_rif", "", "Federal reduction-in-force record"),
            ("unknown", "", ""),
            ("", "", ""),
        ):
            with self.subTest(source=kind):
                code = _function("alt_company_evidence_label") + (
                    f"echo alt_company_evidence_label(['source_type'=>'{kind}',"
                    f"'country'=>'{country}','verification_level'=>'silver']);")
                self.assertEqual(subprocess.check_output(["php", "-r", code], text=True), expected)

    def test_us_warn_notice_is_identified_by_country_and_source(self):
        _, lede = _run("""array('last_date'=>'2026-10-07','events'=>array(
            array('layoff_date'=>'2026-10-07','source_type'=>'warn',
                  'country'=>'United States','verification_level'=>'gold')))""")
        self.assertIn("backed by a state WARN notice", lede)

    def test_year_is_the_latest_entry_year_not_the_current_year(self):
        year, lede = _run("array('last_date'=>'2023-03-01','total_jobs'=>10,'ai_events'=>0,'events'=>array(array('layoff_date'=>'2023-03-01','job_count'=>10)))")
        self.assertEqual(year, "2023")
        self.assertIn("layoffs 2023", lede)
        self.assertNotIn("AI", lede)

    def test_no_dated_entry_gives_no_lede_and_no_year(self):
        year, lede = _run("array('last_date'=>'','total_jobs'=>5,'ai_events'=>0,'events'=>array(array('layoff_date'=>'','job_count'=>5)))")
        self.assertEqual(year, "")
        self.assertEqual(lede, "")

    def test_missing_job_count_drops_the_clause_without_a_hedge(self):
        _, lede = _run("array('last_date'=>'2026-01-02','total_jobs'=>0,'ai_events'=>0,'events'=>array(array('layoff_date'=>'2026-01-02','job_count'=>0)))")
        self.assertIn("dated 2026-01-02, with the source linked below.", lede)

    def test_future_effective_entry_decides_both_year_and_entry(self):
        # Rows arrive past-first, future-effective last; the lede must describe the
        # entry the headline year comes from (Codex review finding on #753).
        year, lede = _run("""array('last_date'=>'2027-01-15','total_jobs'=>1650,'ai_events'=>0,'events'=>array(
            array('layoff_date'=>'2026-11-27','job_count'=>1600),
            array('layoff_date'=>'2027-01-15','job_count'=>50)))""")
        self.assertEqual(year, "2027")
        self.assertIn("layoffs 2027: the latest recorded entry is dated 2027-01-15, 50 jobs", lede)

    def test_template_renders_year_in_h1_and_the_lede_escaped(self):
        self.assertIn("alt_company_directory_headline_year($alt_dir)", TEMPLATE)
        self.assertIn('<p class="alt-company-lede"><?php echo esc_html($alt_lede); ?></p>', TEMPLATE)


if __name__ == "__main__":
    unittest.main()
