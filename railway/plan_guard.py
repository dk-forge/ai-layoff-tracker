"""A plan is not an executed cut (2026-12-13).

Row 188906 stored "German plants ponder future after VW board backs 50,000 job
cuts" as a VERIFIED 50,000: the model returned announced=false for a headline
that reports a board approving a plan. The owner's rule counts announced plans
apart from verified cuts, so a plan sentence must set announced=true whatever
the model said. Pure and text-based: no model, no network.

A row is a plan when the opening of the text carries plan language
("board backs", "plans to", "will cut", "to cut", "up to N jobs", "by 2030")
AND nothing in it says the cuts are executed or underway (laid off, has cut,
notified, WARN, began, starts, effective). The executed cues win: "will lay off
1,200 workers, per a WARN notice filed Monday" is a filing, not a plan.
"""
import re

_VERBS = r"(?:cut|cuts|cutting|eliminate|eliminating|axe|axing|slash|slashing|shed|shedding|lay\s+off|reduc\w+|trim\w*)"
_PLAN = re.compile(
    r"\bboard\s+(?:backs|approves|endorses|signs\s+off|green-?lights)\b[^.;]{0,60}\b(?:job\s+)?" + _VERBS
    + r"|\b(?:plans?|planning|intends?|expects?|aims?|proposes?|proposed|set|poised|looking|seeks?|to\s+announce)\s+to\s+(?:\w+\s+){0,2}" + _VERBS
    + r"|\b(?:will|would)\s+(?:\w+\s+){0,2}" + _VERBS
    + r"|\bto\s+" + _VERBS + r"\s+(?:up\s+to\s+|about\s+|around\s+|some\s+|more\s+than\s+)?[\d,.]+"
    + r"|\bup\s+to\s+[\d,.]+\s+(?:\w+\s+){0,2}(?:jobs|roles|positions|workers|employees|staff)\b"
    + r"|\b" + _VERBS + r"\b[^.;]{0,80}\bby\s+(?:the\s+end\s+of\s+)?(?:20[2-5]\d)\b",
    re.I)
_EXECUTED = re.compile(
    r"\b(?:has|have|had)\s+(?:\w+\s+)?(?:cut|laid\s+off|eliminated|let\s+go|axed|shed|fired)\b"
    r"|\b(?:laid\s+off|let\s+go|fired|dismissed)\s+(?:about\s+|around\s+|some\s+)?[\d,.]+"
    r"|\b(?:were|are\s+being|was)\s+(?:laid\s+off|let\s+go|cut|dismissed)\b"
    r"|\bWARN\b|\bnotified\b"
    r"|\bnotices?\s+(?:was\s+|were\s+)?filed\b|\bfiled\s+(?:an?\s+|its\s+)?(?:WARN|notices?)\b"
    r"|\b(?:began|begun|started|starts|starting|underway|effective)\b"
    r"|^\s*estimate:",
    re.I)
# Not executed cues on purpose: "filing", "filed", "notice", "already", "estimate".
# A plan headline can cite an SEC filing, a notice period or an earlier
# announcement and is still a plan (the VW bug again if these fell back to verified).


def text_announces_plan(text, window=900):
    """True when the opening `window` characters read as a plan, not an executed cut."""
    head = (text or "")[:window]
    if not head or _EXECUTED.search(head):
        return False
    return bool(_PLAN.search(head))
