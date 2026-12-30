"""A subset slice is credited only with the removals that left IT.

2026-12-30 17:36Z: us_all_time fell 87,120 jobs on 44 entries over 1.6 days. The window
held Dk's 29 Dec removals, all disclosed: 86 rows, 204,125 jobs, of which 113,107 sat in
NON-US rows. account_for_disclosures subtracted all 204,125 from the US slice and read the
remainder as "+117,005 arriving on 42 entries", which is the real +3,898 of arrivals plus
113,107 of non-US removals credited to the wrong slice. The log already states each
removal's in-slice share (`us_jobs`); the check ignored it for movement and used it only
for containment."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import data_integrity as di  # noqa: E402
from corrections_reader import DisclosedRemovals  # noqa: E402

# The five removal entries of 29 Dec 2026 as the live /corrections log carries them.
DEC29 = [
    {"date": "2026-12-29", "action": "removed", "count": 12, "jobs": 994, "us_jobs": 994},
    {"date": "2026-12-29", "action": "removed", "count": 57, "jobs": 4731, "us_jobs": 4731},
    {"date": "2026-12-29", "action": "removed", "count": 6, "jobs": 82000, "us_jobs": 53000},
    {"date": "2026-12-29", "action": "removed", "count": 4, "jobs": 13200, "us_jobs": 6500},
    {"date": "2026-12-29", "action": "removed", "count": 7, "jobs": 103200, "us_jobs": 24500},
]
# What the live check observed: 8,115,546 -> 8,028,426 on 52,551 -> 52,507 entries.
D_JOBS, D_ENTRIES = -87120, -44
FLOOR, BASE_MEAN, FACTOR = 20000.0 * 1.6, 8115546 / 52551.0, 12


def disclosed(entries):
    return DisclosedRemovals(consulted=True, rows=sum(e["count"] for e in entries), entries=list(entries))


def account(entries, side_field="us_jobs", d_jobs=D_JOBS, d_entries=D_ENTRIES):
    return di.account_for_disclosures(disclosed(entries), d_jobs, d_entries, FLOOR, BASE_MEAN, FACTOR,
                                      side_field=side_field)


class ScopedCredit(unittest.TestCase):
    def test_the_29_dec_window_is_explained_by_the_removals_that_left_the_us(self):
        state, line = account(DEC29)
        self.assertEqual(state, di.PASS)
        self.assertIn("89,725", line)           # 994 + 4,731 + 53,000 + 6,500 + 24,500
        self.assertIn("+2,605", line)
        self.assertIn("114,400 more disclosed jobs left rows outside", line)

    def test_unscoped_credit_is_what_produced_the_false_fail(self):
        state, line = account(DEC29, side_field=None)
        self.assertIsNone(state)
        self.assertIn("+117,005", line)

    def test_the_same_us_drop_with_no_removal_inside_the_us_still_fails(self):
        """The guard must still be able to fail: the same 87,120 drop, every disclosed
        removal sitting outside the US (us_jobs 0), is a drop nothing explains."""
        outside = [dict(e, us_jobs=0) for e in DEC29]
        state, line = account(outside)
        self.assertIsNone(state, "removals that left non-US rows must not clear a US drop")
        self.assertIn("-87,120", line)

    def test_a_us_drop_far_larger_than_the_disclosed_us_removals_still_fails(self):
        # 200,000 more jobs gone than the log accounts for: beyond any allowance
        state, line = account(DEC29, d_jobs=D_JOBS - 200000)
        self.assertIsNone(state)
        self.assertIn("-197,395", line)

    def test_a_removal_with_no_stated_share_is_unknown_not_zero_and_not_all_inside(self):
        entries = DEC29[:4] + [{"date": "2026-12-29", "action": "removed", "count": 7, "jobs": 103200}]
        state, line = account(entries)
        self.assertEqual(state, di.UNKNOWN)
        self.assertIn("cannot be placed", line)

    def test_an_unmeasured_entry_is_still_unknown(self):
        entries = DEC29 + [{"date": "2026-12-29", "action": "merged", "count": 3}]
        self.assertEqual(account(entries)[0], di.UNKNOWN)

    def test_zero_headcount_us_rows_that_left_still_count_as_entries(self):
        """Codex P2: us_jobs 0 does not mean no US row left. 30 zero-headcount US rows
        removed while 30 US rows totalling 30,000 jobs arrive leaves d_entries 0 and
        +30,000 jobs; with floor 20,000, mean 100, factor 12 the 30 removed rows still
        widen the arrival allowance to 36,000, so this is not an unexplained movement."""
        entries = [{"date": "2026-12-30", "action": "removed", "count": 30, "jobs": 0, "us_jobs": 0}]
        state, line = di.account_for_disclosures(
            disclosed(entries), 30000, 0, 20000.0, 100.0, 12, side_field="us_jobs")
        self.assertEqual(state, di.PASS)
        self.assertIn("36,000", line)

    def test_a_slice_without_a_side_field_is_credited_in_full_as_before(self):
        # worldwide: -200,227 on -49 against 204,125 disclosed leaves +3,898, ordinary
        state, line = account(DEC29, side_field=None, d_jobs=-200227, d_entries=-49)
        self.assertEqual(state, di.PASS)
        self.assertIn("+3,898", line)

    def test_a_removal_cannot_explain_a_us_rise_it_did_not_cause(self):
        # a RISE of 400,000 on +44 entries, with 89,725 removed: 490k would have had to arrive
        state, _ = account(DEC29, d_jobs=400000, d_entries=44)
        self.assertIsNone(state)


class WiredIntoTheMovementCheck(unittest.TestCase):
    def test_movement_invariant_passes_side_field_for_us_and_none_for_worldwide(self):
        src = (Path(__file__).resolve().parent.parent / "data_integrity.py").read_text()
        self.assertIn("side_field=CONTAINMENT_SIDE_FIELDS.get(h.name)", src)
        self.assertEqual(di.CONTAINMENT_SIDE_FIELDS.get("us_all_time"), "us_jobs")
        self.assertIsNone(di.CONTAINMENT_SIDE_FIELDS.get("worldwide_all_time"))


if __name__ == "__main__":
    unittest.main()
