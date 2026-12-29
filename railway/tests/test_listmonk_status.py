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

    def test_the_public_log_never_shows_account_role_permissions_or_detail(self):
        import contextlib, io, os
        from unittest import mock
        cfg = {"ok": True, "configured": True,
               "whoami": {"username": "svc-user-x", "code": 200, "user_role": "role-x",
                          "permissions": ["subscribers:sql_query"], "list_role": "lists-x"},
               "sync": {"counts": {"failed": 2}, "last_result": "failed", "last_code": 403,
                        "last_detail": "Permission denied: subscribers:sql_query"}}
        env = {"WP_SITE_URL": "https://x.example", "WP_API_KEY": "k", "LISTMONK_STATUS_DRY": "1"}
        out = io.StringIO()
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(ls, "fetch", side_effect=[cfg, {"confirmed": {"total": 5}}]), \
                contextlib.redirect_stdout(out):
            ls.main()
        printed = out.getvalue()
        self.assertIn("HTTP 403", printed)
        for secret in ("svc-user-x", "role-x", "sql_query", "lists-x", "Permission denied"):
            self.assertNotIn(secret, printed)
        # the owner email text still carries them
        self.assertIn("svc-user-x", ls.report(cfg, {}))
        self.assertIn("Permission denied", ls.verdict(cfg, {})[1])

    def test_a_missing_or_unrecognised_last_result_is_unknown_never_ok(self):
        for sync in ({}, {"last_result": None}, {"last_result": "mystery", "last_code": 200}, "garbage"):
            cfg = {"ok": True, "configured": True, "sync": sync}
            self.assertEqual(ls.verdict(cfg, {})[0], "unknown")

    def test_a_malformed_answer_is_unknown_and_the_report_does_not_raise(self):
        for cfg in ({"ok": True, "configured": True, "sync": {"last_result": "synced", "last_code": "x"}},
                    {"ok": True, "configured": True, "sync": []}, [], "x"):
            self.assertEqual(ls.verdict(cfg, "bad")[0], "unknown")
            ls.report(cfg, "bad")

    def test_unknown_exits_3_and_never_sends_a_recovery_or_an_alert(self):
        import os
        from unittest import mock
        env = {"WP_SITE_URL": "https://x.example", "WP_API_KEY": "k"}
        fake = mock.MagicMock()
        for cfg in ({"ok": True, "configured": True, "sync": {}}, {"ok": False}):
            with mock.patch.dict(os.environ, env), \
                    mock.patch.object(ls, "fetch", side_effect=[cfg, {"confirmed": {"total": 5}}]), \
                    mock.patch.dict("sys.modules", {"ops_notify": fake}):
                self.assertEqual(ls.main(), 3)
        fake.notify.assert_not_called()
        fake.resolve.assert_not_called()

    def test_a_proven_success_exits_0_and_resolves_the_alert(self):
        import os
        from unittest import mock
        fake = mock.MagicMock()
        cfg = {"ok": True, "configured": True, "sync": {"last_result": "synced", "last_code": 200}}
        with mock.patch.dict(os.environ, {"WP_SITE_URL": "https://x.example", "WP_API_KEY": "k"}), \
                mock.patch.object(ls, "fetch", side_effect=[cfg, {"confirmed": {"total": 5}}]), \
                mock.patch.dict("sys.modules", {"ops_notify": fake}):
            self.assertEqual(ls.main(), 0)
        fake.resolve.assert_called_once()


if __name__ == "__main__":
    unittest.main()
