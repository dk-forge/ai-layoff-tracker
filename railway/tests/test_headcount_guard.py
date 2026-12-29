"""A headcount change, a petition or an old plan is held, not counted (28 Dec 2026).

Fixtures are the stored text of the four rows the accuracy check found, plus real
layoffs of the same period that must still get through.
"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.modules.setdefault("openai", SimpleNamespace())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _requests_stub import install as _install_requests  # noqa: E402
_install_requests()

from extractor import finalize_extraction  # noqa: E402
from headcount_guard import count_is_not_a_cut  # noqa: E402

CISCO = "Cisco Cuts Jobs Again In November, Workforce Down 8,000 Over Two Years - BW People"
INTEL = "Intel Reportedly Begins New Round of Global IT Layoffs; Workforce Down 7,300 YoY - TrendForce"
INTEL_BODY = ("The company employed 81,100 people as of September 26. This represented a decline of "
              "4,000 from 85,100 at the end of 2025 and 7,300 from 88,400 a year earlier.")
GOOGLE = "Google員工怒了！4500人聯名上書CEO拒絕「Email裁員」：AI 不該是變相砍人藉口 - T客邦"
GOOGLE_EN = "More than 4,500 Google employees signed a petition to Sundar Pichai demanding layoff protections."
SSA = ("Under the DOGE initiative, the SSA had planned a reduction in its workforce starting in early "
       "2025. It had planned to lay off around 12% of its workforce, roughly 7,000 employees.")

WELLS = "Wells Fargo announces more layoffs as workforce shrinks by over 10,000 The latest cuts come as financial firms reduce jobs despite stronger earnings."
RITE_AID = ("At this point, Rite Aid operates 1,277 stores and three distribution centers in 15 states and employs "
            "about 24,500 people. Stores will remain open and operating, but plans are to liquidate all locations unless a buyer comes forward.")
APPLE = ("Earlier this month, we reported on Apple's shelved plan to replace 5,000 AppleCare advisers with AI agents. "
         "The technology is already live on the phone line. The job cuts are paused.")
ROCKSTAR_URL = "https://www.lostiempos.com/actualidad/opinion/20261127/columna/gta-sacrificio-dignidad-despojo-soberania"
ROCKSTAR_VOTE = "Más de mil 600 empleados de Rockstar Games votan para formar un sindicato antes del estreno de GTA 6."

REAL = {
    "total_and_cut": (500, "Acme, which employs about 5,000 people, laid off 500 of them on Tuesday."),
    "paused_hiring": (400, "Acme paused hiring in March and is now cutting 400 jobs, the company said."),
    "lucid": (1500, "Lucid Motors is laying off 18% of its workforce, or around 1,500 employees, just four months after the EV maker cut 12% of its staff."),
    "gm": (1140, "GM will permanently lay off 1,140 employees at Factory Zero in Detroit effective Jan. 5, 2026."),
    "epic": (1000, "Epic Games has announced that it is laying off 1,000 employees."),
    "mixed": (500, "Acme laid off 500 employees this week, cutting its headcount by 10% since last year."),
    "plan_now": (800, "Acme said it will cut 800 jobs. It had announced a hiring freeze in 2025."),
    "context": (500, "After cutting 10,000 jobs in 2025, Acme announced 500 new cuts on Tuesday, the company said."),
    "reduce": (1000, "Acme is reducing its headcount by 1,000 jobs, the company said in a memo."),
}


def _entry(text, date="2026-11-19"):
    return {"raw_text": text, "filing_date": date, "source_type": "news", "source_name": "Example",
            "source_url": "https://example.test/a", "verification_level": "bronze"}


def _parsed(count, company="Acme"):
    return {"is_layoff_event": True, "company_name": company, "job_count": count, "job_count_max": count,
            "layoff_date": "2026-11-19", "confidence": 50, "ai_causation": "unknown",
            "ai_language": None, "reason_tags": []}


class NotACut(unittest.TestCase):
    def test_workforce_down_over_two_years_is_a_headcount_change(self):
        self.assertIn("headcount", count_is_not_a_cut(8000, CISCO, "2026-11-20"))

    def test_workforce_down_year_on_year_is_a_headcount_change(self):
        self.assertIn("headcount", count_is_not_a_cut(7300, INTEL, "2026-11-19"))
        self.assertIn("headcount", count_is_not_a_cut(7300, INTEL_BODY, "2026-11-19"))

    def test_signatures_on_a_petition_are_not_layoffs(self):
        self.assertIn("petition", count_is_not_a_cut(4500, GOOGLE, "2026-07-23"))
        self.assertIn("petition", count_is_not_a_cut(4500, GOOGLE_EN, "2026-07-23"))

    def test_a_plan_from_before_the_article_year_is_held(self):
        self.assertIn("old plan", count_is_not_a_cut(7000, SSA, "2026-03-07"))

    def test_the_same_old_plan_text_in_its_own_year_is_not_held(self):
        self.assertIsNone(count_is_not_a_cut(7000, SSA, "2025-02-28"))

    def test_an_unrelated_layoff_clause_cannot_hide_the_petition(self):
        text = "Acme laid off 20 workers while 4,500 employees signed a petition demanding job protections."
        self.assertIn("petition", count_is_not_a_cut(4500, text, "2026-07-23"))
        row = finalize_extraction(_parsed(4500), _entry(text))
        self.assertIn("petition", row["held_reason"])

    def test_a_workforce_that_shrinks_by_n_is_a_headcount_change(self):
        self.assertIn("headcount", count_is_not_a_cut(10000, WELLS, "2026-11-22"))

    def test_total_employees_are_not_the_number_cut(self):
        self.assertIn("total staff", count_is_not_a_cut(24500, RITE_AID, "2025-05-05"))

    def test_a_shelved_or_paused_plan_is_not_a_layoff(self):
        self.assertIn("paused plan", count_is_not_a_cut(5000, APPLE, "2026-10-23"))

    def test_an_opinion_or_column_page_is_held_not_counted(self):
        from headcount_guard import source_is_opinion
        self.assertTrue(source_is_opinion(ROCKSTAR_URL))
        self.assertFalse(source_is_opinion("https://www.reuters.com/business/acme-cuts-jobs-2026-11-19/"))
        entry = dict(_entry("Acme will lay off 1,600 employees, the company said."), source_url=ROCKSTAR_URL)
        row = finalize_extraction(_parsed(1600), entry)
        self.assertIsNotNone(row)
        self.assertIn("opinion", row["held_reason"])

    def test_the_seven_rows_found_on_29_dec_are_held(self):
        for count, text in ((8000, CISCO), (7300, INTEL), (10000, WELLS), (24500, RITE_AID), (5000, APPLE)):
            row = finalize_extraction(_parsed(count), _entry(text))
            self.assertTrue(row and row.get("held_reason"), (count, text[:40]))

    def test_the_same_number_as_total_staff_and_as_layoffs_is_not_held(self):
        text = "Acme employs 500 people. Acme laid off 500 employees today."
        self.assertIsNone(count_is_not_a_cut(500, text, "2026-11-19"))

    def test_real_layoffs_still_get_through(self):
        for name, (n, text) in REAL.items():
            self.assertIsNone(count_is_not_a_cut(n, text, "2026-11-19"), name)

    def test_a_held_row_is_returned_with_a_reason_not_dropped(self):
        row = finalize_extraction(_parsed(8000, "Cisco"), _entry(CISCO))
        self.assertIsNotNone(row)
        self.assertIn("headcount", row["held_reason"])

    def test_a_real_layoff_has_no_held_reason(self):
        n, text = REAL["gm"]
        row = finalize_extraction(_parsed(n, "General Motors"), _entry(text))
        self.assertIsNotNone(row)
        self.assertFalse(row.get("held_reason"))


if __name__ == "__main__":
    unittest.main()
