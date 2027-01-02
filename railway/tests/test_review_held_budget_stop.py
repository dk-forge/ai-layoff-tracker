"""review_held.py: a spend-ceiling stop must not redden the daily run.

THE DEFECT, from a red run on 2026-12-31 (workflow run 52922588039).
`ALT_PAID_READS` was off (per-run ceiling / monthly cap); both referees
raised `spend.PaidReadsOff`; `review_one` had no way to say that, so the row
"stayed HELD" exactly as it would for a genuine two-referee disagreement, and
`main()` counted it into `left`, which exits 3 and turns the scheduled run
red. That is the same conflation CLAUDE.md already names and
`test_budget_stop_is_not_a_failure.py` already pins for five other modules:
"a budget stop is UNDECIDED, never a verdict, and never a red run." A
disagreement or unreadable source still needs a human and must still redden;
a referee the spend guard never let speak does not.

Hermetic: no network, no key, no spend. ``adjudicate_row.gather_evidence``
and ``adjudicate_row.ask_referee`` are stubbed directly.
"""
import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

RAILWAY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAILWAY))
sys.path.insert(0, str(Path(__file__).resolve().parent))
# openai/requests are optional at import time in the modules under test;
# stub them so the import is deterministic regardless of what is installed
# (requests via the one shared installer, see _requests_stub.py).
sys.modules.setdefault("openai", SimpleNamespace(OpenAI=object))
from _requests_stub import install as _install_requests  # noqa: E402
_install_requests()

import adjudicate_row as adj  # noqa: E402
import review_held  # noqa: E402
import spend  # noqa: E402

A, B = adj.REFEREES

ROW = {"id": 13644, "company_name": "APRIL", "job_count": 41000,
       "layoff_date": "2026-12-10", "held_reason": "negation",
       "source_url": "https://example.invalid/x"}


def _verdict(action):
    return {"recommended_action": action, "edit_fields": None,
            "confidence": 90, "reasoning": "x"}


class ReviewOneDistinguishesBudgetStopFromDisagreement(unittest.TestCase):

    def setUp(self):
        patcher = mock.patch.object(
            adj, "gather_evidence",
            lambda row, extra: ("some evidence text", [row.get("source_url", "")]))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_both_referees_budget_stopped_is_deferred_not_held(self):
        with mock.patch.object(adj, "ask_referee",
                                side_effect=spend.PaidReadsOff("paid reads are OFF")):
            with redirect_stdout(io.StringIO()):
                action, reason, deferred = review_held.review_one(ROW)
        self.assertIsNone(action)
        self.assertTrue(deferred,
                         "a row that nobody could ask is reported the same as a row "
                         "both referees actually read and disagreed on")

    def test_one_referee_budget_stopped_is_also_deferred(self):
        def flaky(model, prompt):
            if model == A:
                raise spend.PaidReadsOff("paid reads are OFF")
            return _verdict("trash")
        with mock.patch.object(adj, "ask_referee", side_effect=flaky):
            with redirect_stdout(io.StringIO()):
                action, reason, deferred = review_held.review_one(ROW)
        self.assertIsNone(action)
        self.assertTrue(deferred, "a single missing vote is still budget-caused, not a verdict")

    def test_a_genuine_disagreement_is_not_deferred(self):
        def disagree(model, prompt):
            return _verdict("keep" if model == A else "trash")
        with mock.patch.object(adj, "ask_referee", side_effect=disagree):
            with redirect_stdout(io.StringIO()):
                action, reason, deferred = review_held.review_one(ROW)
        self.assertIsNone(action)
        self.assertFalse(deferred, "a real two-referee disagreement must still be left for a human")

    def test_agreement_still_applies_and_is_not_deferred(self):
        def agree(model, prompt):
            return _verdict("keep")
        with mock.patch.object(adj, "ask_referee", side_effect=agree):
            with redirect_stdout(io.StringIO()):
                action, reason, deferred = review_held.review_one(ROW)
        self.assertEqual(action, "release")
        self.assertFalse(deferred)

    def test_unreadable_source_is_unknown_not_deferred(self):
        with mock.patch.object(adj, "gather_evidence", lambda row, extra: ("", [])):
            with redirect_stdout(io.StringIO()):
                action, reason, deferred = review_held.review_one(ROW)
        self.assertIsNone(action)
        self.assertFalse(deferred, "an unreadable source is its own UNKNOWN, not a budget stop")


class MainExitCodeFollowsOnlyGenuineHolds(unittest.TestCase):
    """The reproduction of the actual red run: review_one wired into main()."""

    def setUp(self):
        self._argv = sys.argv
        self.addCleanup(lambda: setattr(sys, "argv", self._argv))
        os.environ["WP_SITE_URL"] = "https://example.invalid/blog"
        os.environ["WP_API_KEY"] = "k"
        self.addCleanup(lambda: os.environ.pop("WP_SITE_URL", None))
        self.addCleanup(lambda: os.environ.pop("WP_API_KEY", None))
        patcher = mock.patch.object(
            review_held, "_call", lambda site, key, path, body=None: {"held": [ROW]})
        patcher.start()
        self.addCleanup(patcher.stop)
        gather_patcher = mock.patch.object(
            adj, "gather_evidence",
            lambda row, extra: ("some evidence text", [row.get("source_url", "")]))
        gather_patcher.start()
        self.addCleanup(gather_patcher.stop)

    def test_a_pure_budget_stop_exits_zero(self):
        """This is the 2026-12-31 red run (ALT_PAID_READS=off), reproduced."""
        sys.argv = ["review_held.py"]
        with mock.patch.object(adj, "ask_referee",
                                side_effect=spend.PaidReadsOff("paid reads are OFF")):
            with redirect_stdout(io.StringIO()) as out:
                code = review_held.main()
        self.assertEqual(code, 0,
                         "a spend-ceiling stop on every held row turned the scheduled "
                         "run red — a budget decision, not a failure")
        self.assertIn("deferred by the spend ceiling", out.getvalue())

    def test_a_genuine_disagreement_still_exits_three(self):
        sys.argv = ["review_held.py"]
        def disagree(model, prompt):
            return _verdict("keep" if model == A else "trash")
        with mock.patch.object(adj, "ask_referee", side_effect=disagree):
            with redirect_stdout(io.StringIO()):
                code = review_held.main()
        self.assertEqual(code, 3, "a real disagreement must still page the owner")


if __name__ == "__main__":
    unittest.main()
