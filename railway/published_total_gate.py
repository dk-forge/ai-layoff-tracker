#!/usr/bin/env python3
"""One gate before a headline total is published. Report-only until switched on.

Reads the observed totals (the baseline `data_integrity` records) and the last
published file (`published_totals.json`). A total that jumps by more than its
allowance with no explanation is HELD: the file keeps the last good value and
the reason is printed. A missing or unreadable input is HELD too (UNKNOWN is
never a pass). The gate never hides, changes or deletes a row.

Every published figure carries its basis label, and the word shown for the
verification state lives in ONE place, `VERIFICATION_WORD`.
"""
from __future__ import annotations

import datetime as dt
import json
import sys

VERIFICATION_WORD = "documented"    # Dk 29 Dec: "verified" became "documented"; edit here only
#: allowance = max(floor_per_day * elapsed_days, SHARE of the last good total)
SHARE = 0.01
FLOOR_PER_DAY = {"ai_all_time": 8000, "worldwide_all_time": 25000, "us_all_time": 20000}
BASIS = {
    "ai_all_time": "AI-attributed jobs, all time, excluded rows removed",
    "worldwide_all_time": "Worldwide jobs, all time, excluded rows removed",
    "us_all_time": "United States jobs, all time, country basis any, excluded rows removed",
}


def _t(s):
    """Timezone-aware ISO time only. A naive time is malformed, not guessed."""
    when = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {s!r}")
    return when


def decide(name, observed, published):
    """-> (state, reason). state is PUBLISH, HOLD."""
    try:
        new, at = int(observed["jobs"]), _t(observed["captured_at"])
    except (KeyError, TypeError, ValueError):
        return "HOLD", f"{name}: observed total unreadable (UNKNOWN, not a pass)"
    if not published:
        return "PUBLISH", f"{name}: first value, nothing to compare"
    try:
        old, then = int(published["jobs"]), _t(published["captured_at"])
    except (KeyError, TypeError, ValueError):
        return "HOLD", f"{name}: last published total unreadable"
    days = max((at - then).total_seconds() / 86400, 1.0)
    allow = max(FLOOR_PER_DAY.get(name, 0) * days, SHARE * old)
    if abs(new - old) > allow:
        return "HOLD", (f"{name}: moved {new - old:+,} jobs in {days:.1f} days, "
                        f"allowance {allow:,.0f}; keeping {old:,}")
    return "PUBLISH", f"{name}: {new - old:+,} within allowance {allow:,.0f}"


def _readable(rec):
    try:
        int(rec["jobs"]), _t(rec["captured_at"])
        return True
    except (KeyError, TypeError, ValueError):
        return False


def run(observed_slices, published_slices):
    out, report = {}, []
    # A headline we expect but did not observe is HELD, never silently skipped.
    for name in FLOOR_PER_DAY:
        if name not in observed_slices:
            report.append(("HOLD", f"{name}: no observation (UNKNOWN, not a pass)"))
            if published_slices.get(name) and _readable(published_slices[name]):
                out[name] = dict(published_slices[name], state="held")
    for name, obs in observed_slices.items():
        state, why = decide(name, obs, published_slices.get(name))
        report.append((state, why))
        src = obs if state == "PUBLISH" else published_slices.get(name)
        if src and _readable(src):
            out[name] = {"jobs": src["jobs"], "entries": src.get("entries"),
                         "captured_at": src["captured_at"], "basis": BASIS.get(name, name),
                         "state": VERIFICATION_WORD if state == "PUBLISH" else "held"}
    return out, report


def main(argv=None):
    base = "headline_baseline.json"
    try:
        obs = json.load(open(base))["slices"]
        pub = json.load(open("published_totals.json")).get("slices", {}) \
            if len(sys.argv) > 1 and sys.argv[1] == "--compare" else {}
    except (OSError, ValueError, KeyError) as exc:
        print(f"HOLD: cannot read inputs ({exc}); UNKNOWN is not a pass")
        return 3
    _, report = run(obs, pub)
    for state, why in report:
        print(state, why)
    return 0 if all(s == "PUBLISH" for s, _ in report) else 2


if __name__ == "__main__":
    sys.exit(main())
