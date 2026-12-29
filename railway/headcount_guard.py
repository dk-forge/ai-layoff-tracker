"""A headcount change, a petition or an old plan is not a new layoff (2026-12-28).

The 28 Dec 2026 accuracy check of 2026 news rows over 1,000 jobs found counted
rows that were not layoffs: Cisco 8,000 ("workforce down 8,000 over two
years"), Intel 7,300 ("workforce down 7,300 YoY"), Google 4,500 (employees who
signed a petition) and the Social Security Administration 7,000 (a plan from
early 2025, dated 2026). The row is HELD for review instead of counting; it is
never dropped, so a real cut that happens to share these words reaches a human.
Extended 29 Dec 2026 after a read of the largest bronze rows found five more of the same
family: Wells Fargo 10,000 ("workforce shrinks by over 10,000"), Rite Aid 24,500 (total
employees), Apple 5,000 (a shelved plan, "the job cuts are paused"), Rockstar 1,600 (staff who
voted to unionise, from an opinion column) and Disney 46,800 (an estimate built on a share that
only some managers were asked to find; see headcount_estimate.py).
Pure and text-based: no model, no network. A count is held only when EVERY
clause holding it reads as one of these shapes, and none says people were laid
off, so a real cut ("laid off 500, cutting headcount 10%") always gets through.
"""
import re

from buyout_guard import _clause_around, _number_alt

# Headcount reported as a state or a change over time, not as a decision.
_HEADCOUNT = (
    r"\b(?:workforce|headcount|head\s+count|employee\s+count|staff\s+numbers?)\b[^.;]{0,25}"
    r"\b(?:down|fell|falls|dropped|declined|shrank|shrunk|shrinks|shrinking|lower|decline|decrease)\b"
    r"|\b(?:down|fell|dropped|declined)\b[^.;]{0,12}\b(?:yoy|y/y|year[\s-]over[\s-]year|year[\s-]on[\s-]year"
    r"|from\s+\d[\d,.]*\s+(?:a\s+year|in\s+20\d\d))"
    r"|\b(?:fewer|less)\s+(?:employees|people|workers|staff)\s+than\b"
    r"|\b(?:reduced|cut|shrank|shrunk)\b[^.;]{0,30}\b(?:workforce|headcount)\b[^.;]{0,40}"
    r"\b(?:between|over\s+the\s+(?:past|last)|since|in\s+the\s+past|from\s+(?:\w+\s+)?20\d\d|two\s+years|year[\s-]over)\b"
    r"|\bdecline\s+of\b[^.;]{0,30}\b(?:from|vs\.?|compared)\b"
    r"|\bfrom\s+\d[\d,.]*\s+(?:a\s+year\s+(?:earlier|ago)|at\s+the\s+end\s+of|in\s+20\d\d)"
)
# People who signed, balloted or were polled about job cuts.
_PETITION = (
    r"\b(?:signed|signing|sign|backed|endorsed)\b[^.;]{0,30}\b(?:petition|open\s+letter|letter)\b"
    r"|\bpetition\b[^.;]{0,40}\b(?:signed|backed|endorsed)\b"
    r"|\bsignatures?\b|\bpetition(?:ed|s)?\b|人聯名|人联名|請願|请愿"
)
# "had planned / had announced" about a plan that predates the article.
_OLD_PLAN = r"\b(?:had|has)\s+(?:\w+\s+)?(?:planned|intended|proposed|announced)\b"
_REAL = (
    r"\blaid\s+off\b|\blay(?:s|ing)?\s+off\b|\blayoffs?\b|\bjob\s+cuts?\b|\bredundanc\w+\b"
    r"|\beliminat\w+\b|\bsacked\b|\bfired\b|\bdismiss\w*\b|\bWARN\b|\bplant\s+closure\b"
)
_DISMISSED = r"\b(?:laid\s+off|lays?\s+off|laying\s+off|fired|sacked|dismissed)\b"
# A plan the same text says is shelved, paused or called off is not a layoff that happened.
_PAUSED = (
    r"\b(?:shelved|paused|scrapped|called\s+off|put\s+on\s+hold)\b[^.;]{0,25}"
    r"\b(?:plans?|layoffs?|job\s+cuts?|cuts?|redundanc\w+)\b"
    r"|\b(?:plans?|layoffs?|job\s+cuts?|cuts?)\b[^.;]{0,20}"
    r"\b(?:are|were|is|was|been|remain|remains)\s+(?:paused|shelved|on\s+hold|scrapped|called\s+off)\b"
)
_TOTAL_STAFF_VERB = (
    r"\b(?:employs|employing|employed|(?:has|have|had)(?:\s+a\s+total\s+of)?|workforce\s+of|staff\s+of)"
    r"\s+(?:about\s+|around\s+|approximately\s+|roughly\s+|nearly\s+|some\s+|over\s+|more\s+than\s+)?"
)
_PEOPLE = r"\s+(?:people|employees|workers|staff|team\s+members)\b"
# Opinion and column pages say what their author thinks; they are not a record of a layoff.
_OPINION_PATH = re.compile(
    r"/(?:opinion|opinions|opinion-|opinion_|opinión|column|columns|columna|columnas|columnist|columnists|"
    r"editorial|editorials|op-ed|oped|commentary|perspectives?)(?:/|$|-)", re.I)
_YEAR = re.compile(r"\b(20[0-3]\d)\b")


def _article_year(article_date):
    m = _YEAR.search(str(article_date or ""))
    return int(m.group(1)) if m else None


def _clause(text, start, end):
    """The clause holding the count: cut at sentence ends first, then at conjunctions."""
    lo = max(0, start - 90)
    cut = [m.end() for m in re.finditer(r"[.!?]\s", text[lo:start])]
    lo = lo + cut[-1] if cut else lo
    tail = text[end:end + 90]
    m = re.search(r"[.!?]\s", tail)
    hi = end + (m.start() + 1 if m else len(tail))
    return _clause_around(text[lo:hi], start - lo, end - lo, width=90)


def count_is_not_a_cut(job_count, raw_text, article_date=None):
    """Return a short reason when every use of job_count is a non-layoff shape, else None."""
    if not job_count or not raw_text:
        return None
    text = re.sub(r"\s+", " ", str(raw_text))
    pattern = _number_alt(job_count)
    year = _article_year(article_date)
    reason = None
    seen = False
    for m in re.finditer(pattern, text):
        seen = True
        clause = _clause(text, m.start(), m.end())
        window = text[max(0, m.start() - 160):m.end() + 120]
        if re.search(_PETITION, clause, re.I) and not re.search(_DISMISSED, clause, re.I):
            reason = "petition: the count is the number of people who signed"
        elif re.search(_HEADCOUNT, clause, re.I) and not re.search(r"\b(?:laid\s+off|lays?\s+off|laying\s+off|fired|sacked)\b", clause, re.I):
            reason = "headcount change: the count is a change in total staff, not a layoff"
        elif re.search(_PAUSED, clause, re.I) and not re.search(_DISMISSED, clause, re.I):
            reason = "paused plan: the text says the cuts are shelved or on hold"
        elif (re.search(_TOTAL_STAFF_VERB + r"$", text[max(0, m.start() - 60):m.start()], re.I)
              and re.match(_PEOPLE, text[m.end():m.end() + 30], re.I)):
            reason = "total staff: the count is how many people the company employs, not how many were cut"
        elif year and re.search(_OLD_PLAN, clause, re.I):
            years = [int(y) for y in _YEAR.findall(window)]
            if years and all(y < year for y in years):
                reason = f"old plan: the text places this plan in {max(years)}, before the {year} article"
            else:
                return None
        else:
            return None
    return reason if seen else None


def source_is_opinion(url):
    """True when the source address is an opinion, column or editorial page (held for review)."""
    from urllib.parse import urlsplit
    try:
        path = urlsplit(str(url or "")).path
    except ValueError:
        return False
    return bool(_OPINION_PATH.search(path))
