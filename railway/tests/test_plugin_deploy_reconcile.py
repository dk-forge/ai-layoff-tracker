import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location('plugin_deploy_reconcile', Path(__file__).resolve().parents[1] / 'plugin_deploy_reconcile.py')
pr = importlib.util.module_from_spec(_spec)
sys.modules['plugin_deploy_reconcile'] = pr
_spec.loader.exec_module(pr)
import unittest


class ReconcileTests(unittest.TestCase):

    def test_equal_versions_do_nothing(self):
        assert pr.decide("1.2.3", {"1.2.3"}, True, 0, False)[0] == "ok"

    def test_a_newer_main_with_green_tests_deploys(self):
        assert pr.decide("1.2.4", {"1.2.3"}, True, 0, False)[0] == "deploy"

    def test_never_deploys_on_red_unknown_or_running(self):
        assert pr.decide("1.2.4", {"1.2.3"}, False, 0, False)[0] == "wait"
        assert pr.decide("1.2.4", {"1.2.3"}, None, 0, False)[0] == "wait"
        assert pr.decide("1.2.4", {"1.2.3"}, True, 0, True)[0] == "wait"

    def test_an_unreadable_live_page_is_a_wait_not_a_deploy(self):
        assert pr.decide("1.2.4", set(), True, 0, False)[0] == "wait"

    def test_two_failed_attempts_alert_instead_of_looping(self):
        assert pr.decide("1.2.4", {"1.2.3"}, True, 1, False)[0] == "deploy"
        assert pr.decide("1.2.4", {"1.2.3"}, True, 2, False)[0] == "alert"

    def test_mixed_live_versions_do_not_count_as_deployed(self):
        assert pr.decide("1.2.4", {"1.2.3", "1.2.4"}, True, 0, False)[0] == "deploy"

    def test_version_parsing(self):
        assert pr.main_version("define('ALT_VERSION', '1.122.36');") == "1.122.36"
        html = '<link href="/blog/wp-content/plugins/ai-layoff-tracker/assets/a.css?ver=1.122.36.1797416432"><script src="/plugins/ai-layoff-tracker/assets/signup.css?ver=1.122.36">'
        assert pr.live_versions(html) == {"1.122.36"}
        assert pr.main_version("nothing") is None

    def test_failed_deploys_count_toward_the_limit(self):
        # three finished attempts, however they ended, must alert rather than redeploy
        assert pr.decide("1.2.4", {"1.2.3"}, True, 2, False)[0] == "alert"
        assert pr.decide("1.2.4", {"1.2.3"}, True, 3, False)[0] == "alert"

    def test_a_stale_reader_cache_waits_instead_of_converging(self):
        assert pr.decide("1.2.4", {"1.2.4"}, True, 0, False, {"1.2.3"})[0] == "wait"
        assert pr.decide("1.2.4", {"1.2.4"}, True, 0, False, {"1.2.4"})[0] == "ok"

    def test_reconcile_only_dispatches_for_the_tested_tip(self):
        from io import BytesIO
        from unittest.mock import patch
        import json

        checked = "a" * 40
        for latest in ("b" * 40, checked):
            with self.subTest(latest=latest):
                calls = []
                tips = iter((checked, latest))

                def api(*args):
                    calls.append(args)
                    if args[-1].endswith("/commits/main"):
                        return json.dumps({"sha": next(tips)})
                    if "/contents/" in args[-1]:
                        return "define('ALT_VERSION', '1.2.4');"
                    if "tests.yml" in args[-1]:
                        return '{"workflow_runs":[{"status":"completed","conclusion":"success"}]}'
                    return '{"workflow_runs":[]}'

                def page(*args, **kwargs):
                    return BytesIO(b'/plugins/ai-layoff-tracker/a.css?ver=1.2.3')

                with patch.dict(pr.os.environ, GITHUB_REPOSITORY="test/alt"), \
                        patch.object(pr, "_open", page), patch.object(pr, "_gh", api):
                    self.assertEqual(pr.main(), 0)
                self.assertEqual(sum("POST" in call for call in calls), int(latest == checked))
                self.assertIn(f"?ref={checked}", calls[1][-1])
                self.assertEqual(sum(call[-1].endswith("/commits/main") for call in calls), 2)
