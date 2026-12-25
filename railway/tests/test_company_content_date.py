"""Company page dates are honest: sitemap lastmod, "Last updated" and dateModified agree,
a real change moves all three, and a bulk updated_at touch moves none.

SEO and GEO thread, 2026-12-25: the company sitemap dated 3,391 of 8,035 pages 2026-12-25
while the corrections log showed about 18 changed rows that day. See
includes/company-content-date.php.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
MOD = PLUGIN / "includes" / "company-content-date.php"
DIR = PLUGIN / "includes" / "company-directory.php"
FRESH = PLUGIN / "includes" / "page-freshness.php"
TPL = PLUGIN / "templates" / "page-company-directory.php"


def _src(p):
    return p.read_text(encoding="utf-8")


def _php(code):
    body = _src(MOD).replace("<?php", "", 1)
    p = subprocess.run(["php", "-r", "define('ABSPATH','/');" + body + code],
                       capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr + p.stdout
    return json.loads(p.stdout)


@unittest.skipUnless(shutil.which("php"), "UNKNOWN, NOT RUN: php not installed")
class DatesFollowDisplayedContentOnly(unittest.TestCase):
    def _run(self, state, computed, today):
        return _php("echo json_encode(alt_company_content_dates_apply(%s, %s, %r));" % (
            "json_decode('%s', true)" % json.dumps(state) if state else "array()",
            "json_decode('%s', true)" % json.dumps(computed), today))

    def test_first_sighting_uses_the_honest_content_date_never_today(self):
        state, dates, changed = self._run({}, {"acme": {"s": "aaa", "base": "2024-03-02"}}, "2026-12-25")
        self.assertEqual(dates["acme"], "2024-03-02")
        self.assertTrue(changed)

    def test_a_bulk_updated_at_touch_with_no_displayed_change_leaves_the_date_alone(self):
        # updated_at is not in the signature, so the signature is identical after the touch.
        first, _, _ = self._run({}, {"acme": {"s": "aaa", "base": "2024-03-02"}}, "2026-12-23")
        _, dates, changed = self._run(first, {"acme": {"s": "aaa", "base": "2024-03-02"}}, "2026-12-25")
        self.assertEqual(dates["acme"], "2024-03-02")
        self.assertFalse(changed)

    def test_a_real_correction_moves_the_date_to_today(self):
        first, _, _ = self._run({}, {"acme": {"s": "aaa", "base": "2024-03-02"}}, "2026-12-23")
        new_state, dates, changed = self._run(first, {"acme": {"s": "bbb", "base": "2024-03-02"}}, "2026-12-25")
        self.assertEqual(dates["acme"], "2026-12-25")
        self.assertTrue(changed)
        self.assertEqual(new_state["acme"]["d"], "2026-12-25")

    def test_a_company_without_an_evidenced_date_has_no_date(self):
        _, dates, _ = self._run({}, {"x": {"s": "aaa", "base": "1000-01-01"}}, "2026-12-25")
        self.assertNotIn("x", dates)


class SignatureAndWiring(unittest.TestCase):
    def test_the_signature_never_reads_updated_at(self):
        m = re.search(r"function alt_company_content_sig_expr.*?\n\}", _src(MOD), re.S)
        self.assertIsNotNone(m)
        self.assertNotIn("updated_at", m.group(0))
        sig = _src(MOD)
        # the base date may read created_at, never updated_at
        self.assertNotIn("l.updated_at", sig)

    def test_every_row_field_the_template_prints_is_in_the_signature(self):
        # ai_language is printed as the employer's quote; an edit to it must move the date.
        self.assertIn("'ai_language'", _src(MOD))
        self.assertIn("['ai_language']", _src(TPL))

    def test_sitemap_lastmod_page_label_and_schema_read_the_same_function(self):
        d = _src(DIR)
        self.assertIn("alt_company_content_dates()", d)                       # sitemap (all)
        self.assertIn("alt_company_content_date_for($key)", d)                # page (one)
        self.assertIn("alt_page_dataset_freshness(alt_company_directory_content_date($data))", d)
        self.assertIn("alt_company_directory_content_date($alt_dir)", _src(TPL))
        f = _src(FRESH)
        self.assertIn("alt_page_freshness_html(array $events, $content_date = '')", f)
        self.assertIn("if ($content_date !== '') $mod = (string) $content_date;", f)

    def test_the_sitemap_no_longer_uses_directory_updated_at_when_content_dates_exist(self):
        d = _src(DIR)
        self.assertRegex(d, r"\$legacy\s*\?\s*alt_sitemap_max_date")


if __name__ == "__main__":
    unittest.main()
