"""Single entry pages carry real context, never a ranking, and a failed read prints nothing for its part."""
import subprocess
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
INC = PLUGIN / "includes" / "entry-context.php"

PHP = r"""<?php
define('ABSPATH', '/');
function esc_html($s){return htmlspecialchars((string)$s);}
function esc_url($s){return htmlspecialchars((string)$s);}
function number_format_i18n($n){return number_format($n);}
require %s;
echo alt_entry_context_render(array(
  'company'=>'Acme','source_sentence'=>alt_entry_context_source_sentence('8K','gold'),
  'employer_total'=>3,'employer_others'=>array(array('url'=>'https://x/a/','date'=>'2025-01-02','jobs'=>40)),
  'cell_total'=>12,'industry'=>'Technology','place'=>'Germany','year'=>2025,
  'links'=>array(array('url'=>'https://x/i/','label'=>'Technology layoffs in the tracker'))));
echo "\n---\n";
echo alt_entry_context_render(array(
  'company'=>'Acme','source_sentence'=>alt_entry_context_source_sentence('news','bronze'),
  'employer_total'=>null,'employer_others'=>array(),'cell_total'=>null,
  'industry'=>'Technology','place'=>'Germany','year'=>2025,'links'=>array()));
"""


SENT = r"""<?php
define('ABSPATH', '/');
function esc_html($s){return htmlspecialchars((string)$s);}
function alt_trust_tier($t,$l){return in_array(strtolower($t),array('8k','warn','federal_rif','filing'),true) && strtolower($l)!=='bronze' ? 'verified' : 'reported';}
require %s;
foreach (array(array('news','gold'),array('warn','bronze'),array('warn','gold'),array('erm','silver'),array('','')) as $p) echo alt_entry_context_source_sentence($p[0],$p[1]), "\n";
"""


class EntryContext(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = subprocess.run(["php", "-r", PHP.replace("<?php", "") % repr(str(INC))], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        cls.full, cls.failed = out.stdout.split("\n---\n")

    def test_full_block_has_employer_events_cell_count_and_links(self):
        self.assertIn("Acme has 3 sourced events", self.full)
        self.assertIn("2025-01-02", self.full)
        self.assertIn("12 sourced events in Technology in Germany", self.full)
        self.assertIn("SEC filing", self.full)
        self.assertIn("https://x/i/", self.full)

    def test_counts_are_framed_as_records_not_rankings(self):
        self.assertIn("not a measure of how many cuts happened", self.full)
        for word in ("most layoffs", "highest", "worst", "top "):
            self.assertNotIn(word, self.full.lower())

    def test_failed_reads_print_no_figures(self):
        self.assertNotIn("sourced events in", self.failed)
        self.assertNotIn("has ", self.failed)
        self.assertIn("news report", self.failed)

    def test_source_sentence_follows_source_type_not_level(self):
        out = subprocess.run(["php", "-r", SENT.replace("<?php", "") % repr(str(INC))], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        news_gold, warn_bronze, warn_gold, erm_silver, unknown = out.stdout.splitlines()
        self.assertIn("news report", news_gold)
        self.assertNotIn("SEC", news_gold)
        self.assertIn("WARN notice", warn_bronze)
        self.assertIn("reported, not verified", warn_bronze)
        self.assertNotIn("news", warn_bronze)
        self.assertNotIn("reported, not verified", warn_gold)
        self.assertIn("European Restructuring Monitor", erm_silver)
        self.assertNotIn("employer", erm_silver.split("which")[0])
        self.assertEqual(unknown, "The source for this entry is linked above.")

    def test_rows_without_a_page_still_listed_and_placeholder_places_dropped(self):
        src = INC.read_text()
        self.assertIn("$o['url'] !== '' ?", src)
        self.assertNotIn("if ($url === '' || $url === $self_url) continue;", src)
        self.assertIn("'multiple countries'", src)

    def test_two_events_with_same_date_and_count_but_own_pages_both_show(self):
        src = INC.read_text()
        self.assertIn("if ($url === '' && (string) ($row['layoff_date']", src)
        self.assertIn("(string) ($row['source_url'] ?? '') === (string) ($e['source_url'] ?? '')", src)

    def test_only_complete_reads_are_cached(self):
        src = INC.read_text()
        self.assertIn("if ($reads_ok && !empty($e['id'])) set_transient", src)

    def test_template_prints_it_and_main_file_requires_it_guarded(self):
        self.assertIn("alt_entry_context_html($e)", (PLUGIN / "templates" / "single-layoff.php").read_text())
        self.assertIn("is_readable(ALT_PLUGIN_DIR . 'includes/entry-context.php')", (PLUGIN / "ai-layoff-tracker.php").read_text())


if __name__ == "__main__":
    unittest.main()
