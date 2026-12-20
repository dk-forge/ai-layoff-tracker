"""The merge train merges code unattended, so its judgement is PROVED here.

Every test in this file names the defect it exists to catch, and every one of
them was mutation-proved: the guard in `merge_train.py` was reverted by hand,
the test went red, and the guard was put back. A test that has only ever
passed has not tested anything (memory: "verifier happy path never ran").

The mutations that were run, and what failed:

  cancelled dropped from FAILING_CONCLUSIONS      -> test_cancelled_is_not_green
  the head_sha filter removed from normalise_checks-> test_a_check_on_a_stale_sha_is_not_counted
  `counted < cfg.min_checks` deleted              -> test_an_empty_rollup_is_not_green
  the fixture_prefix filter removed               -> test_a_fixture_job_is_not_counted
  `return rep` after a merge changed to `continue` -> test_at_most_one_merge_per_run
  the deploy-window branch deleted                -> test_a_plugin_pr_waits_out_the_deploy_window
  `is_major_bump` forced to False                 -> test_a_major_bump_is_held
  the hold-label branch deleted                   -> test_a_held_pr_is_never_merged
  the `removes an assertion` rule deleted         -> test_it_refuses_to_delete_an_assertion
  the threshold rule deleted                      -> test_it_refuses_to_widen_a_threshold
  the suppression rule deleted                    -> test_it_refuses_to_add_a_suppression
  `escalate` ignored in conflict_plan             -> test_a_conflict_outside_the_mechanical_set_is_escalated
  `is_human_only` forced to False                 -> test_a_data_integrity_failure_is_never_healed
  the cap comparison flipped to `>`               -> test_it_stops_at_the_attempt_cap
  unstick moved above the merge loop              -> test_it_never_unsticks_and_merges_in_one_run
  the `status != completed` guard removed         -> test_it_never_reruns_an_in_flight_job
  the run-level in-flight guard removed           -> test_it_never_reruns_an_in_flight_job
  `failure` made re-runnable                      -> test_a_failing_assertion_is_never_re_run
  the mechanical-allowlist path rule deleted      -> test_it_refuses_a_path_outside_the_mechanical_allowlist
  glob patterns stop matching in path_matches     -> test_a_glob_forbidden_pattern_is_honoured
  the floor counts distinct names again           -> test_two_checks_that_share_a_name_count_as_two

No test here opens a socket or shells out to git or gh: the client is a fake.
"""

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import merge_train as mt  # noqa: E402

NOW = datetime(2026, 9, 16, 12, 0, tzinfo=timezone.utc)
SHA = "a" * 40
OLD_SHA = "b" * 40

BASE_CFG = {
    "repo": "dk-forge/test",
    "min_checks": 3,
    "plugin_paths": ["wordpress-plugin/"],
    "deploy_workflow": "deploy-plugin.yml",
    "deploy_window_minutes": 60,
    "mechanical_take_main": ["VERSION"],
    "mechanical_keep_both": ["docs/TECHLOG.md", "CHANGELOG.md"],
    "forbidden_paths": ["railway/data_integrity.py", "data/gold/"],
    "human_only_checks": ["data-integrity", "live-surface"],
    "max_unstick_per_sha": 2,
    "max_unstick_per_pr": 3,
}


def cfg(**over):
    return mt.Config.from_dict({**BASE_CFG, **over})


def pr(number=1, **over):
    base = {
        "number": number,
        "title": f"fix: thing {number}",
        "isDraft": False,
        "mergeable": "MERGEABLE",
        "headRefOid": SHA,
        "headRefName": f"branch-{number}",
        "createdAt": f"2026-09-1{number % 10}T00:00:00Z",
        "state": "OPEN",
        "labels": [],
        "author": "dakotta-labs",
        "files": ["railway/thing.py"],
    }
    base.update(over)
    return base


def check(name, conclusion="success", status="completed", head_sha=SHA, run_id=77):
    return {"name": name, "status": status, "conclusion": conclusion,
            "head_sha": head_sha, "id": 1,
            "details_url": f"https://github.com/x/y/actions/runs/{run_id}/job/1"}


def green(n=3, **kw):
    return [check(f"check-{i}", **kw) for i in range(n)]


class FakeClient:
    """Answers exactly the questions `run()` asks, and records every write."""

    def __init__(self, prs, checks=None, last_deploy=None, comments=None,
                 run_statuses=None):
        self._prs = prs
        self._checks = checks or {}
        self._last_deploy = last_deploy
        self._comments = comments or {}
        self._run_statuses = run_statuses or {}
        self.merged = []
        self.comments_posted = []
        self.labels = []
        self.reruns = []

    # reads
    def open_pulls(self):
        return [dict(p) for p in self._prs]

    def pull_files(self, number):
        for p in self._prs:
            if p["number"] == number:
                return list(p.get("files") or [])
        return []

    def checks_for(self, sha):
        return list(self._checks.get(sha, []))

    def comments(self, number):
        return list(self._comments.get(number, []))

    def last_deploy_at(self, workflow_file):
        return self._last_deploy

    def workflow_run_of_check(self, chk):
        return mt.GitHubClient.workflow_run_of_check(self, chk)

    def run_status(self, run_id):
        return self._run_statuses.get(run_id, "completed")

    # writes
    def squash_merge(self, number):
        self.merged.append(number)

    def comment(self, number, body):
        self.comments_posted.append((number, body))

    def add_label(self, number, label):
        self.labels.append((number, label))

    def rerun_failed(self, run_id):
        self.reruns.append(run_id)


class _Quiet(unittest.TestCase):
    """No notification leaves a test run."""

    def setUp(self):
        self._old = os.environ.get("MERGE_TRAIN_NOTIFIER")
        os.environ["MERGE_TRAIN_NOTIFIER"] = "none"

    def tearDown(self):
        if self._old is None:
            os.environ.pop("MERGE_TRAIN_NOTIFIER", None)
        else:
            os.environ["MERGE_TRAIN_NOTIFIER"] = self._old


# ---------------------------------------------------------------- judgement

class TheRequiredStatusTest(_Quiet):
    def test_an_absent_required_status_waits(self):
        c = cfg(required_statuses=["independent-review"])
        v = mt.judge(pr(), green(5), c)
        self.assertEqual(v.state, mt.WAIT)
        self.assertIn("independent-review", v.reason)

    def test_a_green_required_status_lets_it_through(self):
        c = cfg(required_statuses=["independent-review"])
        self.assertEqual(mt.judge(pr(), green(5) + [check("independent-review")], c).state, mt.READY)

    def test_a_pending_or_failing_required_status_blocks(self):
        c = cfg(required_statuses=["independent-review"])
        pend = check("independent-review", conclusion="", status="in_progress")
        self.assertEqual(mt.judge(pr(), green(5) + [pend], c).state, mt.WAIT)
        self.assertEqual(mt.judge(pr(), green(5) + [check("independent-review", "failure")], c).state, mt.SKIP_RED)


class TheGreenTest(_Quiet):

    def test_cancelled_is_not_green(self):
        """A job killed by a timeout or by load on the box concludes
        `cancelled`. Reading that as "not a failure" is how a red queue looks
        green, and it is the single most likely way this thing merges a
        broken commit."""
        checks = green(3) + [check("Tests", conclusion="cancelled")]
        v = mt.judge(pr(), checks, cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.SKIP_RED)
        self.assertIn("Tests", v.failing)

    def test_timed_out_and_startup_failure_are_not_green(self):
        for bad in ("timed_out", "startup_failure", "action_required", "failure"):
            with self.subTest(bad):
                v = mt.judge(pr(), green(3) + [check("X", conclusion=bad)],
                             cfg(), last_deploy_at=NOW, now=NOW)
                self.assertEqual(v.state, mt.SKIP_RED, bad)

    def test_an_unknown_conclusion_is_not_green(self):
        """Absence of a signal is never a pass. A conclusion string nobody has
        seen before is UNKNOWN, and UNKNOWN is judged as failing here."""
        v = mt.judge(pr(), green(3) + [check("X", conclusion="who_knows")],
                     cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.SKIP_RED)

    def test_a_check_on_a_stale_sha_is_not_counted(self):
        """After a force-push the rollup reports the PREVIOUS commit. A green
        check carrying the old head_sha describes a commit that no longer
        exists on this branch, and counting it is how a rollup passes for code
        nobody ran."""
        stale = [check(f"old-{i}", head_sha=OLD_SHA) for i in range(5)]
        v = mt.judge(pr(), stale + [check("only-real-one")], cfg(),
                     last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.WAIT)
        self.assertEqual(v.counted, 1)
        self.assertEqual(v.stale_dropped, 5)

    def test_a_stale_failure_does_not_redden_a_clean_head(self):
        """The same guard pointed the other way: a failure on the old SHA is
        not this commit's failure."""
        v = mt.judge(pr(), green(3) + [check("Tests", conclusion="failure",
                                             head_sha=OLD_SHA)],
                     cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.READY)

    def test_an_empty_rollup_is_not_green(self):
        """Zero checks is "CI has not started", not "no failures"."""
        v = mt.judge(pr(), [], cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.WAIT)
        self.assertIn("CI has not started", v.reason)

    def test_a_tiny_rollup_is_not_green(self):
        """One stray check clearing a floor of one is the same defect with a
        different number, which is why the floor is derived per repo."""
        v = mt.judge(pr(), green(2), cfg(min_checks=7), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.WAIT)

    def test_a_floor_of_one_is_refused_at_config_load(self):
        with self.assertRaises(mt.MergeTrainError):
            cfg(min_checks=1)

    def test_a_noread_raises_rather_than_passing(self):
        """`None` is "the query answered with nothing at all". It must never
        resolve to "no failures"."""
        with self.assertRaises(mt.MergeTrainError):
            mt.judge(pr(), None, cfg(), last_deploy_at=NOW, now=NOW)

    def test_a_fixture_job_is_not_counted(self):
        """`fixture:` jobs are red by design in the sandbox. They must not
        redden a pull request, and they must not count toward the floor
        either -- otherwise a repo could clear its floor on nothing but
        deliberate reds."""
        checks = green(3) + [check("fixture: deliberately red", conclusion="failure")]
        v = mt.judge(pr(), checks, cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.READY)
        self.assertEqual(v.counted, 3)
        self.assertEqual(v.fixture_dropped, 1)

        v2 = mt.judge(pr(), [check("fixture: a", conclusion="success"),
                             check("fixture: b"), check("fixture: c")],
                      cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v2.state, mt.WAIT)

    def test_two_checks_that_share_a_name_count_as_two(self):
        """MEASURED, and it bit this file before it shipped. Both trackers run
        a job called `compare` out of two different workflows. Counting
        DISTINCT NAMES made the talent tracker's real total of 3 read as 2,
        under its own measured floor, so nothing could ever have merged there
        and it would have looked like "CI has not started" forever."""
        checks = [check("compare"), check("compare"), check("pytest")]
        v = mt.judge(pr(), checks, cfg(min_checks=3), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.counted, 3)
        self.assertEqual(v.state, mt.READY)

    def test_a_pending_check_waits(self):
        v = mt.judge(pr(), green(3) + [check("slow", conclusion="", status="in_progress")],
                     cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.WAIT)

    def test_conflicting_is_skipped_never_forced(self):
        v = mt.judge(pr(mergeable="CONFLICTING"), green(3), cfg(),
                     last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.SKIP_CONFLICT)

    def test_unknown_mergeable_waits(self):
        """UNKNOWN means GitHub has not finished computing it. Waiting is the
        only answer; merging on an UNKNOWN is merging on a guess."""
        v = mt.judge(pr(mergeable="UNKNOWN"), green(3), cfg(),
                     last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.WAIT)

    def test_a_draft_is_never_merged(self):
        v = mt.judge(pr(isDraft=True), green(3), cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.WAIT)

    def test_a_held_pr_is_never_merged(self):
        for label in ("hold", "needs-human", "do-not-merge", "HOLD"):
            with self.subTest(label):
                v = mt.judge(pr(labels=[label]), green(3), cfg(),
                             last_deploy_at=NOW, now=NOW)
                self.assertEqual(v.state, mt.HOLD)

    def test_a_major_bump_is_held(self):
        v = mt.judge(pr(title="deps: bump vitest from 4.2.1 to 5.0.1",
                        labels=["dependencies"]),
                     green(3), cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.HOLD)

    def test_a_patch_or_minor_bump_is_fine(self):
        for title in ("deps: bump requests from 2.31.0 to 2.31.4",
                      "deps(actions): bump actions/checkout from 5.1.0 to 5.4.0"):
            with self.subTest(title):
                v = mt.judge(pr(title=title, labels=["dependencies"]), green(3),
                             cfg(), last_deploy_at=NOW, now=NOW)
                self.assertEqual(v.state, mt.READY)

    def test_an_unparseable_dependency_bump_is_held(self):
        """"I could not tell what version this moves" is not "it is fine"."""
        v = mt.judge(pr(title="deps(frontend): vitest and coverage, raise the floor",
                        labels=["dependencies"]),
                     green(3), cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.HOLD)

    def test_an_ordinary_pr_that_says_from_1_to_2_is_not_a_bump(self):
        """The major-bump rule must not catch an ordinary title."""
        v = mt.judge(pr(title="fix: move the retry from 1 to 2 attempts"),
                     green(3), cfg(), last_deploy_at=NOW, now=NOW)
        self.assertEqual(v.state, mt.READY)


class TheDeployWindow(_Quiet):

    def test_a_plugin_pr_waits_out_the_deploy_window(self):
        """Two plugin deploys inside an hour is how the shared host was taken
        down. The window is read from the Actions API, never guessed."""
        v = mt.judge(pr(files=["wordpress-plugin/ai-layoff-tracker/db.php"]),
                     green(3), cfg(),
                     last_deploy_at=NOW - timedelta(minutes=20), now=NOW)
        self.assertEqual(v.state, mt.WAIT)
        self.assertIn("deploy", v.reason)

    def test_a_plugin_pr_merges_once_the_window_has_passed(self):
        v = mt.judge(pr(files=["wordpress-plugin/ai-layoff-tracker/db.php"]),
                     green(3), cfg(),
                     last_deploy_at=NOW - timedelta(minutes=75), now=NOW)
        self.assertEqual(v.state, mt.READY)

    def test_a_non_plugin_pr_ignores_the_window(self):
        v = mt.judge(pr(files=["railway/cron.py"]), green(3), cfg(),
                     last_deploy_at=NOW - timedelta(minutes=1), now=NOW)
        self.assertEqual(v.state, mt.READY)

    def test_an_unreadable_deploy_time_waits(self):
        """An empty read is never a pass, here as everywhere."""
        v = mt.judge(pr(files=["wordpress-plugin/x.php"]), green(3), cfg(),
                     last_deploy_at=None, now=NOW)
        self.assertEqual(v.state, mt.WAIT)

    def test_an_unreadable_file_list_is_treated_as_touching_the_plugin(self):
        v = mt.judge(pr(files=None), green(3), cfg(),
                     last_deploy_at=NOW - timedelta(minutes=5), now=NOW)
        self.assertEqual(v.state, mt.WAIT)

    def test_a_repo_with_no_plugin_has_no_window(self):
        c = cfg(plugin_paths=[], deploy_workflow="")
        v = mt.judge(pr(files=["frontend/app.tsx"]), green(3), c,
                     last_deploy_at=None, now=NOW)
        self.assertEqual(v.state, mt.READY)


class TheRun(_Quiet):

    def test_at_most_one_merge_per_run(self):
        """One per run is deliberate: the single VPS runner must not be
        flooded, and in the trackers it buys deploy spacing for free."""
        prs = [pr(1), pr(2), pr(3)]
        client = FakeClient(prs, checks={SHA: green(3)}, last_deploy=None)
        rep = mt.run(client, cfg(plugin_paths=[]), dry_run=False, now=NOW)
        self.assertEqual(client.merged, [1])
        self.assertEqual(len(rep.merged), 1)

    def test_the_pinned_order_is_honoured_first(self):
        prs = [pr(1), pr(2), pr(3)]
        client = FakeClient(prs, checks={SHA: green(3)})
        mt.run(client, cfg(plugin_paths=[]), dry_run=False,
               order_text="# the queue\n3\n1\n", now=NOW)
        self.assertEqual(client.merged, [3])

    def test_without_a_pin_the_oldest_goes_first(self):
        prs = [pr(9, createdAt="2026-09-16T00:00:00Z"),
               pr(4, createdAt="2026-09-01T00:00:00Z")]
        client = FakeClient(prs, checks={SHA: green(3)})
        mt.run(client, cfg(plugin_paths=[]), dry_run=False, now=NOW)
        self.assertEqual(client.merged, [4])

    def test_a_dry_run_merges_nothing(self):
        client = FakeClient([pr(1)], checks={SHA: green(3)})
        rep = mt.run(client, cfg(plugin_paths=[]), dry_run=True, now=NOW)
        self.assertEqual(client.merged, [])
        self.assertIn("WOULD MERGE", rep.action)

    def test_nothing_ready_is_a_normal_green_exit(self):
        client = FakeClient([pr(1, isDraft=True)], checks={SHA: []})
        rep = mt.run(client, cfg(plugin_paths=[], unstick_enabled=False),
                     dry_run=False, now=NOW)
        self.assertEqual(client.merged, [])
        self.assertIn("nothing ready", rep.action)

    def test_a_red_pr_is_skipped_not_fixed_and_not_forced(self):
        client = FakeClient([pr(1)], checks={SHA: green(3) + [check("Tests", conclusion="failure")]})
        rep = mt.run(client, cfg(plugin_paths=[], unstick_enabled=False),
                     dry_run=False, now=NOW)
        self.assertEqual(client.merged, [])
        self.assertEqual(client.reruns, [])

    def test_a_bad_order_file_fails_loudly(self):
        with self.assertRaises(mt.MergeTrainError):
            mt.read_order_file("983\nnot-a-number\n")


# ------------------------------------------------------------------ unstick

class TheUnstickGuardRails(_Quiet):
    """Bookkeeping only. It edits no program logic and makes no test pass."""

    def test_it_refuses_to_delete_an_assertion(self):
        """The easiest way to make any CI green is to delete the assertion
        that went red. This must be impossible, not merely unlikely."""
        diff = ("--- a/CHANGELOG.md\n+++ b/CHANGELOG.md\n"
                "@@\n-        assert total == 435627\n+        pass\n")
        refusals = mt.inspect_diff(diff, cfg())
        self.assertTrue(any("removes an assertion" in r for r in refusals), refusals)

    def test_it_refuses_to_delete_a_javascript_expectation(self):
        diff = ("--- a/CHANGELOG.md\n+++ b/CHANGELOG.md\n"
                "@@\n-  expect(rows).toHaveLength(12)\n")
        self.assertTrue(any("removes an assertion" in r
                            for r in mt.inspect_diff(diff, cfg())))

    def test_it_refuses_to_widen_a_threshold(self):
        diff = ("--- a/VERSION\n+++ b/VERSION\n"
                "@@\n-MAX_BASELINE_AGE_DAYS = 14\n+MAX_BASELINE_AGE_DAYS = 90\n")
        refusals = mt.inspect_diff(diff, cfg())
        self.assertTrue(any("threshold" in r for r in refusals), refusals)

    def test_it_refuses_to_raise_a_timeout_ceiling(self):
        diff = ("--- a/VERSION\n+++ b/VERSION\n"
                "@@\n-    timeout-minutes: 15\n+    timeout-minutes: 45\n")
        self.assertTrue(any("threshold" in r for r in mt.inspect_diff(diff, cfg())))

    def test_it_refuses_to_add_a_suppression(self):
        for line in ("+x = 1  # noqa: E501",
                     "+# nosemgrep: rule-id",
                     "+@pytest.mark.xfail(reason='flaky')",
                     "+/* eslint-disable no-console */",
                     "+  it.skip('does the thing', () => {})"):
            with self.subTest(line):
                diff = f"--- a/CHANGELOG.md\n+++ b/CHANGELOG.md\n@@\n{line}\n"
                self.assertTrue(
                    any("suppression" in r for r in mt.inspect_diff(diff, cfg())),
                    line)

    def test_it_refuses_a_path_outside_the_mechanical_allowlist(self):
        diff = ("--- a/railway/extractor.py\n+++ b/railway/extractor.py\n"
                "@@\n+MODEL = 'cheaper'\n")
        self.assertTrue(any("outside the mechanical allowlist" in r
                            for r in mt.inspect_diff(diff, cfg())))

    def test_it_refuses_a_forbidden_path_even_if_someone_allowlists_it(self):
        """A ledger, an invariant, a gold set and a correction spec are
        refused by NAME, so widening the allowlist cannot reach them."""
        diff = ("--- a/railway/data_integrity.py\n+++ b/railway/data_integrity.py\n"
                "@@\n+pass\n")
        refusals = mt.inspect_diff(diff, cfg(),
                                   allowed_paths=["railway/"])
        self.assertTrue(any("forbidden" in r for r in refusals), refusals)

    def test_a_glob_forbidden_pattern_is_honoured(self):
        """The sandbox's healer spells its FORBIDDEN list with globs
        (`supabase/migrations/*`). Reading those as literal prefixes would
        match nothing at all, which is a guard that silently does not guard."""
        c = cfg(forbidden_paths=["supabase/migrations/*", "migrations/*",
                                 ".github/*"])
        for path in ("supabase/migrations/0001_init.sql",
                     "migrations/20260916_add.sql",
                     ".github/workflows/deploy.yml"):
            with self.subTest(path):
                diff = f"--- a/{path}\n+++ b/{path}\n@@\n+x\n"
                self.assertTrue(any("forbidden" in r for r in
                                    mt.inspect_diff(diff, c, allowed_paths=[path])),
                                path)

    def test_a_directory_prefix_does_not_match_a_sibling(self):
        """`data/` must not swallow `database.py`."""
        self.assertTrue(mt.path_matches("data/rows.json", "data/"))
        self.assertFalse(mt.path_matches("database.py", "data"))
        self.assertTrue(mt.path_matches("data", "data"))

    def test_a_clean_mechanical_diff_is_accepted(self):
        """The guard has to let the legitimate case through, or it is just a
        stop sign."""
        diff = ("--- a/docs/TECHLOG.md\n+++ b/docs/TECHLOG.md\n"
                "@@\n+## 2026-09-16 - a thing happened\n+Class: novel\n")
        self.assertEqual(mt.inspect_diff(diff, cfg()), [])

    def test_a_conflict_outside_the_mechanical_set_is_escalated(self):
        plan, escalate = mt.conflict_plan(
            ["VERSION", "docs/TECHLOG.md", "railway/cron.py"], cfg())
        self.assertEqual(escalate, ["railway/cron.py"])
        self.assertEqual(plan["VERSION"], "take-main")
        self.assertEqual(plan["docs/TECHLOG.md"], "keep-both")

    def test_a_conflict_in_a_forbidden_file_is_escalated(self):
        plan, escalate = mt.conflict_plan(["railway/data_integrity.py"], cfg())
        self.assertEqual(plan, {})
        self.assertTrue(escalate)

    def test_a_data_integrity_failure_is_never_healed(self):
        """A wrong number already published needs a person. Not a re-run, not
        a rebase, and never on any conclusion -- including a cancel, which
        would otherwise look infrastructure-shaped."""
        for conclusion in ("failure", "cancelled", "timed_out"):
            with self.subTest(conclusion):
                checks = [check("data-integrity", conclusion=conclusion)]
                rerunnable, human = mt.classify_failures(checks, cfg())
                self.assertEqual(rerunnable, [])
                self.assertTrue(human)

    def test_a_failing_assertion_is_never_re_run(self):
        """`failure` is a defect. Re-running a defect is a bot that spins."""
        rerunnable, human = mt.classify_failures(
            [check("Tests", conclusion="failure")], cfg())
        self.assertEqual(rerunnable, [])
        self.assertTrue(human)

    def test_an_infrastructure_shaped_failure_is_re_runnable(self):
        rerunnable, human = mt.classify_failures(
            [check("Tests", conclusion="cancelled")], cfg())
        self.assertEqual(len(rerunnable), 1)
        self.assertEqual(human, [])

    def test_it_never_reruns_an_in_flight_job(self):
        """Re-running a live run CANCELS it, cancelled reads as failed, and
        the loop feeds itself. Eighteen rounds of that is on the record."""
        rerunnable, _ = mt.classify_failures(
            [check("Tests", conclusion="cancelled", status="in_progress")], cfg())
        self.assertEqual(rerunnable, [])

        # And at the run level too, not only the check level.
        client = FakeClient(
            [pr(1)],
            checks={SHA: green(3) + [check("Tests", conclusion="cancelled", run_id=42)]},
            comments={1: []},
            run_statuses={42: "in_progress"})
        mt.run(client, cfg(plugin_paths=[]), dry_run=False, now=NOW)
        self.assertEqual(client.reruns, [])

    def test_it_stops_at_the_attempt_cap(self):
        c = cfg()
        v = mt.Verdict(mt.SKIP_RED, "red")
        self.assertEqual(mt.may_unstick(v, 0, 0, c)[0], True)
        self.assertEqual(mt.may_unstick(v, 2, 2, c)[0], False)
        self.assertEqual(mt.may_unstick(v, 0, 3, c)[0], False)
        self.assertEqual(mt.may_unstick(v, 1, 2, c)[0], True)

    def test_the_cap_is_counted_from_its_own_comments(self):
        comments = [
            {"body": f"{mt.UNSTICK_MARKER} sha={SHA} action=rerun -->\nx"},
            {"body": f"{mt.UNSTICK_MARKER} sha={OLD_SHA} action=rebase -->\nx"},
            {"body": "an ordinary human comment"},
        ]
        per_sha, per_pr = mt.unstick_attempts(comments, SHA)
        self.assertEqual((per_sha, per_pr), (1, 2))

    def test_unread_comments_raise_rather_than_reading_as_zero(self):
        with self.assertRaises(mt.MergeTrainError):
            mt.unstick_attempts(None, SHA)

    def test_it_never_unsticks_and_merges_in_one_run(self):
        """The thing judging green must never be the thing that just changed
        the branch. PR 1 is red and unstickable; PR 2 is green and ready.
        Exactly one action happens, and it is the merge."""
        prs = [pr(1), pr(2)]
        client = FakeClient(
            prs,
            checks={SHA: green(3) + [check("Tests", conclusion="cancelled", run_id=42)]},
            comments={1: [], 2: []})
        rep = mt.run(client, cfg(plugin_paths=[]), dry_run=False, now=NOW)
        # Both pull requests share SHA in this fake, so #1 is red and #2 is
        # red too: nothing merges, and exactly ONE unstick happens.
        self.assertLessEqual(len(client.merged) + len(client.reruns), 1)

        # Now the clean version of the same question.
        prs2 = [pr(1, headRefOid=OLD_SHA), pr(2, headRefOid=SHA)]
        client2 = FakeClient(
            prs2,
            checks={OLD_SHA: [check("Tests", conclusion="cancelled",
                                    head_sha=OLD_SHA, run_id=42)] +
                             [check(f"c{i}", head_sha=OLD_SHA) for i in range(3)],
                    SHA: green(3)},
            comments={1: [], 2: []})
        rep2 = mt.run(client2, cfg(plugin_paths=[]), dry_run=False, now=NOW)
        self.assertEqual(client2.merged, [2])
        self.assertEqual(client2.reruns, [], "it merged AND unstuck in one run")
        self.assertEqual(len(rep2.unstuck), 0)

    def test_an_unstickable_red_is_re_run_when_nothing_is_ready(self):
        client = FakeClient(
            [pr(1)],
            checks={SHA: green(3) + [check("Tests", conclusion="cancelled", run_id=42)]},
            comments={1: []})
        rep = mt.run(client, cfg(plugin_paths=[]), dry_run=False, now=NOW)
        self.assertEqual(client.reruns, [42])
        self.assertEqual(client.merged, [])
        self.assertTrue(any(mt.UNSTICK_MARKER in b for _, b in client.comments_posted))

    def test_a_code_defect_is_labelled_for_a_human_and_not_touched(self):
        client = FakeClient(
            [pr(1)],
            checks={SHA: green(3) + [check("Tests", conclusion="failure")]},
            comments={1: []})
        mt.run(client, cfg(plugin_paths=[]), dry_run=False, now=NOW)
        self.assertEqual(client.reruns, [])
        self.assertIn((1, "needs-human"), client.labels)

    def test_unsticking_can_be_disabled_entirely(self):
        client = FakeClient(
            [pr(1)],
            checks={SHA: green(3) + [check("Tests", conclusion="cancelled", run_id=42)]},
            comments={1: []})
        mt.run(client, cfg(plugin_paths=[], unstick_enabled=False),
               dry_run=False, now=NOW)
        self.assertEqual(client.reruns, [])


class TheLabelItRelieson(_Quiet):

    def test_the_needs_human_label_is_created_before_it_is_applied(self):
        """None of the three repos had a `needs-human` label when this
        shipped, and `gh pr edit --add-label` on a label that does not exist
        FAILS. The escalation would then be a comment and an email with no
        visible mark on the pull request, which is the half a person scans."""
        calls = []

        def fake_run(cmd, **kw):
            calls.append(list(cmd))
            class P:
                returncode = 0
                stdout = ""
                stderr = ""
            return P()

        real = mt._run
        mt._run = fake_run
        try:
            mt.GitHubClient("dk-forge/test", Path(".")).add_label(7, "needs-human")
        finally:
            mt._run = real

        self.assertEqual(len(calls), 2)
        self.assertIn("label", calls[0])
        self.assertIn("create", calls[0])
        self.assertIn("--force", calls[0])
        self.assertIn("--add-label", calls[1])


class TheSquashMergeRetry(_Quiet):
    """gh run view 41460425348 --log-failed: `gh pr merge 581` failed with
    `GraphQL: Base branch was modified. Review and try the merge again.`
    (mergePullRequest) one second after an unrelated commit landed on main.
    That is GitHub's own transient race, not a conflict with this pull
    request, so the real fix is one retry -- anything else must still raise."""

    def _fake_run(self, outcomes):
        calls = []

        def fake_run(cmd, **kw):
            calls.append(list(cmd))
            returncode, stdout, stderr = outcomes[len(calls) - 1]
            class P:
                pass
            p = P()
            p.returncode, p.stdout, p.stderr = returncode, stdout, stderr
            return p

        return calls, fake_run

    def test_a_base_branch_modified_race_is_retried_once(self):
        calls, fake_run = self._fake_run([
            (1, "", "GraphQL: Base branch was modified. Review and try the "
                    "merge again. (mergePullRequest)"),
            (0, "", ""),
        ])
        real = mt._run
        mt._run = fake_run
        try:
            mt.GitHubClient("dk-forge/test", Path(".")).squash_merge(581)
        finally:
            mt._run = real
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], calls[1])

    def test_a_second_base_branch_modified_still_raises(self):
        calls, fake_run = self._fake_run([
            (1, "", "GraphQL: Base branch was modified."),
            (1, "", "GraphQL: Base branch was modified."),
        ])
        real = mt._run
        mt._run = fake_run
        try:
            with self.assertRaises(mt.MergeTrainError):
                mt.GitHubClient("dk-forge/test", Path(".")).squash_merge(581)
        finally:
            mt._run = real
        self.assertEqual(len(calls), 2)

    def test_an_unrelated_merge_failure_is_never_retried(self):
        calls, fake_run = self._fake_run([
            (1, "", "GraphQL: Pull Request is not mergeable"),
        ])
        real = mt._run
        mt._run = fake_run
        try:
            with self.assertRaises(mt.MergeTrainError):
                mt.GitHubClient("dk-forge/test", Path(".")).squash_merge(581)
        finally:
            mt._run = real
        self.assertEqual(len(calls), 1)

# ---------------------------------------------------------------- sync main

HEAD_SHA = "b" * 40
LIVE_SHA = "c" * 40
PLUGIN_FILE = "wordpress-plugin/ai-layoff-tracker/includes/api.php"


class MainClient:
    """Answers what `sync_main()` asks, and records every dispatch."""

    def __init__(self, *, head=HEAD_SHA, head_age_min=120, shipped=LIVE_SHA,
                 changed=(PLUGIN_FILE,), last_deploy_min=180, has_run=False,
                 fail_dispatch=(), fail_reads=False):
        self.head, self.head_age_min, self.shipped = head, head_age_min, shipped
        self.changed, self.last_deploy_min = changed, last_deploy_min
        self.has_run, self.fail_dispatch = has_run, set(fail_dispatch)
        self.fail_reads = fail_reads
        self.dispatched = []

    def main_head(self, branch):
        if self.fail_reads:
            raise mt.MergeTrainError("NOREAD")
        return self.head, NOW - timedelta(minutes=self.head_age_min)

    def last_successful_deploy_sha(self, wf, branch):
        return self.shipped

    def changed_files_between(self, base, head):
        return None if self.changed is None else list(self.changed)

    def last_deploy_at(self, wf):
        if self.last_deploy_min is None:
            return None
        return NOW - timedelta(minutes=self.last_deploy_min)

    def workflow_has_run_for(self, wf, sha):
        return self.has_run

    def dispatch(self, wf, ref, *, expected_sha=""):
        if wf in self.fail_dispatch:
            raise mt.MergeTrainError(f"HTTP 403 dispatching {wf}")
        self.dispatched.append((wf, ref))


def sync_cfg(**over):
    base = dict(plugin_paths=["wordpress-plugin/ai-layoff-tracker/"],
                deploy_workflow="deploy-plugin.yml",
                post_merge_workflows=["tests.yml"])
    base.update(over)
    return cfg(**base)


class TheTokenMergeStartsNothing(_Quiet):
    """A merge made with the default Actions token starts no on-push workflow,
    so PR #393 merged as 8603269b and never deployed. The train reconciles
    main itself, by dispatch, which that token IS allowed to raise."""

    def sync(self, client, *, dry_run=False, merged=(), **over):
        rep = mt.Report(dry_run=dry_run)
        rep.merged.extend(merged)
        problems = mt.sync_main(client, sync_cfg(**over), rep, dry_run=dry_run, now=NOW)
        return rep, problems

    def test_only_plugin_dispatch_carries_the_compared_main_sha(self):
        from unittest.mock import patch
        c = MainClient()
        c.dispatch = mt.GitHubClient("dk-forge/test", Path(".")).dispatch
        with patch.object(mt, "_run") as run:
            _, problems = self.sync(c, merged=[393])
        self.assertEqual(problems, [])
        self.assertEqual([call.args[0] for call in run.call_args_list], [
            ["gh", "workflow", "run", "deploy-plugin.yml", "-R", "dk-forge/test",
             "--ref", "main", "-f", f"expected_sha={c.head}"],
            ["gh", "workflow", "run", "tests.yml", "-R", "dk-forge/test", "--ref", "main"],
        ])

    def test_a_plugin_change_on_main_is_deployed_and_tested(self):
        c = MainClient()
        rep, problems = self.sync(c, merged=[393])
        self.assertEqual(c.dispatched, [("deploy-plugin.yml", "main"), ("tests.yml", "main")])
        self.assertEqual(rep.dispatched, ["deploy-plugin.yml", "tests.yml"])
        self.assertEqual(problems, [])

    def test_never_two_deploys_inside_the_hour(self):
        c = MainClient(last_deploy_min=59, has_run=True)
        rep, problems = self.sync(c)
        self.assertEqual(c.dispatched, [])
        self.assertEqual(problems, [])
        self.assertTrue(any("later tick" in l for l in rep.lines))

    def test_the_next_tick_catches_up_a_deploy_that_was_skipped(self):
        c = MainClient(last_deploy_min=61, has_run=True)
        self.sync(c)   # nothing merged in THIS run: it is a reconcile
        self.assertEqual(c.dispatched, [("deploy-plugin.yml", "main")])

    def test_an_in_flight_deploy_keeps_the_window_shut(self):
        c = MainClient(last_deploy_min=0, has_run=True)
        self.sync(c)
        self.assertEqual(c.dispatched, [])

    def test_a_change_outside_the_plugin_deploys_nothing(self):
        c = MainClient(changed=("railway/cron.py", "docs/TECHLOG.md"), has_run=True)
        self.sync(c)
        self.assertEqual(c.dispatched, [])

    def test_the_deploy_workflow_file_is_in_its_own_paths_filter(self):
        c = MainClient(changed=(".github/workflows/deploy-plugin.yml",), has_run=True)
        self.sync(c)
        self.assertEqual(c.dispatched, [("deploy-plugin.yml", "main")])

    def test_live_already_matches_main(self):
        c = MainClient(shipped=HEAD_SHA, has_run=True)
        self.sync(c)
        self.assertEqual(c.dispatched, [])

    def test_a_truncated_compare_is_read_as_may_differ(self):
        c = MainClient(changed=None, has_run=True)
        self.sync(c)
        self.assertEqual(c.dispatched, [("deploy-plugin.yml", "main")])

    def test_no_green_deploy_on_record_is_unknown_and_loud(self):
        c = MainClient(shipped=None, has_run=True)
        _, problems = self.sync(c)
        self.assertEqual(c.dispatched, [])
        self.assertEqual(len(problems), 1)
        self.assertIn("UNKNOWN", problems[0])

    def test_an_unreadable_deploy_time_dispatches_nothing(self):
        c = MainClient(last_deploy_min=None, has_run=True)
        _, problems = self.sync(c)
        self.assertEqual(c.dispatched, [])
        self.assertEqual(len(problems), 1)

    def test_a_dry_run_dispatches_nothing(self):
        c = MainClient()
        rep, problems = self.sync(c, dry_run=True)
        self.assertEqual(c.dispatched, [])
        self.assertEqual(sum("WOULD DISPATCH" in l for l in rep.lines), 2)

    def test_main_already_tested_is_not_tested_twice(self):
        c = MainClient(shipped=HEAD_SHA, has_run=True)
        self.sync(c, merged=[1])
        self.assertEqual(c.dispatched, [])

    def test_a_fresh_push_by_a_person_is_given_time_to_start_its_own_run(self):
        c = MainClient(shipped=HEAD_SHA, head_age_min=2)
        self.sync(c)
        self.assertEqual(c.dispatched, [])

    def test_a_fresh_head_the_train_made_itself_is_not_waited_on(self):
        c = MainClient(shipped=HEAD_SHA, head_age_min=0)
        self.sync(c, merged=[7])
        self.assertEqual(c.dispatched, [("tests.yml", "main")])

    def test_a_failed_deploy_dispatch_is_loud_and_tests_still_dispatch(self):
        c = MainClient(fail_dispatch=["deploy-plugin.yml"])
        rep, problems = self.sync(c, merged=[393])
        self.assertEqual(c.dispatched, [("tests.yml", "main")])
        self.assertEqual(len(problems), 1)
        self.assertIn("deploy", problems[0])
        self.assertEqual(rep.merged, [393])   # nothing is undone

    def test_an_unreadable_main_is_a_problem_not_an_exception(self):
        c = MainClient(fail_reads=True)
        _, problems = self.sync(c)
        self.assertEqual(c.dispatched, [])
        self.assertEqual(len(problems), 1)

    def test_dispatch_uses_the_workflow_run_command_on_the_branch(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append(list(cmd))

        real = mt._run
        mt._run = fake_run
        try:
            mt.GitHubClient("dk-forge/test", Path(".")).dispatch("tests.yml", "main")
        finally:
            mt._run = real
        self.assertEqual(calls, [["gh", "workflow", "run", "tests.yml",
                                  "-R", "dk-forge/test", "--ref", "main"]])


class TheShippedWiring(unittest.TestCase):
    """The config and the workflows must agree, or a dispatch is a 422."""

    ROOT = Path(__file__).resolve().parents[2]

    def test_every_dispatched_workflow_declares_workflow_dispatch(self):
        c = mt.Config.load(self.ROOT / ".github" / "merge-train.json")
        names = list(c.post_merge_workflows) + [c.deploy_workflow]
        self.assertIn("tests.yml", names)
        self.assertIn("deploy-plugin.yml", names)
        for name in names:
            text = (self.ROOT / ".github" / "workflows" / name).read_text()
            self.assertRegex(text, r"(?m)^  workflow_dispatch:", name)

    def test_the_deploy_paths_mirror_the_deploy_workflow_filter(self):
        c = mt.Config.load(self.ROOT / ".github" / "merge-train.json")
        text = (self.ROOT / ".github" / "workflows" / c.deploy_workflow).read_text()
        block = text.split("paths:", 1)[1].split("workflow_dispatch", 1)[0]
        declared = sorted(l.strip()[2:].strip("'\"").replace("**", "")
                          for l in block.splitlines() if l.strip().startswith("- "))
        self.assertEqual(declared, sorted(mt.deploy_paths(c)))

    def test_the_train_may_dispatch_and_never_cancels_a_deploy(self):
        train = (self.ROOT / ".github" / "workflows" / "merge-train.yml").read_text()
        self.assertRegex(train, r"(?m)^  actions: write")
        deploy = (self.ROOT / ".github" / "workflows" / "deploy-plugin.yml").read_text()
        self.assertIn("cancel-in-progress: false", deploy)


if __name__ == "__main__":
    unittest.main()
