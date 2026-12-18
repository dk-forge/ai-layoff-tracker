"""Furloughs, idled workers, hiring freezes and "no layoffs" are not job cuts (2026-12-12).

todo#3938 / #3941: ServiceNow 9,500 (row 188475) and ArcelorMittal Krivoi Rog
11,000 (row 188490) were stored as layoffs. The sources describe workers sent
home on partial pay, a hiring freeze or an employer promising NOT to cut. A
layoff removes the job; a furlough, an idling or a freeze keeps it (or never
created it), so the count describes no job loss.

Pure and text-based, like buyout_guard: a count is refused only when EVERY
clause holding it reads as idling/furlough/freeze/denial and NONE names a real
cut. A sentence that furloughs 300 and lays off 1,200 still counts the 1,200.
"""
import re

from buyout_guard import _number_alt

_IDLE = (r"\bfurlough\w*|\bsent\s+(?:them\s+|workers\s+|staff\s+|employees\s+)?home\b"
         r"|\bpartial(?:ly)?\s+(?:pay|paid|wages?)\b|\b(?:two[\s-]thirds|half|reduced)\s+(?:pay|salary|wages)\b"
         r"|\bidl(?:e|ed|es|ing)\b|\bdowntime\b|\bshort[\s-]time\s+work\w*|\bkurzarbeit\b"
         r"|\bunpaid\s+(?:leave|vacation)\b|\bhiring\s+freez\w+|\bfreez(?:e|es|ing)\s+(?:on\s+)?hiring\b"
         r"|\bfroze\s+hiring\b|\bavoid(?:s|ed|ing)?\s+(?:hiring|new\s+hires|layoffs?|job\s+cuts)\b"
         r"|\b(?:not|never|no)\s+(?:plan(?:s|ning)?\s+(?:to\s+)?)?(?:lay(?:ing)?\s*off|fir(?:e|ing)|cut(?:ting)?\s+jobs)\b"
         r"|\bwon[’']?t\s+(?:lay\s*off|fire|cut)\b|\bno\s+(?:plans\s+for\s+)?layoffs?\b|\bwithout\s+(?:any\s+)?layoffs?\b"
         r"|\bnot\s+(?:be\s+)?laid\s+off\b|\bunfilled\s+(?:roles|positions|vacanc\w+)\b"
         r"|\battrition\b|\bnot\s+(?:replac|fill)\w*\b|\bheadcount\s+(?:flat|freeze)\b"
         # Temporary-suspension schemes (todo#4115, Ford Spain ERTE): the job stays.
         r"|\berte\b|\bregulaci[oó]n\s+temporal\b|\btemporary\s+(?:work\s+)?(?:suspension|layoff)s?\b"
         r"|\bsuspensi[oó]n\s+temporal\b")
# A real cut, after phrases that DENY a cut have been removed (see _strip_denials).
_REAL = (r"\blay(?:s|ing)?\s*off\b|\blaid\s+off\b|\blayoffs?\b|\bjob\s+cuts?\b|\beliminat\w+\b"
         r"|\bredundan\w+\b|\bterminat\w+\b|\bdismiss\w*\b|\bcut(?:s|ting)?\s+[\d,.]+\s+(?:jobs|roles|positions|staff)\b"
         r"|\bworkforce\s+reductions?\b|\bplant\s+closures?\b|\bshut\s*down\b|\bclos(?:e|es|ed|ing|ure)s?\b"
         # The same words in the languages the tracker reads: a real dismissal
         # plan beside a temporary scheme must still count (review of ALT#872).
         r"|\bERE\b|\bextinci[oó]n\b|\bdespid\w+|\bdespido\w*|\blicenci\w+|\bPSE\b|\bsuppressions?\s+d[’']emplois?\b"
         r"|\bentlass\w+|\bstreich\w+|\bstellenabbau\b|\bkündigung\w*|\blicenziament\w+|\besuberi\b|\bdemiss\w+")
_DENIAL = (r"\b(?:will\s+not|won[’']?t|would\s+not|did\s+not|didn[’']?t|does\s+not|doesn[’']?t|not|no|never|"
           r"without|avoid\w*|rule[sd]?\s+out)\s+(?:plan\w*\s+)?(?:any\s+|further\s+|mass\s+)?"
           r"(?:to\s+)?(?:lay(?:s|ing)?\s*off|laid\s+off|layoffs?|job\s+cuts?|redundan\w+|dismiss\w*|fir(?:e|ing))\b")


_TEMPORARY = r"\btemporary\s+(?:work\s+)?(?:suspension|layoff|lay-off)s?\b"


def _strip_denials(clause):
    # A "temporary layoff" is the scheme, not a cut: strip it before looking for
    # a real cut, so a permanent one stated beside it still counts (Codex, ALT#872).
    return re.sub(_TEMPORARY, " ", re.sub(_DENIAL, " ", clause, flags=re.I), flags=re.I)


# A scheme name in the headline or lead with the count in a LATER sentence
# ("Nuevo ERTE en Ford...", then "afectara a los 4.200 trabajadores"): the count
# sentence alone names no scheme, so the per-sentence test misses it
# (Ford Spain row 189039, todo#4112 line 4115).
_SCHEME = (r"\berte\b|\bregulaci[oó]n\s+temporal\b|\bsuspensi[oó]n\s+temporal\b"
           r"|\bkurzarbeit\b|\btemporary\s+(?:work\s+)?suspension\b")


# Cut vocabulary beyond _REAL. If the COUNT's own sentence uses any of these the
# document-level scheme fallback must not apply (review of ALT#877).
_CUT_MORE = (r"\bshed\w*|\baxe[sd]?\b|\baxing\b|\bslash\w*|\breduc\w+|\bworkforce\b|\bheadcount\b"
             r"|\bplantilla\b|\bajuste\w*|\brecort\w+|\bcierre\w*|\bbajas?\b|\bprejubil\w+"
             r"|\bjob\s+losses\b|\blet\s+go\b|\bpart\s+ways\b|\bsupprim\w+|\bsuprim\w+|\bsuppress\w+|\bstellen\b"
             r"|\b(?:re)?restructur\w+|\b(?:re)?estructur\w+|\breestructur\w+|\beliminar\w*|\belimin\w+"
             r"|\btrim\w*|\bdownsiz\w+|\bscrap\w*|\bshrink\w*|\bshrunk\b|\bdrop\w*|\bsald\w+|\bsalir\w*")
# The count sentence must SAY the scheme covers people. Anything else keeps the count.
_COVERAGE = r"\bafect\w+|\baffect\w*|\bcover\w*|\bcubr\w+|\bapplies\b|\bapply\w*|\baplic\w+"
#: The scheme must be in the headline/lead, not buried in a later paragraph.
_SCHEME_WINDOW = 200


def clause_is_idle(clause):
    """True when one clause reads as idling or denial and names no real cut."""
    return bool(re.search(_IDLE, clause, re.I)) and not re.search(
        _REAL, _strip_denials(clause), re.I)


def _sentence_around(text, start, end):
    """The whole sentence holding text[start:end], the count itself kept in it."""
    left = max((text.rfind(c, 0, start) for c in ".!?\n"), default=-1)
    # A decimal or thousands separator is not a sentence end: only ". " is.
    while left >= 0 and text[left] == "." and not text[left + 1:left + 2].isspace():
        left = max((text.rfind(c, 0, left) for c in ".!?\n"), default=-1)
    m = re.search(r"[.!?](?=\s)|\n", text[end:])
    right = end + m.end() if m else len(text)
    return text[left + 1:right]


def count_is_idle(job_count, raw_text):
    """True when job_count appears only in sentences about idling, a freeze or a denial.

    Judged per SENTENCE with the count left in it, so "cut 1,200 jobs following
    a hiring freeze" is a real cut and an unrelated layoff sentence beside a
    furlough does not rescue the furlough count.
    """
    if not job_count or not raw_text:
        return False
    text = re.sub(r"[ \t]+", " ", str(raw_text))
    seen = False
    unproven = []
    for m in re.finditer(_number_alt(job_count), text):
        seen = True
        sentence = _sentence_around(text, m.start(), m.end())
        if not clause_is_idle(sentence):
            unproven.append(sentence)
    if not seen:
        return False
    if not unproven:
        return True
    # The count sentence named no scheme. It is still idle when the headline or
    # lead names a temporary scheme, no sentence holding the count uses cut
    # vocabulary, and the document states no real cut ANYWHERE in it.
    if not re.search(_SCHEME, text[:_SCHEME_WINDOW], re.I):
        return False
    if any(re.search(_CUT_MORE, x, re.I) or not re.search(_COVERAGE, x, re.I)
           for x in unproven):
        return False
    return not re.search(_REAL, _strip_denials(text), re.I)


def idle_rows(rows):
    """Stored rows whose own evidence excerpt reads as idling for the stored count.

    The excerpt is the model's verbatim receipt for the count, so a row whose
    receipt fails count_is_idle is exactly the shape of rows 188475 / 188490.
    """
    found = []
    for row in rows or []:
        try:
            jobs = int((row or {}).get("job_count") or 0)
        except (TypeError, ValueError):
            continue
        if jobs and count_is_idle(jobs, (row or {}).get("excerpt")):
            found.append(row)
    return found
