"""Signed-in app users see "Dashboard" in the blog header (Dk 2026-12-23).

The script runs in the browser because the blog page is cached and identical
for everyone. Pinned: it swaps ONLY the header sign-in link, only when an
unexpired app session exists, never touches the footer's sign-in link, never
sends or stores the token, and does nothing (and does not throw) without one.
"""
import json
import os
import re
import shutil
import subprocess
import textwrap

import pytest

PLUGIN = os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin", "ai-layoff-tracker")
SRC = open(os.path.join(PLUGIN, "includes", "header-dashboard-link.php"), encoding="utf-8").read()
MAIN = open(os.path.join(PLUGIN, "ai-layoff-tracker.php"), encoding="utf-8").read()
SCRIPT = re.search(r"<script id=\"alt-header-dashboard-link\">(.*?)</script>", SRC, re.S).group(1)

NODE = shutil.which("node")


def _run(storage, links):
    harness = textwrap.dedent("""
        const store = %s;
        global.localStorage = { get length(){return Object.keys(store).length;},
          key:(i)=>Object.keys(store)[i], getItem:(k)=>store[k] ?? null };
        const links = %s.map(l => ({ ...l, attrs:{href:l.href},
          closest:(s)=> l.footer ? {} : null,
          setAttribute(k,v){ this.attrs[k]=v; }, textContent:l.text }));
        global.document = { querySelectorAll:()=>links };
        %s
        console.log(JSON.stringify(links.map(l=>({text:l.textContent,href:l.attrs.href}))));
    """) % (json.dumps(storage), json.dumps(links), SCRIPT)
    out = subprocess.run([NODE, "-e", harness], capture_output=True, text=True, check=True).stdout
    return json.loads(out.strip().splitlines()[-1])


HEADER = {"href": "https://asktherecruiter.com/?login=1&utm_source=blog", "text": "Sign in", "footer": False}
FOOTER = {"href": "https://asktherecruiter.com/?login=1", "text": "Sign in", "footer": True}


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_signed_in_header_link_becomes_dashboard_and_footer_is_untouched():
    far = 4102444800
    got = _run({"sb-abcdefg-auth-token": json.dumps({"access_token": "x", "expires_at": far})}, [HEADER, FOOTER])
    assert got[0] == {"text": "Dashboard", "href": "https://asktherecruiter.com/dashboard"}
    assert got[1]["text"] == "Sign in"


@pytest.mark.skipif(not NODE, reason="node not installed")
@pytest.mark.parametrize("storage", [
    {},
    {"sb-abcdefg-auth-token": json.dumps({"access_token": "x", "expires_at": 1})},
    {"sb-abcdefg-auth-token": "not json"},
    {"other-key": json.dumps({"access_token": "x"})},
])
def test_no_unexpired_session_changes_nothing_and_never_throws(storage):
    got = _run(storage, [HEADER])
    assert got[0]["text"] == "Sign in" and "login=1" in got[0]["href"]


def test_script_never_sends_or_stores_the_token_and_is_registered():
    assert not re.search(r"fetch\(|XMLHttpRequest|sendBeacon|setItem|document\.cookie", SCRIPT)
    assert "header-dashboard-link.php" in MAIN
