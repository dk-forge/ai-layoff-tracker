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

                def api(*args, deadline):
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
                if latest == checked:
                    self.assertIn(f"inputs[expected_sha]={checked}", calls[-1])
                self.assertEqual(sum("POST" in call for call in calls), int(latest == checked))
                self.assertIn(f"?ref={checked}", calls[1][-1])
                self.assertEqual(sum(call[-1].endswith("/commits/main") for call in calls), 2)


    def test_only_missing_checks_on_a_stable_lagging_main_get_dispatched(self):
        import json
        from io import BytesIO
        from unittest.mock import patch
        sha = "a" * 40
        for status, moved, live, expected in [
                (None, False, "1.2.3", 1), (None, True, "1.2.3", 0),
                (None, False, "1.2.4", 0), ("queued", False, "1.2.3", 0),
                ("completed", False, "1.2.3", 0)]:
            posts = []
            tips = iter([sha, "b" * 40 if moved else sha] + [sha] * 15)

            def api(*args, deadline):
                if "POST" in args:
                    posts.append(args)
                    return ""
                if args[-1].endswith("/commits/main"):
                    return json.dumps({"sha": next(tips)})
                if "/contents/" in args[-1]:
                    return "define('ALT_VERSION', '1.2.4');"
                runs = [{"status": status, "conclusion": "failure"}] if (
                    status and "tests.yml" in args[-1]) else []
                return json.dumps({"workflow_runs": runs, "total_count": len(runs)})

            def page(*args, **kwargs):
                return BytesIO(f"/plugins/ai-layoff-tracker/a.css?ver={live}".encode())

            with self.subTest(status=status, moved=moved, live=live), patch.dict(
                    pr.os.environ, GITHUB_REPOSITORY="test/alt", GITHUB_EVENT_NAME="schedule"
            ), patch.object(pr, "_open", page), patch.object(pr, "_gh", api), patch("time.sleep"):
                self.assertEqual(pr.main(), 0)
                self.assertEqual(len(posts), expected)
                if posts:
                    self.assertIn("repos/test/alt/actions/workflows/tests.yml/dispatches", posts[0])
                    self.assertIn("ref=main", posts[0])

    def test_scheduled_missing_tests_recheck_before_ledger_moves(self):
        import json
        from io import BytesIO
        from unittest.mock import patch

        sha = "a" * 40
        for outcome in ("success", "failure", "queued", "moved", "running", "caught-up", "rerun"):
            posts = []
            polls = 0
            deadlines = []

            def api(*args, deadline):
                nonlocal polls
                deadlines.append(deadline)
                path = args[-1]
                if "POST" in args:
                    posts.append(args)
                    return ""
                if path.endswith("/commits/main"):
                    return json.dumps({"sha": "b" * 40 if posts and outcome == "moved" else sha})
                if "/contents/" in path:
                    return "define('ALT_VERSION', '1.2.4');"
                runs = []
                if posts and "tests.yml" in path:
                    self.assertIn("head_sha=" + sha, path)
                    polls += 1
                    pending = polls == 1 or outcome == "queued" or (outcome == "rerun" and polls > 2)
                    runs = [{"head_sha": sha, "status": "queued" if pending else "completed",
                             "conclusion": "failure" if outcome == "failure" else "success"}]
                elif posts and outcome == "running":
                    runs = [{"head_sha": sha, "status": "in_progress"}]
                return json.dumps({"workflow_runs": runs, "total_count": len(runs)})

            def page(*args, **kwargs):
                live = "1.2.4" if posts and outcome == "caught-up" else "1.2.3"
                return BytesIO(f"/plugins/ai-layoff-tracker/a.css?ver={live}".encode())

            with self.subTest(outcome=outcome), patch.dict(
                    pr.os.environ, GITHUB_REPOSITORY="test/alt", GITHUB_EVENT_NAME="schedule"
            ), patch.object(pr, "_open", page), patch.object(pr, "_gh", api), patch("time.sleep") as sleep:
                self.assertEqual(pr.main(), 0)
                self.assertLessEqual(sum(call.args[0] for call in sleep.call_args_list), 195)
                self.assertIn("repos/test/alt/actions/workflows/tests.yml/dispatches", posts[0])
                self.assertLessEqual(polls, 15)
                self.assertEqual(len(posts), 2 if outcome == "success" else 1)
                if outcome == "success":
                    self.assertEqual(deadlines[-1], deadlines[0])
                    self.assertIn(deadlines[0] - 60, deadlines)
                    self.assertIn("repos/test/alt/actions/workflows/deploy-plugin.yml/dispatches", posts[1])
                    self.assertIn("inputs[expected_sha]=" + sha, posts[1])

    def test_slow_initial_reads_leave_time_to_finish_without_polling(self):
        from unittest.mock import patch

        with patch("time.monotonic", return_value=190), patch("time.sleep") as sleep, patch.object(pr, "_gh") as api:
            self.assertFalse(pr._wait_for_tests("test/alt", "a" * 40, deadline=195))
            sleep.assert_not_called()
            api.assert_not_called()

    def test_slow_poll_cannot_consume_the_revalidation_reserve(self):
        from unittest.mock import patch
        from types import SimpleNamespace

        now = [170]
        sha = "a" * 40

        def slow(cmd, **kwargs):
            timeout = kwargs.get("timeout", 300)
            now[0] += min(60, timeout)
            if timeout < 60:
                raise pr.subprocess.TimeoutExpired(cmd, timeout)
            return SimpleNamespace(stdout='{"sha":"' + sha + '","workflow_runs":[]}')

        with patch.object(pr.time, "monotonic", side_effect=lambda: now[0]), \
                patch.object(pr.time, "sleep", side_effect=lambda n: now.__setitem__(0, now[0] + n)), \
                patch.object(pr.subprocess, "run", side_effect=slow) as run:
            self.assertFalse(pr._wait_for_tests("test/alt", sha, deadline=195))
            self.assertLessEqual(now[0], 195)
            self.assertEqual(run.call_count, 1)

    def test_no_late_dispatch_after_slow_final_tip_check(self):
        from unittest.mock import patch
        from io import BytesIO
        from types import SimpleNamespace

        now = [0]
        tips = []
        posts = []

        def api(cmd, **kwargs):
            if "POST" in cmd:
                posts.append(cmd)
                return SimpleNamespace(stdout="")
            if cmd[-1].endswith("/commits/main"):
                tips.append(cmd)
                if len(tips) == 2:
                    now[0] = 254
                return SimpleNamespace(stdout='{"sha":"abc"}')
            if "/contents/" in cmd[-1]:
                return SimpleNamespace(stdout="define('ALT_VERSION', '1.2.4');")
            if "tests.yml" in cmd[-1]:
                return SimpleNamespace(stdout='{"workflow_runs":[{"status":"completed","conclusion":"success"}]}')
            return SimpleNamespace(stdout='{"workflow_runs":[]}')

        with patch.dict(pr.os.environ, GITHUB_REPOSITORY="test/alt"), \
                patch.object(pr.time, "monotonic", side_effect=lambda: now[0]), \
                patch.object(pr.subprocess, "run", side_effect=api), \
                patch.object(pr, "_open", side_effect=lambda *a, **kw: BytesIO(b'/plugins/ai-layoff-tracker/a.css?ver=1.2.3')):
            self.assertEqual(pr.main(), 0)
            self.assertEqual(len(tips), 2)
            self.assertFalse(posts)

    def test_only_trusted_main_test_dispatches_wake_reconciliation(self):
        import yaml
        root = Path(pr.__file__).resolve().parents[1]
        wf = yaml.safe_load((root / ".github/workflows/plugin-deploy-reconcile.yml").read_text())
        trigger = wf[True]["workflow_run"]
        self.assertEqual(trigger, dict(workflows=["Tests"], types=["completed"], branches=["main"]))
        guard = wf["jobs"]["reconcile"]["if"]
        for condition in ("event == 'workflow_dispatch'", "conclusion == 'success'",
                          "head_repository.full_name == github.repository"):
            self.assertIn(condition, guard)


class DeployReceiverTests(unittest.TestCase):
    """Run the actual Python workflow step offline, never an upload."""
    SHA = "a" * 40

    def setUp(self):
        import yaml
        wf = Path(pr.__file__).resolve().parents[1] / ".github/workflows/deploy-plugin.yml"
        workflow = yaml.safe_load(wf.read_text())
        jobs = workflow["jobs"]
        self.assertEqual(jobs["deploy"]["needs"], "verify-revision")
        self.assertIn("expected_sha", workflow[True]["workflow_dispatch"]["inputs"])
        step = jobs["verify-revision"]["steps"][0]
        self.assertEqual(step["shell"], "python")
        self.assertIn("inputs.expected_sha", step["env"]["EXPECTED_SHA"])
        self.code = compile(step["run"], str(wf), "exec")

    def check_receiver(self, runs, *, sha=SHA, expected=SHA, actor="github-actions[bot]",
                       event="workflow_dispatch", current=SHA, compare=None):
        import json
        from io import BytesIO
        from unittest.mock import patch

        env = dict(GITHUB_REPOSITORY="org/repo", GITHUB_SHA=sha, EXPECTED_SHA=expected,
                   GITHUB_EVENT_NAME=event, GITHUB_ACTOR=actor, GITHUB_REF="refs/heads/main")
        with patch.dict(pr.os.environ, env), patch("urllib.request.urlopen") as fetch, patch("time.sleep"):
            polls = 25 if not runs or runs[0]["status"] != "completed" else 1
            page = json.dumps({"workflow_runs": runs}).encode()
            responses = [
                *(BytesIO(page) for _ in range(polls)),
                BytesIO(json.dumps({"object": {"sha": current}}).encode()),
            ]
            if current not in (sha, None):
                # Main moved: the receiver asks what it gained. Default is a plugin change.
                responses.append(BytesIO(json.dumps(compare or {
                    "status": "ahead", "ahead_by": 1,
                    "files": [{"filename": "wordpress-plugin/ai-layoff-tracker/ai-layoff-tracker.php"}]}).encode()))
            fetch.side_effect = responses
            exec(self.code, {})
            if fetch.call_count > 1 and current in (sha, None):
                self.assertEqual(fetch.call_args.args[0].full_url,
                                 "https://api.github.com/repos/org/repo/git/ref/heads/main")
            return fetch.call_count

    def test_delayed_green_deploy_cannot_replace_newer_main(self):
        green = dict(head_sha=self.SHA, head_branch="main", status="completed", conclusion="success")
        for tip in ("b" * 40, None):
            with self.subTest(tip=tip), self.assertRaisesRegex(SystemExit, "current main"):
                self.check_receiver([green], current=tip)
        self.assertEqual(self.check_receiver([], actor="maintainer", expected="", current="b" * 40), 0)


    def test_ledger_only_commits_do_not_block_a_green_deploy(self):
        green = dict(head_sha=self.SHA, head_branch="main", status="completed", conclusion="success")
        ledger = {"status": "ahead", "ahead_by": 3, "files": [{"filename": "railway/sandbox_uptime_state.json"},
                                                              {"filename": "railway/alert_state.json"}]}
        self.assertEqual(self.check_receiver([green], current="b" * 40, compare=ledger), 3)
        for bad in ({"status": "ahead", "ahead_by": 2, "files": [{"filename": "railway/x.json"},
                                                                  {"filename": "wordpress-plugin/ai-layoff-tracker/includes/api.php"}]},
                    {"status": "ahead", "ahead_by": 1, "files": [{"filename": ".github/workflows/deploy-plugin.yml"}]},
                    {"status": "ahead", "ahead_by": 1, "files": [{"filename": "a", "previous_filename": "wordpress-plugin/ai-layoff-tracker/a.php"}]},
                    {"status": "diverged", "ahead_by": 1, "files": []},
                    {"status": "ahead", "ahead_by": 1, "files": [{"filename": str(i)} for i in range(100)]}):
            with self.subTest(bad=bad), self.assertRaisesRegex(SystemExit, "current main"):
                self.check_receiver([green], current="b" * 40, compare=bad)

    def test_tip_moves_after_final_read(self):
        with self.assertRaisesRegex(SystemExit, "differs"):
            self.check_receiver([], sha="b" * 40)

    def test_no_automatic_fallback_to_manual(self):
        with self.assertRaises(SystemExit):
            self.check_receiver([], expected="")
        self.assertEqual(self.check_receiver([], expected="", actor="maintainer"), 0)

    def test_only_latest_success_on_exact_sha_can_deploy(self):
        ok = dict(head_sha=self.SHA, head_branch="main", status="completed", conclusion="success")
        self.assertEqual(self.check_receiver([ok]), 2)
        for bad in ([], [dict(ok, head_sha="b"*40)], [dict(ok, head_branch="other")],
                    [dict(ok, status="in_progress", conclusion=None), ok],
                    [dict(ok, conclusion="failure"), ok], [dict(ok, conclusion="cancelled")]):
            with self.subTest(bad=bad), self.assertRaises(SystemExit):
                self.check_receiver(bad)

    def test_train_dispatch_before_tests_waits_for_exact_green_then_checks_tip(self):
        from unittest.mock import patch
        import json
        from io import BytesIO
        env = dict(GITHUB_REPOSITORY="org/repo", GITHUB_SHA=self.SHA, EXPECTED_SHA=self.SHA,
                   GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_ACTOR="github-actions[bot]",
                   GITHUB_REF="refs/heads/main")
        run = dict(head_sha=self.SHA, head_branch="main", status="completed", conclusion="success")
        pages = [{"workflow_runs": []}, {"workflow_runs": [run]}, {"object": {"sha": self.SHA}}]
        with patch.dict(pr.os.environ, env), patch("time.sleep") as sleep, patch(
            "urllib.request.urlopen", side_effect=[BytesIO(json.dumps(page).encode()) for page in pages]
        ) as fetch:
            exec(self.code, {})
        sleep.assert_called_once_with(30)
        self.assertEqual(fetch.call_count, 3)

    def test_push_waits_for_its_own_tests_and_refuses_a_failed_run(self):
        from unittest.mock import patch
        import json
        from io import BytesIO
        run = dict(head_sha=self.SHA, head_branch="main", status="completed", conclusion="failure")
        env = dict(GITHUB_REPOSITORY="org/repo", GITHUB_SHA=self.SHA, EXPECTED_SHA=self.SHA,
                   GITHUB_EVENT_NAME="push", GITHUB_ACTOR="maintainer", GITHUB_REF="refs/heads/main")
        pages = [BytesIO(b'{"workflow_runs":[]}'), BytesIO(json.dumps({"workflow_runs": [run]}).encode())]
        with patch.dict(pr.os.environ, env), patch("urllib.request.urlopen", side_effect=pages), \
                patch("time.sleep") as sleep, self.assertRaisesRegex(SystemExit, "not conclusively green"):
            exec(self.code, {})
        sleep.assert_called_once_with(30)
