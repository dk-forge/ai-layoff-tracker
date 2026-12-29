"""California and Missouri are 'not collected since 29 December 2026' (Dk's card
answer, todo#4361). That exact pair stops counting as drift and says so in the
status text; any other state going dark must still turn the status red."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import source_freshness as sf  # noqa: E402
import warn_import as wi  # noqa: E402


def _ledger(*states):
    return {"sources": {f"warn:{s}": {"state": sf.UNAVAILABLE} for s in states}}


class NotCollected(unittest.TestCase):
    def test_exactly_ca_and_mo_when_the_ledger_marks_them(self):
        self.assertEqual(wi.not_collected_states(_ledger("CA", "MO", "AR")), ["CA", "MO"])

    def test_a_state_the_ledger_no_longer_marks_is_judged_again(self):
        self.assertEqual(wi.not_collected_states(_ledger("MO")), ["MO"])
        self.assertEqual(wi.not_collected_states(_ledger()), [])

    def test_the_committed_ledger_marks_both(self):
        self.assertEqual(wi.not_collected_states(), ["CA", "MO"])

    def test_status_text_names_them_with_the_date(self):
        text = wi.with_not_collected_note("all: 1 upserted", ["CA", "MO"])
        self.assertIn("CA, MO not collected since 29 December 2026", text)
        self.assertEqual(wi.with_not_collected_note("all: 1 upserted", []), "all: 1 upserted")

    def _counts(self, **over):
        c = {s: 100 for s in ("IL", "IN", "NJ", "OR", "VA", "WI", "TN", "MD")}
        c["IL"] = 3200
        c.update(over)
        return c

    def test_ca_and_mo_at_zero_are_not_drift_once_excluded(self):
        expected = [s for s in ["CA", "MO", "IL", "IN", "NJ", "OR", "VA", "WI", "TN", "MD"]
                    if s not in wi.not_collected_states(_ledger("CA", "MO"))]
        floors = {"CA": 17915, "MO": 381, "IL": 3169}
        self.assertEqual(wi.detect_generic_state_drift(self._counts(), expected, floors), [])

    def test_any_other_state_going_dark_still_turns_red(self):
        expected = [s for s in ["CA", "MO", "IL", "IN", "NJ", "OR", "VA", "WI", "TN", "MD"]
                    if s not in wi.not_collected_states(_ledger("CA", "MO"))]
        floors = {"IL": 3169}
        self.assertEqual(wi.detect_generic_state_drift(self._counts(IL=0), expected, floors), ["IL"])
        self.assertEqual(wi.detect_generic_state_drift(self._counts(NJ=0), expected, floors), ["NJ"])


if __name__ == "__main__":
    unittest.main()
