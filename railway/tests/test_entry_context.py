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
  'company'=>'Acme','source_sentence'=>alt_entry_context_source_sentence('gold'),
  'employer_total'=>3,'employer_others'=>array(array('url'=>'https://x/a/','date'=>'2025-01-02','jobs'=>40)),
  'cell_total'=>12,'industry'=>'Technology','place'=>'Germany','year'=>2025,
  'links'=>array(array('url'=>'https://x/i/','label'=>'Technology layoffs in the tracker'))));
echo "\n---\n";
echo alt_entry_context_render(array(
  'company'=>'Acme','source_sentence'=>alt_entry_context_source_sentence('bronze'),
  'employer_total'=>null,'employer_others'=>array(),'cell_total'=>null,
  'industry'=>'Technology','place'=>'Germany','year'=>2025,'links'=>array()));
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

    def test_template_prints_it_and_main_file_requires_it_guarded(self):
        self.assertIn("alt_entry_context_html($e)", (PLUGIN / "templates" / "single-layoff.php").read_text())
        self.assertIn("is_readable(ALT_PLUGIN_DIR . 'includes/entry-context.php')", (PLUGIN / "ai-layoff-tracker.php").read_text())


if __name__ == "__main__":
    unittest.main()
