#!/usr/bin/env python3
"""Keep the live plugin equal to main without a person (Dk, 20 Dec 2026).

The merge train merges green, independently reviewed PRs, but a merge made with
the Actions token starts no deploy, and deploy-plugin.yml is dispatch-only. This
runs on a schedule: if main's plugin version differs from the version the live
tracker page serves, main's latest tests run is green, and this commit has not
already been deployed twice, it dispatches deploy-plugin.yml. The NEXT run reads
the live page again, which is the check after: a green upload proves nothing
until the page serves the version. Two deploys of the same commit that still do
not match open a `needs-human` issue instead of looping. Rollback is a revert
commit; the same loop then redeploys the previous version.

`decide()` is pure and tested. Stdlib only.
"""
from __future__ import annotations

from functools import partial
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

PLUGIN_FILE = "wordpress-plugin/ai-layoff-tracker/ai-layoff-tracker.php"
LIVE_URL = "https://asktherecruiter.com/blog/ai-layoff-tracker/"
MAX_DEPLOYS_PER_SHA = 2
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
_MAIN = re.compile(r"define\('ALT_VERSION',\s*'(\d+\.\d+\.\d+)'\)")
_LIVE = re.compile(r"/plugins/ai-layoff-tracker/[^\"' ]{0,120}?ver=(\d+\.\d+\.\d+)")


def main_version(php: str) -> str | None:
    m = _MAIN.search(php or "")
    return m.group(1) if m else None


def live_versions(html: str) -> set[str]:
    return set(_LIVE.findall(html or ""))


def decide(main_ver, live: set[str], tests_ok: bool | None, deploys_for_sha: int,
           deploy_running: bool, reader: set[str] | None = None) -> tuple[str, str]:
    """-> (action, reason); action is one of ok / deploy / wait / alert."""
    if not main_ver:
        return "alert", "could not read ALT_VERSION from main"
    if not live:
        return "wait", "the live page showed no plugin version (host or cache unreadable); not deploying blind"
    if live == {main_ver}:
        if reader is not None and reader != {main_ver}:
            return "wait", (f"origin serves {main_ver} but the bare reader URL serves {sorted(reader)}; "
                            "shared-cache TTL, not a failed deploy")
        return "ok", f"live serves {main_ver}, same as main"
    if deploy_running:
        return "wait", "a deploy is already running"
    if tests_ok is not True:
        return "wait", "main's tests are not green on this commit yet"
    if deploys_for_sha >= MAX_DEPLOYS_PER_SHA:
        return "alert", (f"live serves {sorted(live)} but main is {main_ver} after "
                         f"{deploys_for_sha} deploys of this commit")
    return "deploy", f"main is {main_ver}, live serves {sorted(live)}"


# The hourly blog read budget would answer a 30-minute freshness probe from its own cache, which
# defeats the check; reader_freshness.py takes the same uncached path on purpose.
_open = urllib.request.urlopen


class BudgetExpired(Exception):
    """Stop before starting another operation without enough time."""


def _timeout(deadline: float, cap: float = 15, *, write: bool = False) -> float:
    remaining = deadline - time.monotonic()
    if remaining < (cap if write else 1):
        raise BudgetExpired
    return min(cap, remaining)


def _gh(*args: str, deadline: float) -> str:
    return subprocess.run(["gh", "api", *args], capture_output=True, text=True, check=True,
                          timeout=_timeout(deadline, write="POST" in args)).stdout


def _wait_for_tests(repo: str, sha: str, *, deadline: float) -> bool:
    """Bot-dispatched tests may finish without a workflow_run notification."""
    for _ in range(12):
        if time.monotonic() + 15 >= deadline:
            return False
        time.sleep(15)
        try:
            if json.loads(_gh(f"repos/{repo}/commits/main", deadline=deadline))["sha"] != sha:
                return False
            page = _gh(f"repos/{repo}/actions/workflows/tests.yml/runs?branch=main&head_sha={sha}&per_page=1",
                       deadline=deadline)
        except (BudgetExpired, subprocess.TimeoutExpired):
            return False
        latest = next(iter(json.loads(page)["workflow_runs"]), {})
        if latest.get("status") == "completed":
            return (time.monotonic() < deadline and latest.get("head_sha") == sha
                    and latest.get("conclusion") == "success")
    return False


def main() -> int:
    # Of the five minutes, reserve 45s for checkout and job overhead and
    # the last minute of script time for rechecking a successful poll.
    try:
        return _reconcile(deadline=time.monotonic() + 255)
    except BudgetExpired:
        print("deploy-reconcile: wait: insufficient time for another operation")
        return 0


def _reconcile(*, deadline: float, tested_sha: str | None = None) -> int:
    api = partial(_gh, deadline=deadline)
    read_timeout = 15 if tested_sha is not None else 60
    repo = os.environ["GITHUB_REPOSITORY"]
    sha = json.loads(api(f"repos/{repo}/commits/main"))["sha"]
    if tested_sha is not None and sha != tested_sha:
        return 0
    php = api("-H", "Accept: application/vnd.github.raw", f"repos/{repo}/contents/{PLUGIN_FILE}?ref={sha}")
    req = urllib.request.Request(f"{LIVE_URL}?cb={os.getpid()}", headers={"User-Agent": UA})
    try:
        html = _open(req, timeout=_timeout(deadline, read_timeout)).read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001 - an unreadable page is a wait, never a deploy
        print(f"live page unreadable: {type(exc).__name__}")
        html = ""
    # Readers request the bare URL, which a shared cache can hold after the origin moved on.
    try:
        bare = _open(urllib.request.Request(LIVE_URL, headers={"User-Agent": UA}), timeout=_timeout(deadline, read_timeout))
        reader = live_versions(bare.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001 - unreadable reader view is a wait
        reader = set()
    runs = json.loads(api(f"repos/{repo}/actions/workflows/deploy-plugin.yml/runs?per_page=30"))["workflow_runs"]
    running = any(r["status"] != "completed" for r in runs)
    # Every finished attempt on this commit counts, failures included: a down FTP
    # host must reach the alert, not a redeploy every 30 minutes forever.
    deploys = sum(1 for r in runs if r["head_sha"] == sha and r["status"] == "completed"
                  and r["conclusion"] in ("success", "failure", "timed_out"))
    suites = json.loads(api(f"repos/{repo}/actions/workflows/tests.yml/runs?branch=main&head_sha={sha}&per_page=5"))
    # Never fall back to an older success while the latest rerun is pending.
    latest = next(iter(suites["workflow_runs"]), {})
    tests_ok = latest.get("status") == "completed" and latest.get("conclusion") == "success"
    version, live = main_version(php), live_versions(html)
    action, reason = decide(version, live, tests_ok, deploys, running, reader)
    print(f"deploy-reconcile: {action}: {reason}")
    # Ledger commits made with GITHUB_TOKEN receive no push CI. Only a
    # scheduled check may fill that gap. Never retry an existing run here.
    if (tested_sha is None and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
            and suites.get("total_count") == 0 and not suites["workflow_runs"]
            and version and live and live != {version}
            and not running and deploys < MAX_DEPLOYS_PER_SHA):
        if json.loads(api(f"repos/{repo}/commits/main"))["sha"] != sha:
            return 0
        # Recheck after the tip lookup in case the merge train started CI.
        fresh = json.loads(api(f"repos/{repo}/actions/workflows/tests.yml/runs?branch=main&head_sha={sha}&per_page=1"))
        if fresh.get("total_count") == 0 and not fresh["workflow_runs"]:
            api("-X", "POST", f"repos/{repo}/actions/workflows/tests.yml/dispatches",
                "-f", "ref=main")
            print(f"requested missing main tests for {sha}; waiting for verified completion")
            if _wait_for_tests(repo, sha, deadline=deadline - 60):
                # Re-read both live views, deployment attempts and latest CI.
                # This second pass cannot request another test run.
                return _reconcile(deadline=deadline, tested_sha=sha)
        return 0
    if action == "deploy":
        # Dispatch needs a branch ref. Never use an earlier tip's green checks.
        if json.loads(api(f"repos/{repo}/commits/main"))["sha"] != sha:
            print("deploy-reconcile: wait: main moved; recheck the next commit on the next run")
            return 0
        api("-X", "POST", f"repos/{repo}/actions/workflows/deploy-plugin.yml/dispatches",
            "-f", "ref=main", "-f", f"inputs[expected_sha]={sha}")
        print("dispatched deploy-plugin.yml")
    elif action == "alert":
        title = "Plugin deploy did not reach the live page"
        body = reason + f"\n\nCommit {sha}. Auto-deploy stopped after {MAX_DEPLOYS_PER_SHA} tries; roll back by reverting the commit."
        found = subprocess.run(["gh", "issue", "list", "-R", repo, "--state", "open", "--label", "needs-human",
                                "--search", f'"{title}" in:title', "--json", "number", "--jq", ".[0].number"],
                               capture_output=True, text=True, timeout=_timeout(deadline)).stdout.strip()
        if found:
            subprocess.run(["gh", "issue", "comment", found, "-R", repo, "--body", body], check=False, timeout=_timeout(deadline, write=True))
        else:
            subprocess.run(["gh", "issue", "create", "-R", repo, "--title", title, "--label", "needs-human",
                            "--body", body], check=False, timeout=_timeout(deadline, write=True))
        print(f"alerted: {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
