"""A subset slice is credited only with the removals that left IT.

2026-12-30 17:36Z: us_all_time fell 87,120 jobs on 44 entries over 1.6 days. The window
held Dk's 29 Dec removals, all disclosed: 86 rows, 204,125 jobs, of which 89,725 left US rows
and 114,400 left non-US rows (us_jobs). account_for_disclosures subtracted all 204,125 from the
US slice and read the remainder as "+117,005 arriving on 42 entries", which is the real +2,605
of US arrivals plus the 114,400 of non-US removals credited to the wrong slice (worldwide
arrivals were +3,898: +2,605 US and +1,293 non-US). The log already states each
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

    def test_zero_headcount_removals_make_the_row_bound_matter_so_it_is_unknown(self):
        """Codex P2: us_jobs 0 does not mean no US row left. 30 zero-headcount rows removed
        while 30 US rows totalling 30,000 jobs arrive (d_entries 0, floor 20,000, mean 100,
        factor 12) pass only if those 30 rows were US rows. The log does not say: UNKNOWN."""
        entries = [{"date": "2026-12-30", "action": "removed", "count": 30, "jobs": 0, "us_jobs": 0}]
        state, line = di.account_for_disclosures(
            disclosed(entries), 30000, 0, 20000.0, 100.0, 12, side_field="us_jobs")
        self.assertEqual(state, di.UNKNOWN)
        self.assertIn("depends on how many US rows", line)

    def test_non_us_removals_cannot_widen_the_allowance_for_a_us_fall(self):
        """Independent review of 645c0870: 30 entirely non-US rows (100,000 jobs, us_jobs 0)
        and a US fall of 30,000 on 0 entries (floor 20,000, mean 100, factor 12). Crediting
        the 30 rows made 36,000 of allowance and a pass with no US removal disclosed. It must
        never be a PASS."""
        entries = [{"date": "2026-12-30", "action": "removed", "count": 30, "jobs": 100000, "us_jobs": 0}]
        state, _ = di.account_for_disclosures(
            disclosed(entries), -30000, 0, 20000.0, 100.0, 12, side_field="us_jobs")
        self.assertNotEqual(state, di.PASS)

    def test_rows_known_to_be_us_rows_still_widen_the_allowance(self):
        """An entry that took US jobs left at least one US row, so with enough of them the
        verdict is the same at both ends and stays a PASS."""
        entries = [{"date": "2026-12-30", "action": "removed", "count": 1, "jobs": 5000, "us_jobs": 5000}]
        # residual -55,000 is past the 20,000 floor, so only the allowance can clear it:
        # 1 row x mean 10,000 x 12 = 120,000 at the low end, 120,000 at the high end
        state, line = di.account_for_disclosures(
            disclosed(entries), -60000, 0, 20000.0, 10000.0, 12, side_field="us_jobs")
        self.assertEqual(state, di.PASS)
        self.assertIn("within what those rows carry", line)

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
