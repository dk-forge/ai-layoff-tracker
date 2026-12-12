"""The AI flag follows the cause: only an employer-attributed cause may set ai_explicit."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

INC = Path(__file__).resolve().parents[2] / 'wordpress-plugin' / 'ai-layoff-tracker' / 'includes'


def _php_fn(name):
    src = (INC / 'cpt.php').read_text()
    m = re.search(r'function %s\(.*?\n}\n' % name, src, re.S)
    return m.group(0)


@unittest.skipUnless(shutil.which('php'), 'php not installed')
class AiFlagGuard(unittest.TestCase):
    def allowed(self, cause):
        code = ('function sanitize_key($v){return strtolower(preg_replace("/[^a-z0-9_\\\\-]/i","",$v));}'
                + _php_fn('alt_allowed_ai_causation') + _php_fn('alt_normalize_ai_causation')
                + _php_fn('alt_ai_explicit_allowed')
                + 'echo alt_ai_explicit_allowed(%s) ? "yes" : "no";' % repr(cause).replace("'", '"'))
        return subprocess.run(['php', '-r', code], capture_output=True, text=True, check=True).stdout

    def test_only_employer_attributed_causes_allow_the_flag(self):
        for cause in ('primary_cause', 'contributing_cause'):
            self.assertEqual('yes', self.allowed(cause), cause)
        for cause in ('context_only', 'unknown', 'ai_linked', 'selection_or_operations',
                      'explicitly_denied', '', 'garbage'):
            self.assertEqual('no', self.allowed(cause), cause)

    def test_row_writer_and_duplicate_graft_use_the_rule(self):
        db = (INC / 'db.php').read_text()
        api = (INC / 'api.php').read_text()
        self.assertIn("alt_ai_explicit_allowed($row['ai_causation'] ?? 'unknown')", db)
        self.assertIn("alt_ai_explicit_allowed($meta_in['ai_causation'] ?? 'unknown')", api)
        self.assertIn("alt_ai_explicit_allowed($c['ai_cause'])", api)
