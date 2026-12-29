import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import listmonk_status as ls  # noqa: E402


class ListmonkVerdict(unittest.TestCase):

    def test_a_403_on_the_last_sync_is_failing_and_names_the_code(self):
        cfg = {"ok": True, "configured": True, "sync": {"last_result": "failed", "last_code": 403,
                                                         "last_detail": "Permission denied"}}
        state, reason = ls.verdict(cfg, {})
        self.assertEqual(state, "failing")
        self.assertIn("403", reason)

    def test_a_synced_last_result_is_ok(self):
        cfg = {"ok": True, "configured": True, "sync": {"last_result": "synced", "last_code": 200}}
        self.assertEqual(ls.verdict(cfg, {})[0], "ok")

    def test_missing_credentials_are_reported_not_passed(self):
        self.assertEqual(ls.verdict({"ok": True, "configured": False}, {})[0], "unconfigured")

    def test_no_answer_is_unknown(self):
        self.assertEqual(ls.verdict(None, None)[0], "unknown")

    def test_the_report_carries_counts_and_names_but_no_secret_or_address(self):
        cfg = {"ok": True, "configured": True, "whoami": {"username": "svc", "code": 200, "permissions": ["subscribers:get"]},
               "sync": {"counts": {"synced": 4, "failed": 2}, "last_result": "failed", "last_code": 403}}
        text = ls.report(cfg, {"confirmed": {"total": 321}})
        self.assertIn("321", text)
        self.assertIn("'failed': 2", text)
        self.assertNotIn("token", text.lower())
        self.assertNotIn("@", text)


if __name__ == "__main__":
    unittest.main()
