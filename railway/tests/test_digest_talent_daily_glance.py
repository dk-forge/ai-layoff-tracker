"""Owner asks on the talent daily (2026-11-06).

1. A glance box at the top: hiring signals N, employer-activity signals M,
   the biggest announced plan, the leading region.
2. The three types defined right under it, one line each, so "7 vs 2"
   cannot be misread.
3. "Reported signals, most not independently verified" sits next to the box,
   not at the bottom.
4. Up to 10 hiring signals in the compact list, then "N featured, see all M".
5. The context line reads "Separately, M employer-activity signals from E
   employers."
6. No duplicate date line: the window is stated once, in the glance heading.
The subject format is unchanged.

Driven through the PHP harness. Without php on PATH these SKIP (UNKNOWN).
"""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))

from test_digest_talent_briefing import PHP, compose  # noqa: E402
from test_digest_talent_daily_human_first import fixture, sig  # noqa: E402

LINE = r"^  \S.*: .*(?:announced plan|since our last scan.*) · .*$"


def big_fixture(n_plans=8, n_listings=6):
    fx = fixture()
    rows = fx["talent_q"]["rows"]
    for i in range(n_plans):
        # Above the 25-role feature bar (owner review 2026-11-12).
        rows.append(sig(100 + i, f"Plan{i}", "DE", 100 + i, source="Handelsblatt"))
    for i in range(n_listings):
        rows.append(sig(200 + i, f"List{i}", "US", 2 + i, board="Lever job board"))
    hiring = sum(1 for r in rows if r["signal_direction"] == "hiring")
    by_country = {}
    for r in rows:
        if r["country"]:
            by_country[r["country"]] = by_country.get(r["country"], 0) + 1
    for agg in (fx["talent"], fx["talent_ytd"], fx["talent_geo"]):
        agg["total"] = len(rows)
        agg["companies"] = len(rows)
        agg["by_direction"] = [{"k": "hiring", "n": str(hiring)},
                               {"k": "neutral", "n": str(len(rows) - hiring)}]
        agg["by_country"] = [{"k": k, "n": str(v)} for k, v in by_country.items()]
        agg["stated_headcount"] = sum(1 for r in rows if r["headcount"])
    fx["talent_q"]["total"] = len(rows)
    return fx


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class Glance(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.out = compose(fixture())
        cls.text = cls.out["text"]
        cls.html = cls.out["html"]

    def test_glance_has_three_facts_and_method_keeps_the_count_basis(self):
        self.assertIn('data-alt="glance"', self.html)
        head = self.text.split("\nAnnounced hiring plans\n", 1)[0]
        self.assertIn("At a glance (Nov 2-3)", head)
        self.assertIn("Hiring signals: 7", head)
        self.assertIn("Jobs open on employer career pages: not available", head)
        method = self.text.split("How we count\n", 1)[1]
        # Reworded 2026-11-12: each number says what it is, and they add up.
        self.assertIn("All signals: 9 = 7 about hiring + 2 other employer news", method)
        self.assertIn("Hiring: 7 (4 announced plans, 3 job-board changes)", method)
        self.assertIn("Other employer news: 2 (funding, leadership, sites and pay, from 2 employers; not hiring counts)", method)
        self.assertIn("Biggest announced plan: Cohere, 1,500 roles in Toronto, Canada (one report: MobileSyrup)", head)
        self.assertIn("Leading region: North America, 4 signals", method)

    def test_three_types_defined_under_the_box(self):
        head = self.text.split("How we count\n", 1)[1]
        for line in ("Announced plans are roles an employer or report says it will add; job-board changes are net new open roles on an employer's own careers board since our last scan.",):
            self.assertIn(line, head)
        self.assertLess(head.index("Leading region"), head.index("job-board changes are net new"))

    def test_reported_signals_note_is_by_the_box_not_the_bottom(self):
        head = self.text.split("Announced hiring plans\n", 1)[0]
        self.assertIn("Reported signals: most are not independently verified.", head)
        self.assertNotIn("not independently verified", self.text.split("\nNotes\n", 1)[1])

    def test_employer_activity_said_once_in_the_glance(self):
        self.assertEqual(len(re.findall(r"(?i)other employer news: \d", self.text)), 1, self.text)
        self.assertNotIn("Separately,", self.text)
        self.assertNotIn("In context:", self.text)

    def test_window_is_stated_once(self):
        self.assertNotIn('data-alt="dateline"', self.html)
        self.assertNotIn("Latest hiring signals", self.text)
        self.assertEqual(self.text.count("(Nov 2-3)"), 1)

    def test_subject_carries_no_single_source_figure(self):
        # 2026-11-12: Cohere's 1,500 is one report (MobileSyrup), so the
        # subject names employers and no figure (test_digest_talent_daily_2026_11_12).
        self.assertEqual(self.out["metric"], "Who's hiring: Cohere, Tower, Applegreen + 4 more")

    def test_all_shown_says_see_all(self):
        # Mondial Relay states no roles, so it is counted and not featured.
        self.assertIn("See all 4 hiring plans", self.text)
        self.assertIn("See all 3 job-board changes", self.text)

    def test_house_style(self):
        self.assertNotRegex(self.text + self.html, "[–—]")


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class OwnerReview20261201Round3(unittest.TestCase):
    """Owner review of the 14:37 test: links land on the filtered view, the
    method link opens the methodology, no platform names, hiring by region,
    and How we count is the last block."""

    def setUp(self):
        self.out = compose(big_fixture())
        self.html, self.text = self.out["html"], self.out["text"]

    def test_see_all_links_land_on_the_filtered_tracker_view(self):
        urls = re.findall(r"See all \d+ [a-z -]+: (\S+)", self.text)
        self.assertEqual(len(urls), 2, urls)
        for u in urls:
            self.assertIn("direction=hiring", u)
            self.assertTrue(u.endswith("#tit-active"), u)

    def test_method_link_opens_the_methodology_and_is_last(self):
        self.assertIn("/talent-intelligence-tracker/methodology/", self.html)
        self.assertGreater(self.html.index("How we count"), self.html.index("Explore every signal"))
        self.assertTrue(self.html.rstrip().endswith("</ul>"))

    def test_no_job_board_platform_names_in_the_html(self):
        for name in ("Lever", "Ashby", "Greenhouse"):
            self.assertNotIn(name, self.html)
        self.assertIn("View jobs", self.html)

    def test_hiring_signals_are_broken_down_by_region_in_the_glance(self):
        head = self.html.split("Hiring signals by region", 1)[1].split("Reported signals", 1)[0]
        self.assertIn('data-alt="label', head)
        self.assertNotIn("Where the signals are", self.html)

    def test_plans_start_with_the_largest(self):
        plans = self.text.split("\nAnnounced hiring plans\n", 1)[1].split("See all", 1)[0]
        sizes = [int(x.replace(",", "")) for x in re.findall(r": ([\d,]+) roles, announced plan", plans)]
        self.assertEqual(sizes[0], max(sizes), sizes)


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class TenFeatured(unittest.TestCase):

    def test_up_to_ten_lines_and_featured_count(self):
        text = compose(big_fixture())["text"]
        lines = re.findall(LINE, text, re.M)
        # Ten plans and eight job-board lines (DK 2026-12-01), each with its own "See all".
        self.assertEqual(len(lines), 18, lines)
        self.assertEqual(text.count("See all"), 2)


if __name__ == "__main__":
    unittest.main()
