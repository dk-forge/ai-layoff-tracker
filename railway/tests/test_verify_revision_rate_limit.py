"""The deploy verify step must survive a GitHub API 403 rate limit (todo#4358)."""
import pathlib
import re

WORKFLOW = pathlib.Path(__file__).resolve().parents[2] / ".github/workflows/deploy-plugin.yml"


def _verify_step() -> str:
    text = WORKFLOW.read_text()
    return text[text.index("  verify-revision:"):]


def test_verify_reads_are_authenticated():
    step = _verify_step()
    assert "GH_READ_TOKEN: ${{ github.token }}" in step
    assert 'add_header("Authorization"' in step


def test_verify_retries_rate_limit_instead_of_failing():
    step = _verify_step()
    assert re.search(r"\(403, 429, 500, 502, 503, 504\)", step)


def test_no_bare_urlopen_remains_in_verify():
    step = _verify_step()
    calls = [l for l in step.splitlines() if "urllib.request.urlopen(" in l]
    assert len(calls) == 1, calls  # only inside api()
