"""Read-only live probe of the WARN source hosts (todo#3253, 2026-12-12).

Cloud sessions cannot reach state WARN sites, and a collector that "kept N
notices" can still be reading a stale table. This fetches ONE URL from a runner
with real egress and prints its status, size and every regex match, so a
collector check needs no new workflow.

Safety, in code and not in the workflow: a single GET, no cookies, no secrets,
no POST, no redirect followed, and a host is refused unless it already appears
as an https URL in the WARN source modules (so the allowlist is the set of
sites this repo already reads, and cannot be pointed anywhere new from a
dispatch). Output is capped.

    python3 railway/source_probe.py <url> <regex> [max_lines]
"""
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
SOURCE_FILES = ("sources/warn.py", "sources/warn_custom.py", "sources/warn_new_states.py",
                "sources/warn_dc.py", "sources/warn_llm.py", "sources/warn_mn_letters.py",
                "sources/warn_hi_ocr.py")
_URL = re.compile(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:[:/][^\s\"'<>)]*)?")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/120.0 Safari/537.36")
MAX_BYTES = 5_000_000
MAX_OUT_CHARS = 20_000


def allowed_hosts(root=HERE):
    hosts = set()
    for rel in SOURCE_FILES:
        try:
            text = (Path(root) / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in _URL.finditer(text):
            host = urlsplit(m.group(0)).hostname
            if host:
                hosts.add(host.lower())
    return hosts


def refusal(url, hosts):
    """Why a URL may not be probed, or None."""
    u = urlsplit(url)
    if u.scheme != "https" or u.username or u.password or u.port not in (None, 443):
        return "only plain https URLs on port 443, with no credentials"
    if (u.hostname or "").lower() not in hosts:
        return f"host {u.hostname!r} is not one the WARN source modules already read"
    return None


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    url, pattern = argv[1], argv[2]
    try:
        limit = max(1, min(int(argv[3]), 500)) if len(argv) > 3 else 40
        rx = re.compile(pattern)
    except (ValueError, re.error) as exc:
        print(f"bad argument: {exc}")
        return 2
    why = refusal(url, allowed_hosts())
    if why:
        print(f"refused: {why}")
        return 2
    import urllib.error
    import urllib.request

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    req = urllib.request.Request(url, headers={"User-Agent": UA}, method="GET")
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        resp = opener.open(req, timeout=60)
    except urllib.error.HTTPError as exc:
        resp = exc
    except Exception as exc:
        print(f"fetch failed: {exc}")
        return 1
    body = resp.read(MAX_BYTES).decode("utf-8", errors="replace")
    print(f"status={resp.status} bytes={len(body)} "
          f"type={resp.headers.get('Content-Type')} location={resp.headers.get('Location')}")
    shown, out = 0, []
    for m in rx.finditer(body):
        out.append(m.group(0)[:300])
        shown += 1
        if shown >= limit:
            break
    print("\n".join(out)[:MAX_OUT_CHARS] if out else "NO MATCH for pattern")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
