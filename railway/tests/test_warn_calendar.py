"""A malformed effective date must not mask a usable state filing date."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sources.warn import _date_from, _to_iso_date  # noqa: E402


class WarnCalendarTests(unittest.TestCase):
    def test_impossible_effective_date_falls_through_to_notice(self):
        for value in ("2026-02-29", "4/31/26", "Beginning: September 31, 2026"):
            with self.subTest(value=value):
                row = {"effective": value, "notice date": "08/19/2026"}
                self.assertEqual(_date_from(row, ["effective"], ["notice"]), "2026-08-19")

    def test_no_valid_date_stays_empty(self):
        for value in ("2025-00-01", "2026-13-02", "02/30/2024", "Feb 0, 2024",
                      "11/1/202", "2026-01-123", "1/1/20267"):
            with self.subTest(value=value):
                self.assertEqual(_to_iso_date(value), "")

    def test_valid_leap_dates_and_prose_keep_the_first_date(self):
        for value in ("2024-2-29 00:00:00", "2/29/24",
                      "Beginning: February 29, 2024; Ending: March 1, 2024"):
            with self.subTest(value=value):
                self.assertEqual(_to_iso_date(value), "2024-02-29")
