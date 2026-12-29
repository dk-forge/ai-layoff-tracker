"""Every figure in the digest names the window it covers, and where it counts.

WHAT WENT WRONG, AND WHY A REVIEW WOULD NOT HAVE CAUGHT IT.

The first live digest, August 16, 2026, printed a period total, then a
year-to-date total, then a country breakdown scoped to the PERIOD directly
underneath the YEAR figure. The arithmetic was right in every line. The email
was still wrong, because the country block stated no window of its own and
adjacency supplied one, and the block adjacent to it was the year. The owner
read it as a breakdown of 508,254 and asked whether the maths was broken.

Adjacency is the wrong mechanism, and not only in that one arrangement. It
fails when somebody quotes a line, forwards a fragment, or reads on a phone
narrow enough that the visual grouping stops being visible. So the property
these tests hold is:

    A LINE OF THIS EMAIL, LIFTED OUT ON ITS OWN, IS STILL TRUE AND STILL
    SAYS WHAT IT COVERS.

The second fault in the same section was fixed prose around variable data. The
country block always ended "so the list does not add up to the total above",
including on the send where it added up exactly. A caveat that is false
whenever the data is clean is worse than no caveat: it is only ever read by
the person who checked, and it tells them we did not.

WHAT IS ENFORCED HERE, AND WHAT IS NOT.

Enforced: every UNINDENTED line of the plain-text part that states a data
figure carries a four-digit year. Indented lines are table rows, and a row is
exempt only because the caption immediately above it is checked to carry one.

NOT enforced: the same rule per SENTENCE. Two sentences in the section state a
figure and take their window from the sentence beside them inside the same
short note, and forcing a date into every clause produced copy nobody would
read. That is a real gap, it is named here rather than papered over, and the
line is the unit a reader actually quotes or screenshots.

THE FOURTH DIMENSION, ADDED 2026-08-17 BECAUSE IT WAS MISSING FROM THE FIRST
THREE.

The redesign named four things a figure has to state: the timeframe, the tier
(verified or announced), the date basis, and the geography. Three of them
reached the headline. The delivered email of 2026-08-16 read:

    Documented job cuts
    13,658
    August 10-17, 2026, counted by the date the cuts take effect.

The owner's question was one word long: where. Nothing in that block answers
it. The country table further down said "counted where the jobs were rather
than where the employer is based", but that qualifier belonged to the table,
and a reader who lifts the 13,658 carries none of it.

Measured before the fix, on the live week: 13,658 documented job cuts, of which
8,989 sit on entries carrying a country and 4,669 do not. The composer sends
no `country` parameter, so alt_db_where applies no country clause at all. The
figure is worldwide, and it is worldwide in a way that includes entries whose
country we do not hold. Both halves of that go in the sentence, and the second
half is MEASURED per send rather than written down once: a window where every
verified cut carries a country must not claim otherwise.

The composers are PHP, so this drives them through
tests/fixtures/digest_compose_harness.php against fixture payloads whose tuple
shapes were copied from a live /aggregate response. Without php on PATH the
tests SKIP, which is not a pass.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
RAILWAY = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(RAILWAY, ".."))
SUBSCRIBE = os.path.join(ROOT, "wordpress-plugin", "ai-layoff-tracker",
                         "includes", "subscribe.php")
HARNESS = os.path.join(HERE, "fixtures", "digest_compose_harness.php")
PHP = shutil.which("php")

# A four-digit year is the scope token. Every window this email can describe
# is rendered with one, whether it is a range, a single day, or "2026 YTD".
YEAR = re.compile(r"\b(19|20)\d{2}\b")

# A data figure: a number wearing the unit it counts. This is deliberately
# narrower than "any digit". "3 of the 5 companies listed" is a fact about the
# list on screen, not a measurement, and demanding a date inside it would buy
# nothing a reader wants.
FIGURE = re.compile(
    r"\b\d[\d,]*\s+(job cuts|jobs|entries|companies|signals)\b", re.I)


def _tuple(label, all_jobs, verified_jobs):
    """The shape /aggregate returns for top_* rows, column order and all.

    [label, all_jobs, ai_jobs, display_label, verified_jobs, ai_verified_jobs]

    Copied rather than invented, because column [4] being the verified tier
    while the endpoint SORTS on column [1] is the bug this shape exists to
    keep catching.
    """
    return [label, all_jobs, 0, None, verified_jobs, 0]


def layoff_fixture(**over):
    data = {
        "from": "2026-08-09",
        "to": "2026-08-16",
        "compose": "layoff",
        "layoff": {
            "totals": {
                "jobs": 16726, "entries": 74,
                "announced_jobs": 3016, "announced_entries": 5,
                "ai_verified_jobs": 0, "ai_verified_entries": 0,
                "companies": 71,
            },
            "leaders": [
                # NO PLACE AT ALL, which is the live shape of a news-path row:
                # around a third of documented job cuts sit on entries with no
                # country recorded. The row says so rather than showing a gap.
                {"company_name": "Applied Aerospace", "job_count": 4320,
                 "layoff_date": "2026-08-12", "ai_explicit": False,
                 "location": "", "state": "", "country": "",
                 "permalink": "https://asktherecruiter.com/blog/layoff/applied-2026-08-12/",
                 "announced": False},
                # ANNOUNCED, and the second biggest cut of the week. This is
                # the live shape of 2026-08-17 and the reason the tier had to
                # reach the row: 2,500 of these is not inside the verified
                # headline the table sits under.
                # THE THREE PLACE COLUMNS AS /aggregate REALLY RETURNS THEM.
                # `location` on a WARN row is the postal code and nothing else,
                # which is what the delivered digest printed: "(CA, takes
                # effect 11 Aug 2026)". `state` and `country` were in the
                # payload the whole time.
                {"company_name": "Paramount Skydance", "job_count": 2500,
                 "layoff_date": "2026-08-11", "ai_explicit": True,
                 "location": "CA", "state": "CA", "country": "United States",
                 "permalink": "", "announced": True},
            ],
            # United States is NOT first by the verified column, on purpose.
            "top_countries": [
                _tuple("Multiple countries", 2501, 1),
                _tuple("United States", 7862, 7862),
                _tuple("Brazil", 476, 476),
            ],
            # The live composition of 2026-08-17, which is the point: an AI
            # layoff tracker whose week is aerospace, food and retail, with
            # Technology ninth. Deliberately NOT in verified order, because
            # the endpoint sorts on the announced-inclusive column.
            "top_industries": [
                _tuple("Media & Entertainment", 2746, 75),
                _tuple("Aerospace & Defense", 4320, 4320),
                _tuple("Food & Hospitality", 2600, 2474),
                _tuple("Retail & E-commerce", 1900, 1864),
                _tuple("Logistics & Transport", 1000, 995),
                _tuple("Healthcare & Pharma", 900, 866),
                _tuple("Manufacturing", 900, 843),
                _tuple("Energy", 500, 476),
                _tuple("Finance & Insurance", 400, 310),
                _tuple("Technology", 300, 247),
                _tuple("Education", 200, 173),
            ],
            "source_types": [
                _tuple("warn", 6060, 6060),
                _tuple("8K", 4940, 4940),
                _tuple("news", 5726, 2710),
            ],
        },
        "ytd": {
            "totals": {"jobs": 971602, "announced_jobs": 463348,
                       "ai_verified_jobs": 42253},
            # The year window has its own country split, so its own headline
            # gets its own measured geography clause. Sharing the period's
            # would be the adjacency fault again, one dimension over.
            "top_countries": [
                _tuple("United States", 402000, 300000),
                _tuple("Multiple countries", 60000, 40000),
            ],
        },
    }
    data.update(over)
    return data


def talent_fixture(**over):
    """The talent section's shape. The harness routes /talent/ requests by
    `since`, so ONE fixture answers both the aggregate and the query call:
    they read different keys off it."""
    data = {
        "from": "2026-08-09",
        "to": "2026-08-16",
        "compose": "talent",
        "talent": {
            "total": 1332, "companies": 1281, "verified": 568,
            "countries": 84,
            # Deliberately in the order the endpoint returns, which is
            # materiality then RECENCY, and deliberately the wrong order for a
            # reader: the 2,200-job signal is third and an unreadable headline
            # is second. That is the live shape of the week to 2026-08-16.
            "rows": [
                {"company": "Concentrix", "headline": "rolls out matched PERA",
                 "published_date": "2026-08-16", "headcount": None},
                # Latin letters are a quarter of this, and "True Customer Day"
                # is why a "contains any Latin" test was not enough.
                {"company": "\u0e17\u0e23\u0e39",
                 "headline": "\u0e17\u0e23\u0e39\u0e2a\u0e48\u0e07\u0e1e\u0e25\u0e31\u0e07"
                             "\u0e1e\u0e19\u0e31\u0e01\u0e07\u0e32\u0e19 "
                             "\u0e04\u0e34\u0e01\u0e2d\u0e2d\u0e1f True Customer Day 2026",
                 "published_date": "2026-08-15", "headcount": 2000},
                {"company": "Sanad Service Centres",
                 "headline": "create more than 2,200 jobs",
                 "published_date": "2026-08-14", "headcount": 2200},
                {"company": "Sudamericana de Lácteos",
                 "headline": "vuelve a abrir sus puertas tras seis meses",
                 "published_date": "2026-08-13", "headcount": 80},
                {"company": "Northwind", "headline": "opens a Dublin hub",
                 "published_date": ""},
            ],
        },
        "talent_ytd": {"total": 41880, "companies": 20114, "verified": 9902,
                       "countries": 141},
    }
    data.update(over)
    return data


def compose(fixture):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
        json.dump(fixture, handle)
        path = handle.name
    try:
        run = subprocess.run([PHP, HARNESS, SUBSCRIBE, path],
                             capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    if run.returncode != 0:
        raise AssertionError(f"the harness failed: {run.stderr[:2000]}")
    return json.loads(run.stdout)


# A headline figure: the three-line stat block the sections open and close
# with, in either body part. In HTML it is marked; in text it is the lede
# shape, a count wearing its noun at the start of the line.
SCOPE_P = re.compile(r"<p data-alt=\"scope\">(.*?)</p>", re.S)
LEDE = re.compile(r"^[\d,]+ (?:documented job cuts|new hiring signals"
                  r"|hiring signals), (.*)$")

# The word that answers "where". One token, checked in both parts, so a
# rewrite that drops it from one of them fails rather than half-ships.
GEO = "worldwide"


@unittest.skipIf(PHP is None, "php is not on PATH, so the composers could not "
                              "be run. UNKNOWN, not a pass.")
class NoHeadlineFigureLeavesItsGeographyToBeInferred(unittest.TestCase):
    """The defect the owner found by reading the delivered email: the headline
    stated its window, its tier and its date basis, and not where on earth it
    counted. "Where? USA or world or what" is the whole bug report.

    HOW THE ANSWER CHANGED ON 2026-08-19, AND WHY THESE ASSERTIONS MOVED WITH
    IT. The first answer was a clause on every headline scope sentence:
    "worldwide including entries with no country recorded". It was correct and
    it was in three places in three phrasings, and the owner read the next
    delivered send and called that heavy. It was also answering the wrong
    question: he did not want to know that the figure was worldwide, he wanted
    the United States figure, and he has since said so outright ("Lets do both
    as we need both showing").

    So there are TWO headline figures now, each carrying its geography as its
    own label, over one shared scope sentence that states the tier, the window
    and both bases once. The property these tests hold is unchanged in
    substance and stronger in form:

      NO HEADLINE FIGURE LEAVES ITS GEOGRAPHY TO BE INFERRED, AND THE SHARE WE
      CANNOT PLACE IS STATED EXACTLY ONCE.
    """

    def _pair_labels(self, section):
        """The geography label on each headline cell, from BOTH parts."""
        html = [re.sub(r"<[^>]+>", "", m) for m in
                re.findall(r'<p data-alt="kicker">(.*?)</p>', section["html"], re.S)]
        text = [l.strip().split(":")[0] for l in section["text"].splitlines()
                if l.startswith("  ") and ":" in l
                and l.strip().split(":")[0] in ("United States", "Worldwide")]
        self.assertTrue(html, "the section emitted no headline label at all")
        return html, text

    def test_the_layoff_headlines_say_where_they_count(self):
        html, text = self._pair_labels(compose(layoff_fixture()))
        for part in (html, text):
            self.assertIn("United States", part,
                          "the United States is the stated first priority and "
                          "is not a headline figure of its own")
            self.assertIn("Worldwide", part,
                          "the worldwide figure is not labelled as worldwide")

    def test_the_headline_scope_states_both_bases_once(self):
        """One sentence, under both cells, naming the tier, the window, the
        geography basis and the date basis. Two figures printed side by side
        are read as comparable, so the sentence that says they are has to be
        one sentence covering both rather than two that could drift."""
        section = compose(layoff_fixture())
        # Owner feedback 2026-10-12: the sentence moved into the one footnote.
        both = [l for l in section["text"].splitlines() if l.startswith("Both figures are")]
        scopes = both
        self.assertEqual(len(both), 1, f"expected exactly one: {scopes!r}")
        line = both[0]
        self.assertIn("documented job cuts", line)
        self.assertIn("2026", line)
        self.assertIn("counted where the jobs were", line)
        self.assertIn("date the cuts take effect", line)

    def test_the_talent_headlines_say_where_they_count(self):
        """The talent composer is UNTOUCHED by the edition rebuild and still
        uses alt_digest_geo_scope, so it keeps the original assertion."""
        section = compose(talent_fixture())
        scopes = [re.sub(r"<[^>]+>", "", m) for m in SCOPE_P.findall(section["html"])]
        self.assertTrue(scopes, "the section emitted no scope line at all")
        for scope in scopes:
            self.assertIn(GEO, scope,
                          f"this headline figure states its window and its "
                          f"date basis and never says where on earth it "
                          f"counts: {scope!r}")

    def test_the_ai_figure_says_where_it_counts(self):
        """It is the one figure this tracker is named after, and it is a line
        somebody quotes on its own more often than any other. It is now a
        headline pair of its own, for the same reason the job-cut figure is:
        the United States AI number and the worldwide one are different
        questions and the owner asked for both."""
        section = compose(layoff_fixture())
        text = section["text"]
        block = text.split("AI-attributed cuts\n")[1]
        # THE SIGNATURE LINE, not a headline pair. Half the complete weeks of
        # 2026 recorded zero (docs/EDITORIAL-STANDARD.md 5.1), so a series that
        # is mostly zero may not carry a headline and may not carry a delta. It
        # is reported cumulatively with the period's own value beside it, in
        # the same shape every edition.
        self.assertRegex(block.splitlines()[0],
                         r"^0 this (week|period|day)|^0 today")
        self.assertIn("in 2026 so far", block.splitlines()[0],
                      "a zero was printed without the cumulative figure that "
                      "shows the metric is normally non-zero")

        fixture = layoff_fixture()
        fixture["layoff"]["totals"]["ai_verified_jobs"] = 900
        fixture["layoff"]["totals"]["ai_verified_entries"] = 3
        block = compose(fixture)["text"].split("AI-attributed cuts\n")[1]
        self.assertTrue(block.startswith("900 "), block.splitlines()[0])

    def test_a_zero_is_never_printed_without_the_line_that_says_we_looked(self):
        """ABSENCE OF EVIDENCE IS NOT EVIDENCE OF ABSENCE, and on a tracker a
        bare zero is indistinguishable from a broken scraper. The rule in the
        science-writing literature is that a null is only a finding if the
        instrument could have detected the thing, so the zero ships with the
        count of entries actually read."""
        text = compose(layoff_fixture())["text"]
        block = text.split("AI-attributed cuts\n")[1]
        power = [l for l in block.splitlines() if l.startswith("We reviewed ")]
        self.assertTrue(power, "a zero went out with no detection-power line")
        self.assertRegex(power[0], r"We reviewed [\d,]+ entr(y|ies) dated ")
        self.assertIn("No employer explicitly named AI", power[0])
        # AND ITS BASE RATE, in the same paragraph, because a zero week is the
        # MODAL week and printing it without that reads as news.
        self.assertIn("recorded none", power[0])
        self.assertIn("rare and arrives in bursts", power[0])

    def test_the_unplaced_share_is_stated_once_and_only_once(self):
        """THE OWNER'S COMPLAINT, MADE INTO AN ASSERTION. The share we cannot
        place is a third of the headline and it must stay visible. It was
        visible three times, in three phrasings, and that is what made the
        email read as heavy. Once, well, next to the figures it qualifies."""
        text = compose(layoff_fixture())["text"]
        period = text.split("\n2026 YTD")[0]
        said = [l for l in period.splitlines() if "no country recorded" in l
                and not l.startswith("  ")]
        self.assertEqual(len(said), 1,
                         f"the unplaced share is stated {len(said)} times in "
                         f"the period block: {said!r}")
        self.assertRegex(said[0], r"^[\d,]+ of the [\d,]+ documented job cuts sits? on")
        self.assertNotIn("worldwide including entries with no country recorded",
                         text, "the heavy clause is back")

    def test_a_window_where_every_cut_is_placed_claims_nothing_more(self):
        """Fixed prose around variable data, one dimension over. If the
        countries account for the whole headline, the caveat is false."""
        fixture = layoff_fixture()
        verified = (fixture["layoff"]["totals"]["jobs"]
                    - fixture["layoff"]["totals"]["announced_jobs"])
        fixture["layoff"]["top_countries"] = [
            _tuple("United States", verified, verified)]
        section = compose(fixture)
        period = section["text"].split("\n2026 YTD")[0]
        self.assertNotIn("sit on entries with no country recorded", period,
                         "every verified cut in this window carries a "
                         "country and the email still told the reader some "
                         "of them do not")
        self.assertIn("Every documented cut in this window carries a country",
                      period)
        self.assertNotIn("No country recorded", period,
                         "a residual row with nothing in it was printed")


@unittest.skipIf(PHP is None, "php is not on PATH, so the composers could not "
                              "be run. UNKNOWN, not a pass.")
class EveryFigureNamesItsWindow(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.section = compose(layoff_fixture())
        cls.text = cls.section["text"]
        cls.html = cls.section["html"]

    def test_no_unindented_figure_line_leaves_its_window_to_be_inferred(self):
        offenders = []
        for line in self.text.splitlines():
            if not line.strip() or line[:1].isspace():
                continue
            if FIGURE.search(line) and not YEAR.search(line):
                offenders.append(line)
        self.assertEqual(offenders, [],
                         "these lines state a figure and no window, so their "
                         "meaning comes from whatever happens to sit above "
                         "them:\n" + "\n".join(offenders))

    def test_every_indented_row_sits_under_a_caption_that_names_the_window(self):
        """A table row is the one exempt shape, and this is what it is exempt
        BECAUSE of. If the caption ever loses its date the rows lose theirs."""
        lines = self.text.splitlines()
        caption = None
        for index, line in enumerate(lines):
            if not line.strip():
                continue
            if not line[:1].isspace():
                caption = line
                continue
            if not FIGURE.search(line):
                continue
            self.assertIsNotNone(caption, f"row {line!r} has nothing above it")
            self.assertRegex(caption, YEAR,
                             f"the row {line.strip()!r} is scoped only by the "
                             f"caption {caption.strip()!r}, which names no window")

    def test_the_period_and_the_year_are_never_two_bare_totals(self):
        """The exact confusion the owner hit: a period figure and a year
        figure with nothing between them saying which is which."""
        self.assertIn("August 9-16", self.text)
        self.assertIn("January 1 - August 16, 2026", self.text)

    def test_the_year_to_date_block_comes_last(self):
        """It used to sit above a period-scoped country list. Every figure
        names itself now, so this is belt and braces, but the belt is cheap."""
        self.assertLess(self.text.index("Where the jobs were"),
                        self.text.index("2026 YTD"))
        self.assertLess(self.text.index("Which industries"),
                        self.text.index("2026 YTD"))

    def test_the_basis_and_the_tier_travel_with_the_headline(self):
        lede = self.text.splitlines()[1]
        self.assertIn("documented job cuts", lede)
        self.assertIn("August 9-16", lede)
        # Owner feedback 2026-10-12: the date basis is stated ONCE, in the footnote.
        self.assertEqual(self.text.count("by the date the cuts take effect."), 2)  # footnote + YTD scope

    def test_the_geography_basis_is_attached_to_the_geography_block(self):
        block = self.text.split("Where the jobs were")[1]
        caption = block.strip().splitlines()[0]
        self.assertIn("where the jobs were rather than", caption)
        self.assertRegex(caption, YEAR)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class NoFixedProseAroundVariableData(unittest.TestCase):
    """A caveat is printed when it is true and not when it is not, and when it
    is true it says by how much."""

    def test_a_list_that_reconciles_exactly_carries_no_caveat(self):
        """The send that started this: the countries added up, and the email
        said they did not."""
        fixture = layoff_fixture()
        # One country, holding every documented job cut in the window.
        verified = (fixture["layoff"]["totals"]["jobs"]
                    - fixture["layoff"]["totals"]["announced_jobs"])
        fixture["layoff"]["top_countries"] = [
            _tuple("United States", verified, verified)]
        text = compose(fixture)["text"]
        # This block only. The industry list in the same fixture genuinely
        # falls short, and it SHOULD still carry its shortfall.
        block = text.split("Where the jobs were")[1].split("\nWhich industries")[0]
        self.assertIn("United States", block)
        self.assertNotIn("These lines cover", block,
                         "the list reconciles exactly and the email still "
                         "told the reader it does not")
        self.assertNotIn("does not add up", text)
        self.assertIn("These lines cover", text,
                      "the industry list falls short in this fixture, so the "
                      "shortfall must still be stated somewhere")

    def test_a_list_that_falls_short_says_by_exactly_how_much(self):
        """THE COUNTRY BLOCK NO LONGER FALLS SHORT, BY CONSTRUCTION, so this
        moved to the industry block, which still can and still does.

        The geography block became a regional grouping on 2026-08-19, and it
        carries the two lines that are not regions: the "Multiple countries"
        bucket, and an explicit "No country recorded" residual. The OECD's
        development statistics do the same thing for the same reason, so the
        components sum to the total. The column therefore adds up to the
        worldwide headline exactly, every week, and the reconciliation note
        computes that and correctly says nothing.

        The note itself is unchanged and is still computed rather than
        asserted: if a future change ever breaks the property, the country
        block starts printing a shortfall instead of lying about one.
        """
        text = compose(layoff_fixture())["text"]
        country = text.split("Where the jobs were")[1].split("Which industries")[0]
        self.assertIn("No country recorded 5,371", country)
        self.assertNotIn("These lines cover", country,
                         "the regional column is supposed to sum to the "
                         "worldwide headline exactly")
        # THE SHORTFALL NOTE MOVED TO "Data notes". An editorial review found
        # the edition read like a methodology note because the build-detail
        # residuals were interleaved between the tables; they are now collected
        # once, together, before the methodology. The note itself is unchanged
        # and still computed from the WHOLE block rather than the printed slice,
        # so its arithmetic is identical: it is asserted here in its new home.
        notes = text.split("\nData notes\n")[1].split("\nAbout this snapshot")[0]
        # Top FIVE industries since 2026-10-06 (redesign stage 2), so the
        # printed lines cover more and less sits below.
        self.assertIn("These lines cover 10,519 of the 13,710 documented job cuts",
                      notes)
        self.assertIn("2,124 more sit below the lines shown", notes)
        self.assertIn("1,067 are on entries with no industry recorded", notes)
        # AND IT IS NO LONGER WEDGED BETWEEN THE INDUSTRY LINE AND THE YEAR.
        industry = text.split("Which industries")[1].split("2026 YTD")[0]
        self.assertNotIn("These lines cover", industry)

    def test_the_ranked_lists_are_sorted_by_the_column_they_print(self):
        """The endpoint sorts on the announced-inclusive column and this block
        prints the verified one, so the rows have to be re-sorted. Otherwise a
        list titled "the largest" is not ordered by the number beside it."""
        text = compose(layoff_fixture())["text"]
        # THE SHAPE IS A SERIES AND THE PROPERTY IS UNCHANGED. The block was a
        # table of indented rows and is now one line of "label figure" items
        # separated by middle dots, so the row parser became an item parser.
        # What is asserted is the same thing: the list is ordered by the number
        # printed beside each label, not by the endpoint's own column.
        block = text.split("Which industries")[1].split("2026 YTD")[0]
        line = [l for l in block.splitlines() if "\u00b7" in l][0]
        items = [i.strip() for i in line.split(": ", 1)[1].split("\u00b7")]
        self.assertTrue(items[0].startswith("Aerospace & Defense"),
                        "the industry list is still in the endpoint's order, "
                        "which is a different tier than the one printed")
        values = [int(re.search(r"([\d,]+)\.?$", i).group(1).replace(",", ""))
                  for i in items]
        self.assertEqual(values, sorted(values, reverse=True))

    def test_the_verified_column_is_what_the_series_prints(self):
        """This was "1 job is not 1 jobs", and the singular it guarded is gone
        with the per-item unit: the caption names "documented job cuts" once and
        the items are bare formatted numbers, so no item can disagree with a
        noun. The half of that test that still bites is the tier: the endpoint
        returns 2,501 on the announced-inclusive column for this row and 1 on
        the verified one, and this block prints the verified one."""
        text = compose(layoff_fixture())["text"]
        self.assertIn("Multiple countries, no split given 1 ", text)

    def test_a_measured_zero_on_the_ai_figure_is_stated_not_hidden(self):
        """On an AI tracker "none this week" is the answer a reader came for,
        and a silent omission leaves them unable to tell it from "not
        checked". This is not the zero-filling the repo bans: the query
        succeeded and the number is real."""
        text = compose(layoff_fixture())["text"]
        # IT IS A HEADLINE PAIR NOW, not a sentence in the middle of the
        # section. The zero was set as a negative, in grey, below three
        # qualifiers, on a product named for the metric; the owner read the
        # delivered send and said so. The word is "None" rather than "0"
        # because it answers a question rather than measuring a quantity.
        block = text.split("AI-attributed cuts\n")[1]
        self.assertTrue(block.startswith("0 "), block.splitlines()[0])
        # And it says so in the lead, which is the two lines a reader is
        # allowed to stop after. "Explicitly named", never "AI caused no
        # layoffs": a null has two possible causes and this instrument's
        # precision is currently UNKNOWN pending human review.
        self.assertIn("No employer explicitly named AI as a reason.", text)

    def test_a_real_ai_figure_replaces_that_sentence(self):
        fixture = layoff_fixture()
        fixture["layoff"]["totals"]["ai_verified_jobs"] = 900
        fixture["layoff"]["totals"]["ai_verified_entries"] = 3
        text = compose(fixture)["text"]
        block = text.split("AI-attributed cuts\n")[1]
        self.assertTrue(block.startswith("900 "), block.splitlines()[0])
        self.assertIn("Employers explicitly named AI on 900 of the worldwide total.",
                      text)
        self.assertNotIn("No employer explicitly named AI as a reason on any",
                         text)

    def test_the_entry_page_claim_counts_the_rows_that_actually_link(self):
        """One of the two fixture leaders has no permalink, because a WARN row
        bulk-imported without a post does not get one."""
        text = compose(layoff_fixture())["text"]
        # SINGULAR, since exactly one of the two links. The delivered digest
        # of 2026-08-18 read "1 of the 5 companies listed ... link to an entry
        # page" and the owner named it: a count driving a plural verb is the
        # cheapest way for a citable product to read as machine output.
        self.assertIn("1 of the 2 companies listed between August 9 and 16, "
                      "2026 links to an entry page", text)

    def test_a_us_state_code_is_expanded_and_the_country_named(self):
        """WHAT THE OWNER READ: "RNDC of Kentucky, LLC (KY, takes effect 17 Aug
        2026)". The row printed `location`, which for a WARN notice is the
        two-letter postal code, so the biggest-cuts table said "KY" while the
        country table below it said "United States". One email, one place, two
        vocabularies, one of them readable only to an American.

        The code is expanded through api.php's alt_us_state_names(), the same
        single definition the state pages take their slugs from.
        """
        text = compose(layoff_fixture())["text"]
        self.assertIn("(California, United States, takes effect August 11, 2026",
                      text)
        self.assertNotIn("(CA,", text)

    def test_the_multiple_countries_bucket_is_not_printed_as_a_country(self):
        """"California, Multiple countries" is not a place anybody lives. The
        bucket is the stored value for a global cut with no per-country split,
        and it already has its own line in the country table below."""
        fixture = layoff_fixture()
        fixture["layoff"]["leaders"][1]["country"] = "Multiple countries"
        text = compose(fixture)["text"]
        self.assertIn("(California, plus other countries, takes effect", text)
        self.assertNotIn("California, Multiple countries", text)

    def test_the_bucket_alone_is_spoken_as_the_table_speaks_it(self):
        fixture = layoff_fixture()
        fixture["layoff"]["leaders"][1]["state"] = ""
        fixture["layoff"]["leaders"][1]["location"] = ""
        fixture["layoff"]["leaders"][1]["country"] = "Multiple countries"
        self.assertIn("(Multiple countries, no split given, takes effect",
                      compose(fixture)["text"])

    def test_a_row_with_no_place_says_so_rather_than_showing_a_gap(self):
        """Honest absence. A silent row let a reader assume the place was
        obvious, on a tracker whose own headline says a third of the jobs sit
        on entries with no country recorded."""
        text = compose(layoff_fixture())["text"]
        self.assertIn("Applied Aerospace (location not recorded, takes effect "
                      "August 12, 2026)", text)

    def test_the_email_uses_one_date_format_and_only_one(self):
        """"18 Aug 2026" in a row, two lines under a caption reading "9 to 16
        August 2026", was two spellings of the same month in one message.
        alt_digest_short_date is gone and every date comes from
        alt_digest_date_range."""
        text = compose(layoff_fixture())["text"]
        for short in (" Aug ", " Sep ", " Jan ", " Dec "):
            self.assertNotIn(short, text,
                             "an abbreviated month means a second date format "
                             "is back in the email")

    def test_the_company_is_the_link_and_the_qualifiers_are_not(self):
        """Link text should say where the link goes. The whole label used to be
        the anchor, so a phone showed three underlined lines of blue and a
        screen reader read the parenthesis as the destination's name."""
        html = compose(layoff_fixture())["html"]
        anchor = html.split('layoff/applied-2026-08-12/')[1]
        self.assertIn("Applied Aerospace</a>", anchor)
        self.assertNotIn("location not recorded</a>", anchor)

    def test_a_window_it_cannot_date_composes_nothing_at_all(self):
        """A section that cannot say what it covers does not go out."""
        fixture = layoff_fixture(**{"from": "not-a-date"})
        # The harness also reports the requests the composer made, so this
        # asserts the verdict rather than the whole envelope.
        self.assertTrue(compose(fixture).get("null"))


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheVerifiedTierIsNeverMixed(unittest.TestCase):
    """The site publishes that verified and announced are never mixed. The
    country block read the announced-inclusive column and printed it under a
    verified headline, which on the live week of 2026-08-16 was the difference
    between 2,501 and 1 on a single line."""

    def test_the_country_list_reads_the_verified_column(self):
        text = compose(layoff_fixture())["text"]
        self.assertIn("Multiple countries, no split given 1 ", text)
        self.assertNotIn("2,501", text,
                         "the block is printing the announced-inclusive tier "
                         "under a verified headline")

    def test_the_headline_is_the_verified_tier_and_says_so(self):
        text = compose(layoff_fixture())["text"]
        self.assertIn("13,710 documented job cuts", text)
        self.assertNotIn("16,726 verified", text)

    def test_the_announced_tier_is_stated_rather_than_dropped(self):
        text = compose(layoff_fixture())["text"]
        self.assertIn("16,726 job cuts across 71 companies", text)
        self.assertIn("Announced cuts are plans companies have stated", text)

    def test_a_window_with_no_announced_rows_says_so_in_words(self):
        fixture = layoff_fixture()
        fixture["layoff"]["totals"]["announced_jobs"] = 0
        fixture["layoff"]["totals"]["announced_entries"] = 0
        text = compose(fixture)["text"]
        self.assertIn("The window holds no announced estimates.", text)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheMarkupSaysWhatALineIsAndNotHowItLooks(unittest.TestCase):
    """digest_layout.py owns the design. The composer owns the meaning. A size
    or a colour chosen here is a second place the design can drift."""

    def test_the_composer_picks_no_font_size_and_no_colour(self):
        html = compose(layoff_fixture())["html"]
        for banned in ("font-size", "color:", "font-weight", "padding-left"):
            self.assertNotIn(banned, html,
                             f"the composer chose {banned}, which belongs in "
                             f"digest_layout.py and nowhere else")

    def test_the_variants_it_uses_all_exist_in_the_layout(self):
        sys.path.insert(0, RAILWAY)
        import digest_layout as layout
        html = compose(layoff_fixture())["html"]
        for tag, variant in re.findall(
                r"<(\w+)[^>]*data-alt=\"([^\"]+)\"", html):
            self.assertIn((tag, variant), layout.VARIANT_STYLES,
                          f"the composer marks a line {variant!r} and the "
                          f"layout has no style for it, so it silently falls "
                          f"back to the plain tag")


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class AFigureCarriesItsOwnSourcing(unittest.TestCase):
    """A figure that cannot be traced is not a citable figure, and citability
    is what this product is for.

    The provenance sentence existed before this and was in the wrong place:
    at the FOOT of the section, three tables below the headline it explains.
    A reader who screenshots the headline, quotes it, or stops after the
    first screen took the number and left its sourcing behind. That is the
    same adjacency failure the window rules above fix, on the dimension the
    whole product is differentiated by.

    The convention is not ours. ProPublica's news-apps guide asks for sources
    beneath the display of data rather than in a credits block at the bottom;
    Datawrapper asks for the source name and its URL together.
    """

    def test_the_sourcing_sits_under_the_headline_and_not_at_the_foot(self):
        """THE ADJACENCY THIS HOLDS, AND WHAT CHANGED ABOUT IT.

        The provenance sentence used to sit at the FOOT of the section, three
        tables below the figure it explains, so a reader who screenshotted the
        headline or stopped after the first screen took the number and left its
        sourcing behind. It was moved directly under the figure.

        The edition rebuild put an editorial spine above that figure: a
        dateline, a lead and a why-it-matters line. So "the line immediately
        after the heading" is no longer the property; the property is that the
        sourcing sits with the HEADLINE FIGURES, above every ranked table, and
        that nothing between it and them is a table. It also now does double
        duty as the detection-power evidence for the AI block directly below
        it, which is why it comes before that block and not after.
        """
        text = compose(layoff_fixture())["text"]
        lines = text.splitlines()
        src = [i for i, l in enumerate(lines)
               if l.startswith("Where these came from")]
        self.assertEqual(len(src), 1, f"expected one sourcing line: {lines!r}")
        at = src[0]

        pair = [i for i, l in enumerate(lines) if l.startswith("  Worldwide:")]
        self.assertTrue(pair and pair[0] < at,
                        "the sourcing does not sit under the headline figures")

        for heading in ("Biggest cuts", "Where the jobs were",
                        "Which industries", "Cite this"):
            self.assertGreater(lines.index(heading), at,
                               f"{heading} sits above the sourcing, so the "
                               f"sourcing is back at the foot of the section")

        # IT SITS BELOW THE AI BLOCK NOW, and that is deliberate. The owner
        # set the edition's hierarchy: number, AI attribution, source quality,
        # then the tables. The AI block no longer leans on this line for its
        # detection-power evidence, because it carries its own reviewed-entry
        # count, so the two are independent and the order is his.
        ai = lines.index("AI-attributed cuts")
        self.assertLess(ai, at, "source quality must follow AI attribution")
        self.assertEqual(lines[at - 1], "Source quality",
                         "the source split lost its own heading")

    def test_the_sourcing_names_its_window_and_its_tier(self):
        """It is now a headline-level line, so it stands alone like one."""
        line = [l for l in compose(layoff_fixture())["text"].splitlines()
                if l.startswith("Where these came from")][0]
        self.assertIn("August 9-16", line)
        self.assertIn("documented only", line)
        self.assertNotIn("above", line,
                         "the shortfall clause still points at a figure that "
                         "is no longer above this line")

    def test_it_reads_the_verified_column_the_headline_counts(self):
        line = [l for l in compose(layoff_fixture())["text"].splitlines()
                if l.startswith("Where these came from")][0]
        self.assertIn("2,710 from named news reports", line)
        self.assertNotIn("5,726", line,
                         "the source split is printing the announced-inclusive "
                         "tier under a verified headline")

    def test_the_layout_owns_the_look_of_the_new_line(self):
        html = compose(layoff_fixture())["html"]
        self.assertIn('data-alt="source"', html)
        sys.path.insert(0, RAILWAY)
        import digest_layout as layout
        self.assertIn(("p", "source"), layout.VARIANT_STYLES)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheEmailCanBeCited(unittest.TestCase):
    """This email is the one surface where the number and its source are
    already separated by the time anybody quotes it.

    Every page we publish is live: a reader who quotes it can re-read it.
    This is a SNAPSHOT. The figures were read once and never move again while
    the database behind them keeps moving. Chicago asks for an access date
    when a source carries no revision date and prefers a last-modified stamp
    where one exists; APA 7 asks for a retrieval date when a source "is
    designed to change over time"; FORCE11 asks for enough specificity to
    identify the exact timeslice. So the block carries all three: the window,
    the read date, and the last-modified stamp.
    """

    @classmethod
    def setUpClass(cls):
        fixture = layoff_fixture()
        fixture["last_updated_label"] = "Aug 17, 2026 · 6:04 AM EDT"
        cls.text = compose(fixture)["text"]
        cls.html = compose(fixture)["html"]

    def test_the_citation_names_the_tracker_the_window_and_a_read_date(self):
        line = [l for l in self.text.splitlines()
                if l.startswith("AI Layoff Tracker, AskTheRecruiter.com")][0]
        self.assertIn("Figures for August 9-16, 2026", line)
        # The read date is TODAY, not the window's end: `to` is the last day
        # the figures COVER and this is the day they were pulled. Asserted by
        # shape plus the current UTC year rather than against a computed date,
        # because a run that straddles midnight UTC should not go red for it.
        # The access date now carries a CLOCK. Ingest finishes near 22:00 UTC
        # and the send runs at 6:00 AM Eastern (10:00 UTC under EDT, 11:00
        # under EST), so the figures are about twelve hours old when they
        # land, and a bare date implied otherwise.
        year = datetime.datetime.now(datetime.timezone.utc).year
        self.assertRegex(
            line, rf"accessed [A-Z][a-z]+ \d{{1,2}}, {year} at \d\d:\d\d UTC\.")
        self.assertNotIn("accessed August 16", line,
                         "the read date is the window's end, so it claims the "
                         "figures were read before the period closed")

    def test_the_citation_url_is_pasteable_text_and_not_a_link(self):
        """Two rules meet here and both are load-bearing.

        It cannot be the counter URL: a citation is a string somebody PASTES,
        and /wp-json/layoffs/v1/click?s=..&l=.. in a published story puts a
        counter in the record instead of our address. It cannot be a bare
        anchor either, which is what the first attempt was:
        test_digest_subscription refuses an uncounted link to a destination
        the digest also links through the counter, because then the count
        means nothing. A reference string is not a control, so it is text.
        """
        cite = self.html.split("Cite this")[1]
        self.assertIn("https://asktherecruiter.com/blog/ai-layoff-tracker/",
                      cite)
        self.assertNotIn("layoffs/v1/click", cite)
        self.assertNotIn("<a ", cite,
                         "the citation URL is an anchor, so it is a third "
                         "uncounted route to a page the digest already links")
        self.assertIn("https://asktherecruiter.com/blog/ai-layoff-tracker/",
                      self.text.split("Cite this")[1])

    def test_the_last_changed_stamp_is_printed_when_the_site_has_one(self):
        """IN the reference string, not in a sentence after it.

        Chicago prefers a last-modified date and asks for an access date
        alongside it, and both belong in the string somebody pastes. This
        fixture supplies no `alt_last_write` option, so the composer falls
        back to api.php's own label, which is the degraded path and spells
        the date its own way.
        """
        self.assertIn("as of Aug 17, 2026", self.text)
        line = [l for l in self.text.splitlines()
                if l.startswith("AI Layoff Tracker, AskTheRecruiter.com")][0]
        self.assertIn("as of Aug 17, 2026", line)

    def test_the_stamp_is_also_stated_where_a_general_reader_will_see_it(self):
        """The citation is the block a general reader never reaches, and the
        email is a snapshot that reads like a live page. So the two clock
        facts are also stated directly under the headline."""
        self.assertIn("The database last changed Aug 17, 2026", self.text)
        self.assertRegex(
            self.text,
            r"This digest was composed [A-Z][a-z]+ \d{1,2}, \d{4} at "
            r"\d\d:\d\d UTC, and every figure in it is the snapshot taken then\.")

    def test_no_stamp_prints_no_sentence_rather_than_a_guess(self):
        text = compose(layoff_fixture())["text"]
        self.assertNotIn("as of Aug", text)
        self.assertNotIn("The database last changed", text)
        # IT MOVED OUT OF THE CITATION AND UP BESIDE THE FIGURES, which is
        # where a reader is doing the arithmetic it warns about and where the
        # owner asked for it. The property is unchanged: it is true whether or
        # not we can date the last write, so it survives the absence.
        self.assertIn("Filings and notices keep arriving", text,
                      "the provisional warning is true whether or not we can "
                      "date the last write, so it must survive the absence")
        # Owner feedback 2026-10-12: the caveat lives ONCE in the footnote.
        self.assertEqual(text.count("Filings and notices keep arriving"), 1)

    def test_the_provisional_warning_does_not_promise_figures_only_rise(self):
        """Late filings grow a window, and corrections shrink it. The public
        corrections log has a Rhode Island notice that went 9,891 to 2."""
        self.assertIn("a correction can lower it", self.text)

    def test_the_citation_block_is_the_last_thing_in_the_section(self):
        self.assertLess(self.text.index("2026 YTD"),
                        self.text.index("Cite this"))


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheEntryLinkClaimIsExact(unittest.TestCase):
    """The composer already counted the rows that link. What it got wrong was
    one word: "no page of their own YET" promises a page that is not coming.
    alt_api_bulk() writes every row with post_id => null, by construction, so
    a notice from the bulk import path never acquires one."""

    def test_it_says_why_a_row_has_no_page_and_does_not_promise_one(self):
        text = compose(layoff_fixture())["text"]
        self.assertIn("arrived through a bulk filing import, which builds no "
                      "page", text)
        self.assertNotIn("no page of their own yet", text)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheBiggestCutsTableDeclaresItsTier(unittest.TestCase):
    """The most-read block was the last one still mixing tiers.

    Every other ranked block moved to the verified column when it was found
    they printed the announced-inclusive tier under a verified headline. This
    one could not: db.php's leaders query selected no `announced` column, so
    the composer had no way to tell. Live on 2026-08-17 the SECOND row,
    Paramount Skydance at 2,500, is announced and is not inside the 13,658
    above it. "Verified and announced together" labelled that correctly and it
    was still wrong, because a reader could not see WHICH row to subtract.

    The list is deliberately NOT filtered to verified. It answers "what were
    the biggest cuts this week", and filtering would hide the largest cut of
    the week whenever that cut is an announcement.
    """

    def test_an_announced_row_is_marked_on_the_row(self):
        text = compose(layoff_fixture())["text"]
        row = [l for l in text.splitlines() if "Paramount Skydance" in l][0]
        self.assertIn("announced", row)

    def test_a_verified_row_is_not_marked(self):
        text = compose(layoff_fixture())["text"]
        row = [l for l in text.splitlines() if "Applied Aerospace" in l][0]
        self.assertNotIn("announced", row,
                         "marking both tiers puts a word on every line to "
                         "distinguish a minority")

    def test_the_caption_counts_them_and_says_they_are_outside_the_headline(self):
        text = compose(layoff_fixture())["text"]
        # Singular, for the same reason as the entry-page claim above.
        self.assertIn("1 of these 2 is an announcement, marked below, and sits "
                      "outside the documented figure above", text)

    def test_a_table_with_no_announced_row_says_verified_only(self):
        """Fixed prose again: "verified and announced together" was false on
        every week where the leaders happen to all be verified."""
        fixture = layoff_fixture()
        for leader in fixture["layoff"]["leaders"]:
            leader["announced"] = False
        block = (compose(fixture)["text"].split("Biggest cuts")[1]
                 .split("\nWhere the jobs were")[0])
        self.assertIn("documented only, ranked by job count", block)
        self.assertNotIn("announcements, marked below", block)

    def test_a_payload_without_the_field_reports_unknown_not_none(self):
        """An /aggregate served by a plugin build older than the one that
        added the column returns leaders with no tier. Absence of a signal is
        not a pass, and "documented only" over an announced row would be a worse
        lie than the mixed caption this replaced."""
        fixture = layoff_fixture()
        for leader in fixture["layoff"]["leaders"]:
            leader.pop("announced", None)
        block = (compose(fixture)["text"].split("Biggest cuts")[1]
                 .split("\nWhere the jobs were")[0])
        self.assertIn("This list can include announcements, which sit outside "
                      "the documented figure above", block)
        self.assertNotIn("documented only", block)

    def test_the_basis_caveat_about_the_tracker_page_is_gone(self):
        """It said the page counts on a different basis and would show a
        different total, which made the click meant to PROVE the figure the
        click that contradicted it. The link now carries the window and the
        basis, so the caveat is not merely unnecessary, it is false."""
        text = compose(layoff_fixture())["text"]
        self.assertNotIn("counts by filing date", text)
        self.assertIn("date_basis=effective", text,
                      "the link no longer carries the basis, so the caveat "
                      "should not have been removed")
        self.assertRegex(text, r"[?&]from=2026-08-09")


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class ThePeriodIsAllowedToHaveAShape(unittest.TestCase):
    """Every figure in this email states its window, tier, basis and
    geography, and none of them says what it MEANS. This is the one derived
    line, and the discipline is that it is DERIVED: computed from the same
    rows the table above it prints, and silent when the period has no shape
    worth naming. A line that always fires is decoration."""

    def test_the_three_largest_are_shown_rather_than_read_back(self):
        """THE SHAPE SENTENCE WAS CUT AND THE SHAPE WAS NOT.

        It read "Aerospace & Defense, Food & Hospitality and Retail &
        E-commerce are the three largest, 63% of the ... we classified by
        industry ...". Every word of that is now visible in the line above it:
        the same three names, in the same order, with their figures, under a
        caption naming the window and the tier, and with the coverage note
        below stating the denominator. The sentence was reading the list back
        to the reader, and the email is now three rows shorter for it.

        What may NOT happen is the list quietly changing order or tier, so
        that is what this asserts instead."""
        text = compose(layoff_fixture())["text"]
        block = text.split("Which industries")[1].split("2026 YTD")[0]
        line = [l for l in block.splitlines() if "\u00b7" in l][0]
        for name in ("Aerospace & Defense", "Food & Hospitality",
                     "Retail & E-commerce"):
            self.assertIn(name, line)
        self.assertNotIn("are the three largest", text,
                         "the shape sentence is back, reading the line above "
                         "it out loud")

    def test_it_places_technology_when_technology_is_not_in_the_top_three(self):
        """The documented editorial rule: this is the AI Layoff Tracker, so
        technology is the sector its reader is asking about. It prints the
        real rank and the real share and asserts nothing about expectations."""
        text = compose(layoff_fixture())["text"]
        self.assertIn("Technology is ninth, at 2%.", text)

    def test_it_says_nothing_about_technology_when_technology_leads(self):
        fixture = layoff_fixture()
        fixture["layoff"]["top_industries"] = [
            _tuple("Technology", 9000, 9000), _tuple("Finance & Insurance", 2000, 2000),
            _tuple("Retail & E-commerce", 1500, 1500), _tuple("Energy", 900, 900),
        ]
        text = compose(fixture)["text"]
        # The industry line still prints, so this is not a vacuous pass: the
        # block is there and the technology clause is deliberately absent.
        self.assertIn("Which industries", text)
        self.assertIn("Technology 9,000", text,
                      "the industry line went missing, so nothing is being "
                      "tested about what it does or does not say")
        self.assertNotIn("Technology is", text)

    def test_it_is_silent_when_too_little_of_the_headline_is_classified(self):
        """The composition of the classified part is not the composition of
        the period. Below the coverage floor this line must not appear."""
        fixture = layoff_fixture()
        fixture["layoff"]["top_industries"] = [
            _tuple("Aerospace & Defense", 900, 900), _tuple("Energy", 400, 400),
            _tuple("Retail & E-commerce", 300, 300), _tuple("Education", 200, 200),
        ]
        self.assertNotIn("are the three largest", compose(fixture)["text"])

    def test_it_is_silent_when_there_is_no_concentration(self):
        """A top three that is a third of a long tail is not a shape."""
        fixture = layoff_fixture()
        flat = 13710 // 12
        fixture["layoff"]["top_industries"] = [
            _tuple(f"Sector {i}", flat, flat) for i in range(12)]
        self.assertNotIn("are the three largest", compose(fixture)["text"])

    def test_it_is_silent_when_the_list_is_too_short_to_be_a_finding(self):
        """"The three largest" out of three is the list read aloud."""
        fixture = layoff_fixture()
        fixture["layoff"]["top_industries"] = [
            _tuple("Aerospace & Defense", 8000, 8000),
            _tuple("Food & Hospitality", 4000, 4000),
            _tuple("Energy", 1710, 1710)]
        self.assertNotIn("are the three largest", compose(fixture)["text"])


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheTalentSignalsAreRankedByMateriality(unittest.TestCase):
    """"Latest signals" was a feed dump, and the obvious diagnosis was wrong.

    /talent/v1/query already DEFAULTS to sort=notable, so the section was
    already getting materiality first. Measured live over the week to
    2026-08-16: 1,349 signals graded 264 high, 1,082 medium, 3 routine. A
    grade 99.8% of rows pass is not a ranking, so the tiebreak decided the
    list, and the tiebreak is recency, which is close to random when every row
    is from the same week.

    sort=largest IS honoured but only 4.7% of rows carry a headcount and
    MySQL sorts NULLs last, so it returns five headcount stories and nothing
    else can compete. So the ranking is done in the composer.
    """

    @classmethod
    def setUpClass(cls):
        cls.text = compose(talent_fixture())["text"]
        cls.rows = [l for l in cls.text.splitlines() if l.strip().startswith("- ")]

    def test_the_signal_naming_the_most_jobs_leads(self):
        self.assertIn("Sanad Service Centres", self.rows[0])
        self.assertIn("2,200 jobs", self.rows[0])

    def test_a_signal_naming_no_jobs_is_not_listed_at_all(self):
        """WAS: it sorts below every signal that does. That was true and it
        was not enough, because the slice then took five rows regardless and
        PADDED the leftover slots with exactly those rows. The delivered
        edition of 2026-09-14 printed two funding headlines under "Biggest
        hiring signals". A list headed "biggest" may only hold rows that have
        a size, so the ones that do not are now selected out before the slice.
        """
        for r in self.rows:
            self.assertRegex(
                r, r"\((?:[\d,]+ (?:jobs?|more postings? listed))",
                f"a row with no ranking figure was listed: {r}")

    def test_the_number_that_did_the_ranking_is_shown(self):
        """A list claiming to lead with the biggest signals and printing no
        size is asking to be taken on trust."""
        self.assertIn("(2,200 jobs, location not recorded, August 14, 2026)",
                      self.text)

    def test_no_row_anywhere_prints_a_zero_as_a_count(self):
        """Absent, null and zero all mean "the source stated no number", and
        none of them is a measured zero.

        This used to read the Concentrix row, which named no jobs and reached
        the list as padding. It no longer reaches the list, so the assertion
        that the row prints no zero would now pass on a row that is not
        rendered at all - a guard proving nothing. It is asked of the whole
        edition instead, where it cannot go vacuous.
        """
        self.assertNotIn("Concentrix", self.text)
        # A standalone zero, not the zero inside "2,200 jobs".
        self.assertNotRegex(self.text, r"(?<![\d,])0 (?:jobs?|more postings)")

    def test_a_headline_that_is_mostly_not_latin_does_not_take_a_slot(self):
        """Script, not language: the schema has no language column, so
        detecting language would be a guess and detecting script is not. This
        row names 2,000 jobs and would otherwise rank SECOND, which is what
        the live render did before the test existed."""
        self.assertNotIn("ทรู", self.text)

    def test_an_embedded_english_brand_does_not_smuggle_it_back_in(self):
        """The first version asked whether the headline held ANY Latin letter,
        and "... True Customer Day 2026" walked through it."""
        self.assertNotIn("True Customer Day", self.text)

    def test_another_language_in_latin_script_still_ships(self):
        """Dropping these would narrow this summary to the English-speaking
        world while the tracker underneath it is not narrow."""
        self.assertIn("Sudamericana de Lácteos", self.text)

    def test_the_caption_says_how_the_list_is_ordered(self):
        """"the tracker's own order" gestured at an internal detail no reader
        outside this repo can check. It is newest first, and saying so costs
        three words."""
        self.assertIn("the signals naming the most jobs first, then newest "
                      "first", self.text)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheSectionComposesItsOwnInboxSnippet(unittest.TestCase):
    """A preheader has one purpose and one hard ceiling, so it is composed for
    that ceiling rather than borrowed from a body sentence.

    The body lede reached 143 characters against a ceiling of 130 once the
    geography clause was added, and digest_layout walked past it to the next
    section, so a live send carried "AI Layoff Tracker" in the subject beside
    "1,332 new hiring signals" in the snippet. The lede was not too long. A
    body sentence has no length budget and should not acquire one because
    something else borrows it.
    """

    PREHEADER_MAX = 130

    def test_the_layoff_snippet_fits_the_ceiling(self):
        snippet = compose(layoff_fixture())["preheader"]
        self.assertTrue(snippet)
        self.assertLessEqual(len(snippet), self.PREHEADER_MAX)

    def test_the_body_lead_is_free_to_be_longer_than_the_snippet(self):
        """The point of the whole change: the clause stays in the body where
        there is room, and the snippet is composed separately.

        The lead is line 3 now, not line 2: line 2 is the dateline, which the
        edition rebuild put between the heading and the lead.
        """
        section = compose(layoff_fixture())
        lead = section["text"].splitlines()[2]
        self.assertGreater(len(lead), self.PREHEADER_MAX,
                           "this fixture no longer reproduces the condition "
                           "that broke the preheader, so it proves nothing")
        self.assertLessEqual(len(section["preheader"]), self.PREHEADER_MAX)

    def test_the_snippet_carries_what_the_subject_cannot(self):
        """WHAT THIS USED TO ASSERT, AND WHY IT CHANGED.

        It required the snippet to repeat the headline figure, its tier and its
        window, because the subject at the time carried no figure at all. The
        subject now leads with a figure and its unit
        (`Aug 10-16: 16,842 documented job cuts`), and
        the brand prefix costs about twenty characters the From name already
        supplies, so Gmail on mobile truncates near 45 and the tail of the
        subject is what a phone drops.

        The snippet is therefore the one slot left to COMPLETE the subject
        rather than restate it, and repeating the worldwide figure would spend
        it on the half a phone already shows. It leads with the AI figure,
        which is the number a reader is most likely to get wrong from a subject
        line alone, then the United States split, which is the owner's stated
        first priority and appears nowhere in the subject.
        """
        snippet = compose(layoff_fixture())["preheader"]
        self.assertTrue(snippet.startswith("0 cuts attributed to AI"), snippet)
        self.assertIn("United States", snippet)
        # NO WINDOW. The subject now trails the period ("... · Aug 10-16") and
        # the inbox stamps the date, so a window here would be the third copy
        # of the same fact in two lines. The rule is that a preview ADDS.
        self.assertNotIn("2026", snippet,
                         "the snippet repeats a window the subject already "
                         "carries, spending the one recovery slot a reader gets")
        self.assertIn("companies", snippet)
        self.assertLessEqual(len(snippet), self.PREHEADER_MAX)

    def test_it_does_not_restate_the_figure_the_subject_already_leads_with(self):
        section = compose(layoff_fixture())
        self.assertIn("13,710", section["metric"],
                      "the subject fragment lost the worldwide figure")
        self.assertNotIn("13,710", section["preheader"],
                         "the one recovery slot was spent repeating the half "
                         "of the subject a phone already shows")

    def test_the_united_states_split_survives_a_long_window(self):
        """The optional clauses drop from the TAIL, so a long window eats the
        window label before it eats the geography split."""
        fixture = layoff_fixture()
        fixture["from"] = "2026-08-16"
        fixture["to"] = "2026-08-16"
        snippet = compose(fixture)["preheader"]
        self.assertIn("United States", snippet)
        self.assertLessEqual(len(snippet), self.PREHEADER_MAX)

    def test_the_talent_section_composes_one_too(self):
        """It fits today. Composing it anyway is what stops it breaking the
        next time somebody adds a clause to that lede, which is exactly how
        the layoff one broke."""
        snippet = compose(talent_fixture())["preheader"]
        self.assertTrue(snippet)
        self.assertLessEqual(len(snippet), self.PREHEADER_MAX)
        self.assertIn("1,332 verified against a primary document", snippet)
        # NO WINDOW: the subject trails the period and the inbox stamps the
        # date. A preview ADDS. See the layoff snippet test above.
        self.assertNotIn("August 9-16", snippet)
        self.assertIn("verified against a primary document", snippet)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheRowDoesNotSayTheCompanyTwice(unittest.TestCase):
    """The live send of 2026-08-18 repeated the company on five rows of five.

        Banco do Brasil: Banco do Brasil anuncia 680 novas vagas ...

    The format was `company: headline`, and a headline is written to open with
    the company, so the label restated the label. MEASURED over the real week
    2026-08-11 to 2026-08-18, 1,411 signals: 1,090 headlines (77.2%) open with
    the stored company once both sides are folded, 172 more (12.2%) name it
    mid-sentence, 47 (3.3%) never name it, and 56 (4.0%) carry no company.

    EVERY PAIR BELOW IS REAL, copied from that week. The three ways to get
    this wrong are all live cases rather than hypotheticals: an unconditional
    drop loses the 3.3%, a prefix strip mangles the 12.2%, and a `strpos` on
    the raw strings misses every accent, legal suffix and possessive.
    """

    @staticmethod
    def _rows(pairs):
        return [{"company": c, "headline": h, "published_date": "2026-08-17",
                 "headcount": 100 - i, "source_name": "Fixture Wire"}
                for i, (c, h) in enumerate(pairs)]

    def _render(self, pairs):
        fixture = talent_fixture()
        fixture["talent"]["rows"] = self._rows(pairs)
        return compose(fixture)["text"]

    def _line(self, pairs, needle):
        for line in self._render(pairs).splitlines():
            if line.strip().startswith("- ") and needle in line:
                return line
        self.fail("no row matched " + needle)

    def test_a_headline_opening_with_the_company_drops_the_label(self):
        line = self._line([("Banco do Brasil",
                            "Banco do Brasil anuncia 680 novas vagas")],
                          "Banco do Brasil")
        self.assertEqual(line.count("Banco do Brasil"), 1)
        self.assertNotIn("Banco do Brasil: Banco do Brasil", line)

    def test_the_headline_itself_is_never_trimmed(self):
        """The naive fix. "Le PSG va recruter" is not improved by becoming
        "va recruter", and 12.2% of the week names the company mid-sentence."""
        line = self._line([("PSG", "Le PSG va recruter 3 joueurs en un weekend !")],
                          "PSG")
        self.assertIn("Le PSG va recruter 3 joueurs en un weekend !", line)
        self.assertEqual(line.count("PSG"), 1)

    def test_a_headline_that_does_not_name_the_company_keeps_its_label(self):
        """The 3.3%, and the reason the label is not dropped unconditionally.
        Both pairs are live rows from the measured week."""
        line = self._line([("Arcos Dorados",
                            "Gran Opening de McDonald's Ciudad Colon reunio a la comunidad")],
                          "Arcos Dorados")
        self.assertIn("Arcos Dorados: Gran Opening", line)
        line = self._line([("SILQ", "ShopUp's parent platform raises $100m")], "SILQ")
        self.assertIn("SILQ: ShopUp's parent platform", line)

    def test_the_match_survives_accents_and_a_leading_article(self):
        """Stored "El Consistorio de Trujillo", written the same way with an
        accented verb after it. A byte comparison folds neither."""
        line = self._line([("El Consistorio de Trujillo",
                            "El Consistorio de Trujillo contratará 56 personas")],
                          "Consistorio")
        self.assertEqual(line.count("El Consistorio de Trujillo"), 1)
        line = self._line([("Sudamericana de Lácteos",
                            "La empresa Sudamericana de Lácteos vuelve a abrir sus puertas")],
                          "Sudamericana")
        self.assertEqual(line.count("Sudamericana de Lácteos"), 1)

    def test_the_match_survives_a_legal_suffix_the_headline_drops(self):
        """Stored with the suffix, published without it. Live, twice, in one
        week: Theta Edge Bhd and ATLAN Holdings Bhd."""
        line = self._line([("Theta Edge Bhd",
                            "Theta Edge Appoints Dato Amrul As CEO")], "Theta Edge")
        self.assertNotIn("Theta Edge Bhd:", line)

    def test_the_match_survives_a_curly_possessive(self):
        line = self._line([("Yuno",
                            "Qatar’s Rasmal Ventures backs Yuno’s $45 million Series B")],
                          "Yuno")
        self.assertNotIn("Yuno: Qatar", line)

    def test_a_partial_overlap_is_not_treated_as_a_match(self):
        """DELIBERATELY CONSERVATIVE. The two mistakes cost different amounts:
        a missed match reprints one label, a wrong match deletes the only
        identification the row had. So every token must be present, in order,
        and "Dangote Refinery" is not "Dangote Petroleum Refinery"."""
        line = self._line([("Dangote Petroleum Refinery & Petrochemicals FZE",
                            "Dangote Refinery secures $400 million commitment")],
                          "Dangote")
        self.assertIn("Dangote Petroleum Refinery & Petrochemicals FZE: ", line)

    def test_a_row_with_no_company_prints_the_headline_alone(self):
        line = self._line([("", "ColdTrack plans to hire about 50 people")], "ColdTrack")
        self.assertFalse(line.strip().startswith("- :"))


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheRowSaysWhoPublishedIt(unittest.TestCase):
    """Two of the five rows in the live send were Portuguese and Spanish.

    THE MEASUREMENT THAT DECIDED IT, over 2026-08-11 to 2026-08-18: 1,411
    signals, 64 (4.5%) already excluded on script. Of the 77 naming a
    headcount, and so of the only rows this list can show, 17 are Latin-script
    and not English. That is 22% of the rows and 74% of the jobs named, two of
    the top five by size and four of the top ten. Dropping them would delete
    three quarters of the biggest signals of the week.

    SO THEY STAY, AND THEY ARE NOT LABELLED WITH A LANGUAGE, because we store
    none and would have to infer it. The row carries its SOURCE instead, which
    is stored, and the caption says the headline is a quotation. Neither is a
    guess.
    """

    @classmethod
    def setUpClass(cls):
        cls.text = compose(talent_fixture())["text"]

    def test_the_caption_says_the_headline_is_a_quotation(self):
        self.assertIn("Each headline is quoted as its source published it, "
                      "in that source's own language", self.text)

    def test_no_row_is_labelled_with_a_guessed_language(self):
        """The schema has no language column. Naming one would be a claim the
        reader cannot check, in a product whose pitch is that they all can."""
        for word in ("Spanish", "Portuguese", "in Spanish", "translated"):
            self.assertNotIn(word, self.text)

    def test_a_row_carrying_a_source_prints_it(self):
        fixture = talent_fixture()
        fixture["talent"]["rows"] = [
            {"company": "Banco do Brasil",
             "headline": "Banco do Brasil anuncia 680 novas vagas",
             "published_date": "2026-08-17", "headcount": 680,
             "country": "BR", "source_name": "Ceisc"}]
        self.assertIn("(680 jobs, Brazil, Ceisc, August 17, 2026)",
                      compose(fixture)["text"])

    def test_a_row_carrying_no_source_prints_none(self):
        """Absent is absent. The shipped fixture rows carry no source_name, so
        this is the same assertion the ranking tests already make."""
        self.assertIn("(2,200 jobs, location not recorded, August 14, 2026)",
                      self.text)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheHiringSignalSaysWhereAndLinksToIt(unittest.TestCase):
    """The two things this list did not do, and the biggest-cuts table did.

    WHERE. A row read "Evri is launching a 10,000 role hiring spree ... (10,000
    jobs, The Sun, 19 August 2026)". Two blocks up, a cut reads "(Massachusetts,
    United States, takes effect 18 August 2026)". So the email answered "where"
    for every job lost and for no job gained, and a reader could not tell
    whether a 10,000-role spree was in the United Kingdom or in India.

    AND A LINK. Every layoff row links to the thing that lets a reader check
    it. These rows were plain text, so the one block made entirely of somebody
    else's reporting was the one block a reader could not follow.
    """

    def _rows(self, rows):
        fixture = talent_fixture()
        fixture["talent"]["rows"] = rows
        return compose(fixture)

    def test_a_country_code_becomes_a_country_a_reader_recognises(self):
        """Storage format is not a place. "(BA, ...)" tells a reader nothing."""
        out = self._rows([{"company": "Evri", "headline": "Evri to hire 10,000",
                           "published_date": "2026-08-15", "headcount": 10000,
                           "country": "GB", "source_name": "The Sun",
                           "source_url": "https://www.thesun.co.uk/a"}])
        self.assertIn("United Kingdom", out["text"])
        self.assertNotIn("(10,000 jobs, GB,", out["text"])

    def test_a_us_row_names_the_state_the_way_a_cut_does(self):
        out = self._rows([{"company": "Relay", "headline": "Relay opens 5 roles",
                           "published_date": "2026-08-15", "headcount": 5,
                           "country": "US", "state": "MA",
                           "source_name": "Greenhouse",
                           "source_url": "https://job-boards.greenhouse.io/relay"}])
        self.assertIn("Massachusetts, United States", out["text"])

    def test_a_row_with_no_country_says_so_rather_than_going_quiet(self):
        """43% of live rows carry no country, and they carry no city and no
        region either. A silent row lets a reader assume the place was obvious;
        the gap is a fact about our coverage they have a right to."""
        out = self._rows([{"company": "Northwind", "headline": "Northwind hires",
                           "published_date": "2026-08-15", "headcount": 12,
                           "source_name": "Wire",
                           "source_url": "https://wire.example/a"}])
        self.assertIn("location not recorded", out["text"])

    def test_the_place_is_never_guessed_from_the_outlet(self):
        """The Sun is a British paper that reports hiring in other countries.
        Reading a place off a masthead is a guess dressed as a fact."""
        out = self._rows([{"company": "Acme", "headline": "Acme hires 900",
                           "published_date": "2026-08-15", "headcount": 900,
                           "source_name": "The Sun",
                           "source_url": "https://www.thesun.co.uk/a"}])
        self.assertIn("location not recorded", out["text"])
        self.assertNotIn("United Kingdom", out["text"])

    def test_the_headline_links_to_the_source_that_published_it(self):
        """Link text should say where the link goes, which is the rule the
        ranked tables already follow. The visible text here IS the outlet's
        headline, so the article is the only destination it honestly promises.
        """
        out = self._rows([{"company": "Evri", "headline": "Evri to hire 10,000",
                           "published_date": "2026-08-15", "headcount": 10000,
                           "country": "GB", "source_name": "The Sun",
                           "source_url": "https://www.thesun.co.uk/article"}])
        self.assertIn('href="https://www.thesun.co.uk/article"', out["html"])
        # And the plain part carries the same destination, unwrapped.
        self.assertIn("https://www.thesun.co.uk/article", out["text"])

    def test_the_qualifiers_stay_outside_the_anchor(self):
        """A screen reader must not announce the parenthesis as the name of the
        destination. Same rule, same reason, as alt_digest_rank_table."""
        out = self._rows([{"company": "Evri", "headline": "Evri to hire 10,000",
                           "published_date": "2026-08-15", "headcount": 10000,
                           "country": "GB", "source_name": "The Sun",
                           "source_url": "https://www.thesun.co.uk/article"}])
        # Redesign 2026-10-28: the qualifiers are pills beside the link,
        # never inside it.
        self.assertIn('<a href="https://www.thesun.co.uk/article">Evri to hire 10,000</a></p>',
                      out["html"])
        for pill in ("10,000 jobs", "\U0001F4CD United Kingdom", "The Sun"):
            self.assertRegex(out["html"], r'data-alt="pill">' + re.escape(pill) + "<")

    def test_a_row_with_no_usable_source_falls_back_to_our_own_page(self):
        """The same fallback the biggest-cuts table uses when a row has no
        entry page: the tracker filtered to that company and window."""
        out = self._rows([{"company": "Northwind", "headline": "Northwind hires",
                           "published_date": "2026-08-15", "headcount": 12,
                           "source_name": "Wire"}])
        self.assertIn("talent-intelligence-tracker/?since=", out["text"])
        self.assertIn("company=Northwind", out["text"])

    def test_a_dangerous_destination_is_refused_and_never_rendered(self):
        """An href is not a redirect, so the host allowlist does not apply. The
        scheme and the credentials still do: a mail client must not be handed
        `javascript:` or `https://ourhost@evil.example`."""
        for bad in ("javascript:alert(1)", "https://a@evil.example/x",
                    "ftp://a.example/x", "https://localhost/x"):
            out = self._rows([{"company": "Northwind",
                               "headline": "Northwind hires",
                               "published_date": "2026-08-15", "headcount": 12,
                               "source_name": "Wire", "source_url": bad}])
            self.assertNotIn(bad, out["html"], bad)
            self.assertNotIn(bad, out["text"], bad)
            # It still gets our own page rather than losing its link.
            self.assertIn("company=Northwind", out["text"], bad)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TheDominantEventIsSurfacedUpTop(unittest.TestCase):
    """WHEN ONE ENTRY IS THE WHOLE STORY, IT LEADS.

    An external editorial review read a week whose worldwide total was ~61% one
    employer, and essentially all of the AI-attributed cuts that same employer,
    and found the fact buried below the AI block and two tables. A reader who
    skims the top left believing AI attribution had surged across many
    employers. So a dominant entry is now surfaced immediately under the two
    headline figures, keyed on the data and not hard-coded to any company:
    either the largest entry is >=40% of the worldwide total that contains it,
    or a single verified entry is essentially all of the week's AI-attributed
    documented cuts. Tiers are never mixed: a share is only ever entry over a
    total that contains the entry.
    """

    def test_an_ordinary_week_surfaces_no_dominant_line(self):
        """The default fixture's largest entry is 4,320 of 13,710 verified, 31%,
        below the floor and not the AI driver. A line that always fires is
        decoration, so nothing prints."""
        text = compose(layoff_fixture())["text"]
        self.assertNotIn("One entry dominated", text)

    def test_an_entry_over_40pc_leads_and_names_its_window_and_share(self):
        fixture = layoff_fixture()
        # 9,000 of the 13,710 verified worldwide total is 66%.
        fixture["layoff"]["leaders"][0]["job_count"] = 9000
        text = compose(fixture)["text"]
        line = [l for l in text.splitlines() if l.startswith("One entry dominated")]
        self.assertTrue(line, "a >40% entry was not surfaced up top")
        self.assertIn("Applied Aerospace", line[0])
        self.assertIn("9,000", line[0])
        self.assertIn("66% of the 13,710 documented job cuts worldwide", line[0])
        # It names its own window, like every figure-bearing line in the section.
        self.assertRegex(line[0], YEAR)

    def test_the_dominant_line_sits_under_the_headline_and_above_the_tables(self):
        fixture = layoff_fixture()
        fixture["layoff"]["leaders"][0]["job_count"] = 9000
        lines = compose(fixture)["text"].splitlines()
        at = [i for i, l in enumerate(lines) if l.startswith("One entry dominated")][0]
        pair = [i for i, l in enumerate(lines) if l.startswith("  Worldwide:")][0]
        self.assertGreater(at, pair, "the dominant line is above the headline pair")
        for heading in ("AI-attributed cuts", "Biggest cuts", "Where the jobs were"):
            self.assertLess(at, lines.index(heading),
                            f"the dominant line sits below {heading}, so it is "
                            f"buried again")

    def test_a_sole_ai_driver_is_surfaced_even_below_the_share_floor(self):
        """The misread the review actually caught: one verified entry is ALL of
        the AI-attributed cuts while being a minority of the total. On a tracker
        named for AI, that is exactly the thing a skimmer must not miss."""
        fixture = layoff_fixture()
        # Applied Aerospace, 4,320, is 31% of the total but all of the AI cuts.
        fixture["layoff"]["leaders"][0]["ai_explicit"] = True
        fixture["layoff"]["totals"]["ai_verified_jobs"] = 4320
        fixture["layoff"]["totals"]["ai_verified_entries"] = 1
        text = compose(fixture)["text"]
        line = [l for l in text.splitlines() if l.startswith("One entry dominated")]
        self.assertTrue(line, "the sole AI driver was not surfaced")
        self.assertIn("account for all of the AI-attributed cuts in that window",
                      line[0])
        self.assertIn("the AI attribution came from a single employer", text)

    def test_the_share_never_mixes_tiers(self):
        """An ANNOUNCED entry sits outside the verified headline, so its share is
        taken against the announced-inclusive total and the sentence says so.
        Comparing it to the documented figure would be the tier-mixing this file
        exists to prevent."""
        fixture = layoff_fixture()
        fixture["layoff"]["leaders"][0]["announced"] = True
        fixture["layoff"]["leaders"][0]["job_count"] = 9000
        line = [l for l in compose(fixture)["text"].splitlines()
                if l.startswith("One entry dominated")][0]
        self.assertIn("announced job cuts", line)
        self.assertIn("once announced estimates are included", line)
        self.assertNotIn("of the 13,710 documented job cuts worldwide", line,
                         "an announced entry was compared to the documented total")

    def test_the_interpretation_sentence_follows_a_concentrated_week(self):
        fixture = layoff_fixture()
        fixture["layoff"]["leaders"][0]["job_count"] = 9000
        text = compose(fixture)["text"]
        self.assertIn("one employer's story rather than a broad shift across "
                      "many", text)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class ASingleUnconfirmedReportIsNamedAsProvisional(unittest.TestCase):
    """THE 2026-09-11 DAILY led with "Amazon's 30,000 documented job cuts were
    94% of the 32,077 documented job cuts worldwide", where that row is one
    bronze news report, still provisional, with no country. "Verified" is a
    tier name and a reader takes it as "confirmed". 2.20.186 answered with a
    footnote: the headline kept the row and a clause gave the figure without
    it. The owner's ruling of 2026-09-12 is that the CONFIRMED figure is the
    lead. So when the dominant entry rests on one unconfirmed report the lead
    sentence, the headline pair and the AI block are built from the window
    totals minus that one row (the same rows, never a second definition of a
    headline number), the report is named underneath in its own paragraph,
    and the Biggest cuts row keeps its qualifier. When no entry is a single
    unconfirmed report, nothing changes.
    """

    SENTENCE = "One report we have not independently confirmed would add 9,000"

    @staticmethod
    def _coherent(**row):
        """The default fixture with its largest row raised to 9,000 AND the
        totals raised by the same 4,680, so the window is internally
        consistent: 21,406 jobs, 3,016 announced, 18,390 verified."""
        fixture = layoff_fixture()
        fixture["layoff"]["totals"]["jobs"] = 21406
        fixture["layoff"]["leaders"][0]["job_count"] = 9000
        fixture["layoff"]["leaders"][0]["source_url"] = "https://www.example.com/story"
        fixture["layoff"]["leaders"][0].update(row)
        return fixture

    def _dominant(self, **row):
        return compose(self._coherent(**row))["text"]

    @staticmethod
    def _lead(text):
        return [l for l in text.splitlines() if l.startswith("Over ")][0]

    @staticmethod
    def _pair(text):
        return [l for l in text.splitlines()
                if l.startswith("  United States:") or l.startswith("  Worldwide:")]

    def test_an_unconfirmed_dominant_entry_is_excluded_from_the_lead(self):
        text = self._dominant(verification_level="bronze")
        lead = self._lead(text)
        # 18,390 verified minus the 9,000 row, from the same rows.
        self.assertIn("Worldwide, documented job cuts totalled 9,390.", lead)
        self.assertNotIn("18,390", lead)
        pair = self._pair(text)
        self.assertEqual(2, len(pair))
        self.assertIn("  Worldwide: 9,390 documented job cuts", pair)
        self.assertNotIn("18,390", " ".join(pair))
        # The old shape is gone: no dominant sentence over a total the lead
        # no longer prints, and no footnote asking the reader to subtract.
        self.assertNotIn("One entry dominated", text)
        self.assertNotIn("figure without it", text)

    def test_the_report_is_named_underneath_in_its_own_paragraph(self):
        text = self._dominant(verification_level="bronze")
        lines = text.splitlines()
        para = [l for l in lines if l.startswith(self.SENTENCE)]
        self.assertTrue(para, "the excluded report is not named under the pair")
        self.assertEqual(
            "One report we have not independently confirmed would add 9,000: "
            "Applied Aerospace, 9,000 job cuts, reported by example.com. It is "
            "listed as provisional and is not in the figures above.", para[0])
        at = lines.index(para[0])
        pair = [i for i, l in enumerate(lines) if l.startswith("  Worldwide:")][0]
        self.assertGreater(at, pair, "the paragraph sits above the figures it qualifies")
        self.assertLess(at, lines.index("AI-attributed cuts"))
        html = compose(self._coherent(verification_level="bronze"))["html"]
        self.assertIn('<p data-alt="finding">' + self.SENTENCE, html)

    def test_the_excluded_report_leaves_every_figure_not_only_the_lead(self):
        """Week 39, 2026 (owner's inbox, 2026-09-28): the lead said 24,623
        verified and that the unconfirmed 46,000 was "not in the figures
        above", while the subject said 70,623 and the region, reason and
        source lines still carried the 46,000 ("Multiple countries 46,096").
        The row now leaves the window through one re-read with exclude_id, so
        the subject metric and every breakdown come from rows without it."""
        fixture = self._coherent(verification_level="bronze", id=77,
                                 country="Multiple countries")
        excluded = json.loads(json.dumps(fixture["layoff"]))
        excluded["totals"]["jobs"] = 21406 - 9000
        excluded["totals"]["entries"] = fixture["layoff"]["totals"]["entries"] - 1
        excluded["top_countries"] = [
            _tuple("United States", 7862, 7862),
            _tuple("Brazil", 476, 476),
        ]
        fixture["layoff_excluded"] = excluded
        out = compose(fixture)
        # The re-read was asked for, with the row's id.
        self.assertTrue(any(int(r["params"].get("exclude_id") or 0) == 77
                            for r in out["requests"]),
                        "the digest did not re-read the window without the row")
        # The subject metric is the confirmed figure, never the one with the row.
        self.assertEqual("9,390 documented job cuts", out["metric"])
        text = out["text"]
        self.assertNotIn("18,390", text)
        # The row is not inside the region block under any label.
        self.assertNotIn("Multiple countries, no split given 9,", text)
        # It is still named once, under the pair, as before.
        self.assertIn(self.SENTENCE, text)

    def test_a_row_with_no_source_url_says_so(self):
        text = self._dominant(verification_level="bronze", source_url="")
        self.assertIn("9,000 job cuts, source not recorded. It is listed", text)

    def test_the_united_states_figure_drops_only_when_the_row_was_in_it(self):
        # No country: the row was never in the United States figure.
        text = self._dominant(verification_level="bronze")
        self.assertIn("the tracker recorded 7,862 US job cuts", self._lead(text))
        self.assertIn("  United States: 7,862 documented job cuts", self._pair(text))
        # A United States row: the figure is the country total minus the row.
        fixture = self._coherent(verification_level="bronze",
                                 country="United States", state="CA")
        fixture["layoff"]["top_countries"][1] = _tuple("United States", 12000, 12000)
        text = compose(fixture)["text"]
        self.assertIn("the tracker recorded 3,000 US job cuts", self._lead(text))
        self.assertIn("  United States: 3,000 documented job cuts", self._pair(text))
        self.assertNotIn("12,000", self._lead(text))

    def test_the_ai_block_excludes_it_too_and_says_why(self):
        fixture = self._coherent(verification_level="bronze", ai_explicit=True)
        fixture["layoff"]["totals"]["ai_verified_jobs"] = 9500
        fixture["layoff"]["totals"]["ai_verified_entries"] = 2
        text = compose(fixture)["text"]
        # The lead's third sentence and the block agree with each other.
        self.assertIn("Employers explicitly named AI on 500 of the worldwide total.",
                      self._lead(text))
        block = text.split("AI-attributed cuts")[1].split("Source quality")[0]
        self.assertIn("500 this period", block)
        self.assertIn("We reviewed 73 entries dated August 9-16, 2026, 9,390 "
                      "documented job cuts between them.", block)
        self.assertIn("named AI as a reason on 1 entry, covering 500 documented "
                      "job cuts.", block)
        self.assertIn(self.SENTENCE, block)
        self.assertNotIn("9,500", block)
        # The cumulative figure beside it is the year's own and is untouched.
        self.assertIn("42,253 in 2026 so far", block)

    def test_a_zero_after_exclusion_is_still_stated_with_the_denominator(self):
        """The AI block's rule: a zero is never printed alone."""
        fixture = self._coherent(verification_level="bronze", ai_explicit=True)
        fixture["layoff"]["totals"]["ai_verified_jobs"] = 9000
        fixture["layoff"]["totals"]["ai_verified_entries"] = 1
        text = compose(fixture)["text"]
        self.assertIn("No employer explicitly named AI as a reason.", self._lead(text))
        block = text.split("AI-attributed cuts")[1].split("Source quality")[0]
        self.assertIn("0 this period", block)
        self.assertIn("We reviewed 73 entries", block)
        self.assertIn("No employer explicitly named AI as a reason on any of them.", block)
        self.assertIn(self.SENTENCE, block)

    def test_the_biggest_cuts_row_keeps_the_row_and_the_qualifier(self):
        text = self._dominant(verification_level="bronze")
        block = text.split("Biggest cuts")[1]
        row = [l for l in block.splitlines() if "Applied Aerospace" in l][0]
        self.assertIn("one outlet reporting, no document yet", row)
        self.assertIn("9,000 jobs", row)
        self.assertIn("location not recorded", row)

    def test_a_confirmed_dominant_entry_is_unchanged(self):
        """No verification columns, or a silver row: the headline keeps the
        row, the dominant line prints as before, and nothing is named
        underneath."""
        for row in (dict(), dict(verification_level="silver"),
                    dict(review_status="provisional", report_count=2)):
            text = self._dominant(**row)
            self.assertIn("Worldwide, documented job cuts totalled 18,390.",
                          self._lead(text))
            self.assertIn("  Worldwide: 18,390 documented job cuts", self._pair(text))
            line = [l for l in text.splitlines() if l.startswith("One entry dominated")]
            self.assertTrue(line, "a confirmed dominant entry lost its line")
            self.assertIn("49% of the 18,390 documented job cuts worldwide", line[0])
            self.assertNotIn("One report we have not independently confirmed", text)
            self.assertNotIn("one outlet reporting, no document yet", text)
            self.assertIn("We reviewed 74 entries", text)

    def test_a_window_with_no_dominant_entry_is_unchanged(self):
        """The default fixture: 4,320 of 13,710 is 31%, below the floor. A
        bronze row that does not dominate is qualified on its row only."""
        fixture = layoff_fixture()
        fixture["layoff"]["leaders"][0]["verification_level"] = "bronze"
        text = compose(fixture)["text"]
        self.assertIn("Worldwide, documented job cuts totalled 13,710.", self._lead(text))
        self.assertIn("  Worldwide: 13,710 documented job cuts", self._pair(text))
        self.assertNotIn("One entry dominated", text)
        self.assertNotIn("One report we have not independently confirmed", text)
        self.assertIn("We reviewed 74 entries", text)
        row = [l for l in text.split("Biggest cuts")[1].splitlines()
               if "Applied Aerospace" in l][0]
        self.assertIn("one outlet reporting, no document yet", row)

    def test_a_provisional_row_with_one_source_report_counts_too(self):
        for row in (dict(review_status="provisional", report_count=1),
                    dict(review_status="provisional", report_count=0)):
            text = self._dominant(**row)
            self.assertIn(self.SENTENCE, text)
            self.assertIn("Worldwide, documented job cuts totalled 9,390.", self._lead(text))

    def test_an_announced_single_report_subtracts_nothing_and_is_still_named(self):
        """An announced row was never inside the documented figures, so there is
        nothing to take out of them; the paragraph still names it and the
        dominant line over the announced-inclusive total does not print."""
        text = self._dominant(verification_level="bronze", announced=True)
        self.assertIn("Worldwide, documented job cuts totalled 18,390.", self._lead(text))
        self.assertIn(self.SENTENCE, text)
        self.assertNotIn("One entry dominated", text)
        self.assertIn("We reviewed 74 entries", text)

    def test_the_year_to_date_share_names_the_verified_denominator(self):
        text = compose(layoff_fixture())["text"]
        self.assertIn("of the year's documented total.", text)
        self.assertNotIn("of the year's total.", text)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class ThePercentageWaitsUntilItIsLikeForLike(unittest.TestCase):
    """A CONFIDENT PERCENT ON A WINDOW THAT HAS BARELY SETTLED IS A LAG, NOT A
    FALL.

    This data revises upward for weeks, and a weekly digest composes one to
    three days after its window closes while the comparison week has had seven
    more days to settle. An editorial review flagged a confident "-42%" resting
    on one day of data. So the NUMBER is withheld until the current window has
    settled at least a full week; before that the direction is stated and the
    figure is replaced by a visible "early, not like for like" flag. The
    maturity sentence quantifies the exact day gap either way.

    Windows are computed relative to today, because the settle age is measured
    against the day the digest composes.
    """

    @staticmethod
    def _with_prior(days_before_today):
        """A 7-day window whose end is `days_before_today` days ago, with a
        prior week for the comparison to fire against."""
        today = datetime.datetime.now(datetime.timezone.utc).date()
        to = today - datetime.timedelta(days=days_before_today)
        frm = to - datetime.timedelta(days=6)
        prior_from = frm - datetime.timedelta(days=7)
        fixture = layoff_fixture(**{"from": frm.isoformat(), "to": to.isoformat()})
        fixture["prior_from"] = prior_from.isoformat()
        fixture["prior"] = {
            "totals": {"jobs": 8000, "announced_jobs": 0},
            "top_countries": [_tuple("United States", 3000, 3000)]}
        return fixture

    def test_a_fresh_window_states_the_direction_and_withholds_the_number(self):
        # Ends yesterday: one day to settle against the prior week's eight.
        # Owner feedback 2026-10-12: no per-number flag; one line says the
        # prior week is still being counted, and no percentage is printed.
        text = compose(self._with_prior(1))["text"]
        self.assertEqual(text.count("Last week still being counted"), 1)
        self.assertNotIn("not like for like)", text)
        self.assertNotRegex(text, r"\d+% vs last week|\b(up|down) \d+% from Week")
        self.assertIn("this week has had 1 day to settle against 8 days", text)

    def test_a_settled_window_publishes_the_number(self):
        # Ends two weeks ago: fourteen days to settle, past the one-week floor.
        text = compose(self._with_prior(14))["text"]
        change = [l for l in text.splitlines() if "from Week" in l]
        self.assertTrue(change)
        self.assertTrue(any(re.search(r"\b(up|down) \d+% from Week", l)
                            for l in change),
                        "a settled window withheld a like-for-like percentage")
        for line in change:
            self.assertNotIn("(early, not like for like)", line)

    def test_owner_feedback_2026_10_12_hero_and_comparison(self):
        html = compose(self._with_prior(14))["html"]
        # One short line per number, coloured by direction.
        self.assertRegex(html, r'data-alt="change-(up|down)">\u25b2|data-alt="change-(up|down)">\u25bc')
        self.assertRegex(html, r"\d+% vs last week")
        # The hero figure is plain bold text, never a link.
        self.assertNotRegex(html, r'data-alt="stat-pair"><a')
        self.assertIn("See the data", html)
        # Caveats once.
        self.assertLessEqual(html.count("provisional"), 1)
        self.assertNotIn("not like for like)", html)


if __name__ == "__main__":
    unittest.main()
