"""WARN-vs-total candidate finder: finds the 28 Dec 2026 shapes, edits nothing."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from warn_total_pairs import company_word, find_pairs  # noqa: E402


def row(i, company, jobs, src, eff, notice="", announced=False):
    return {"id": i, "company_name": company, "job_count": jobs, "source_type": src,
            "layoff_date": eff, "announcement_date": notice, "announced": announced}


class WarnTotalPairs(unittest.TestCase):
    def test_florida_notices_beside_a_news_total_are_a_candidate(self):
        rows = [row(1, "Spirit Airlines", 4000, "news", "2026-05-05"),
                row(2, "Spirit Airlines", 2529, "warn", "2026-05-02"),
                row(3, "Spirit Airlines", 1528, "warn", "2026-05-02")]
        pair = find_pairs(rows)[0]
        self.assertEqual((pair["total_id"], pair["warn_ids"], pair["max_overlap"]), (1, [2, 3], 4000))

    def test_a_notice_dated_two_days_after_the_announcement_matches(self):
        rows = [row(1, "Meta AI", 8000, "news", "2026-05-20"),
                row(2, "Meta Platforms, Inc.", 2212, "warn", "2026-07-22", notice="2026-05-22")]
        self.assertEqual(find_pairs(rows)[0]["warn_ids"], [2])

    def test_a_notice_far_from_the_announcement_does_not_match(self):
        rows = [row(1, "Acme", 2000, "news", "2026-03-01"),
                row(2, "Acme", 900, "warn", "2026-11-30", notice="2026-10-01")]
        self.assertEqual(find_pairs(rows), [])

    def test_a_notice_larger_than_the_total_is_not_part_of_it(self):
        rows = [row(1, "Acme", 600, "news", "2026-03-01"), row(2, "Acme", 900, "warn", "2026-03-10")]
        self.assertEqual(find_pairs(rows), [])

    def test_announced_tier_rows_are_left_out(self):
        rows = [row(1, "Acme", 3000, "news", "2026-03-01", announced=True),
                row(2, "Acme", 900, "warn", "2026-03-10")]
        self.assertEqual(find_pairs(rows), [])

    def test_a_december_total_matches_a_notice_effective_in_january(self):
        rows = [row(1, "Acme", 2000, "news", "2026-12-20"),
                row(2, "Acme", 900, "warn", "2027-01-15", notice="2026-12-22")]
        self.assertEqual(find_pairs(rows, year=2026)[0]["warn_ids"], [2])

    def test_only_totals_of_the_requested_year_are_judged(self):
        rows = [row(1, "Acme", 2000, "news", "2027-01-05"), row(2, "Acme", 900, "warn", "2027-01-15")]
        self.assertEqual(find_pairs(rows, year=2026), [])

    def test_the_rows_are_never_changed(self):
        rows = [row(1, "Acme", 2000, "news", "2026-03-01"), row(2, "Acme", 900, "warn", "2026-03-10")]
        before = [dict(r) for r in rows]
        find_pairs(rows)
        self.assertEqual(rows, before)

    def test_company_word_ignores_suffixes_and_brackets(self):
        self.assertEqual(company_word("The Goodyear Tire & Rubber Company"), "goodyear")
        self.assertEqual(company_word("Cepheid (Remote)"), "cepheid")


if __name__ == "__main__":
    unittest.main()
