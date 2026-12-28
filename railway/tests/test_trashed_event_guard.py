"""A trashed event must not come back through another outlet's report."""
import json
import re
import subprocess
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
DB = (PLUGIN / "includes" / "db.php").read_text()
API = (PLUGIN / "includes" / "api.php").read_text()


def _fn(src, name):
    m = re.search(r"function " + re.escape(name) + r"\(.*?\n}\n", src, re.S)
    assert m, name
    return m.group(0)


HARNESS = r"""
define('DAY_IN_SECONDS', 86400); define('ALT_TRASHED_EVENT_DAYS', 7); define('ALT_TRASHED_EVENT_ANY_DATE_FROM', 10000);
$GLOBALS['opt'] = [];
function get_option($k) { return $GLOBALS['opt'][$k] ?? false; }
function update_option($k, $v, $a = null) { $GLOBALS['opt'][$k] = $v; }
function alt_company_key($n) { return strtolower(preg_replace('/[^a-z0-9]/i', '', preg_replace('/\b(ag|inc|corp)\b/i', '', $n))); }
""" + "".join(_fn(DB, n) for n in ("alt_trashed_events", "alt_record_trashed_event", "alt_trashed_event_kind", "alt_trashed_event_match"))


def _php(body):
    p = subprocess.run(["php", "-r", HARNESS + body], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class TrashedEventGuard(unittest.TestCase):
    def test_same_company_amount_and_week_is_refused(self):
        r = _php("alt_record_trashed_event('Volkswagen AG', '2026-09-03', 50000);"
                 "echo json_encode([alt_trashed_event_match('Volkswagen', '2026-09-05', 50000),"
                 "alt_trashed_event_match('Volkswagen', '2026-09-10', 50000)]);")
        self.assertEqual(r, [True, True])

    def test_other_amount_company_or_far_date_is_allowed(self):
        r = _php("alt_record_trashed_event('Volkswagen AG', '2026-09-03', 50000);"
                 "echo json_encode([alt_trashed_event_match('Volkswagen', '2026-09-05', 25000),"
                 "alt_trashed_event_match('Audi', '2026-09-05', 50000),"
                 "alt_trashed_event_match('Volkswagen', '', 50000)]);")
        self.assertEqual(r, [False, False, False])

    def test_big_story_far_date_is_held_not_refused_and_small_is_allowed(self):
        r = _php("alt_record_trashed_event('Acme', '2026-09-03', 5000);"
                 "alt_record_trashed_event('Microsoft', '2026-11-16', 60000);"
                 "echo json_encode([alt_trashed_event_kind('Acme', '2026-09-30', 5000),"
                 "alt_trashed_event_kind('Microsoft', '2026-10-27', 60000),"
                 "alt_trashed_event_match('Microsoft', '2026-10-27', 60000),"
                 "alt_trashed_event_kind('Microsoft', '2026-11-18', 60000),"
                 "alt_trashed_event_kind('Microsoft', '2026-10-27', 59000)]);")
        self.assertEqual(r, ["", "far", False, "near", ""])

    def test_add_holds_a_far_dated_big_match_with_a_reason(self):
        self.assertIn("alt_trashed_event_kind($company, $layoff_date, $job_count) === 'far'", API)
        self.assertIn("possible re-report of a trashed story", API)

    def test_unusable_rows_are_not_recorded_and_the_list_is_capped(self):
        r = _php("$a = alt_record_trashed_event('', '2026-09-03', 5); $b = alt_record_trashed_event('X', 'bad', 5);"
                 "$c = alt_record_trashed_event('X', '2026-09-03', 0);"
                 "for ($i = 1; $i <= 520; $i++) alt_record_trashed_event('Co' . $i, '2026-09-03', $i);"
                 "echo json_encode([$a, $b, $c, count(alt_trashed_events())]);")
        self.assertEqual(r, [False, False, False, 500])

    def test_every_trash_path_records_the_event(self):
        for call in ("$out, $row);", "$out, $tr);"):
            self.assertIn(call, DB)
        self.assertEqual(DB.count("company, layoff_date"), 3)

    def test_ingest_checks_it_for_non_warn_sources_before_the_fuzzy_guard(self):
        at = API.index("alt_trashed_event_match($company")
        self.assertLess(at, API.index("alt_fuzzy_dupe_exists($company, $layoff_date"))
        self.assertIn("$incoming_source !== 'warn'", API[at - 120:at])


if __name__ == "__main__":
    unittest.main()
