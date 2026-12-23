"""Plan language sets announced=true; executed or filed cuts do not (row 188906)."""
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
from plan_guard import text_announces_plan  # noqa: E402

PLANS = [
    "German plants ponder future after VW board backs 50,000 job cuts",
    "Acme plans to cut 2,000 jobs over the next two years",
    "Acme will cut 1,500 positions across Europe",
    "Acme to cut up to 3,000 jobs as it restructures",
    "Acme says it could eliminate roles by 2030 as part of a cost programme",
    "Acme seeks to shed 800 staff",
    "Acme plans to cut 1,000 jobs, according to an SEC filing",
    "Acme will cut 900 roles after a 60-day notice period, it already told investors",
    "Estimate-based coverage aside, Acme plans to cut 700 jobs",
    "Acme board backs 4,000 job cuts, already approved in principle",
]
EXECUTED = [
    "Acme has cut 1,200 jobs this week, the company confirmed",
    "Acme laid off 400 workers on Monday",
    "Acme will lay off 1,200 workers, according to a WARN notice filed Monday",
    "Acme began laying off staff at its Ohio plant",
    "Acme cuts 500 jobs at its Leeds site",
    "Workers were laid off at the Acme plant",
    "Kroger starts corporate layoffs as part of plan to cut 3,000 jobs",
    "GM will permanently lay off 1,140 employees effective Jan. 5",
    "Estimate: 9% x 12,300 employees = 1,107 (rounded) will be cut",
    "Acme will cut 300 jobs, a notice was filed with the state",
]


def _entry(text, source="news"):
    return {"raw_text": text, "filing_date": "2026-09-05", "source_type": source,
            "source_name": "Example", "source_url": "https://example.test/a",
            "verification_level": "bronze"}


def _parsed(count=50000, announced=False):
    return {"is_layoff_event": True, "company_name": "Volkswagen", "job_count": count,
            "job_count_max": count, "layoff_date": "2026-09-05", "confidence": 50,
            "ai_causation": "unknown", "ai_language": None, "reason_tags": [],
            "announced": announced}


class PlanLanguage(unittest.TestCase):
    def test_plan_phrases_are_plans(self):
        for t in PLANS:
            self.assertTrue(text_announces_plan(t), t)

    def test_executed_or_filed_cuts_are_not_plans(self):
        for t in EXECUTED:
            self.assertFalse(text_announces_plan(t), t)

    def test_empty_text_is_not_a_plan(self):
        self.assertFalse(text_announces_plan(""))
        self.assertFalse(text_announces_plan(None))


class Finalize(unittest.TestCase):
    def test_net_target_is_not_a_gross_cut_even_in_a_filing(self):
        # Endava 6-K, accession 0001193125-26-506141 (todo#4332).
        text = ("The Company is targeting a net headcount reduction of at least "
                "1,300 employees and a measurable increase in utilization by the "
                "end of fiscal 2027 compared to March 31, 2026. From March 31 "
                "through November 30, 2026, the Company reduced staffing by "
                "approximately 2,300 employees while hiring approximately 1,500 individuals.")
        for source in ("sec", "news"):
            with self.subTest(source=source):
                self.assertIsNone(finalize_extraction(_parsed(1300), _entry(text, source)))

    def test_net_target_does_not_hide_separately_reported_cuts(self):
        target = "Acme targets a net headcount reduction of 1300 employees."
        for count in (1300, 300):
            with self.subTest(count=count):
                text = target + f" Acme laid off {count} workers on Monday."
                row = finalize_extraction(_parsed(count), _entry(text, "sec"))
                self.assertEqual(row["job_count"], count)


    def test_vw_board_backs_row_is_announced_even_when_the_model_says_false(self):
        row = finalize_extraction(_parsed(), _entry(PLANS[0]))
        self.assertTrue(row["announced"])

    def test_the_model_flag_still_counts_on_its_own(self):
        row = finalize_extraction(_parsed(500, announced=True), _entry(EXECUTED[4]))
        self.assertTrue(row["announced"])

    def test_an_executed_cut_stays_verified(self):
        row = finalize_extraction(_parsed(1200), _entry(EXECUTED[0]))
        self.assertFalse(row["announced"])

    def test_filings_are_never_announced_whatever_the_text(self):
        for source in ("sec", "warn"):
            row = finalize_extraction(_parsed(), _entry(PLANS[0], source))
            self.assertFalse(row["announced"], source)


if __name__ == "__main__":
    unittest.main()
