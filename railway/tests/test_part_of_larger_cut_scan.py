import unittest
import part_of_larger_cut_scan as p


def row(i, company, n, date, country="Japan", st="news"):
    return {"id": i, "company_name": company, "job_count": n, "layoff_date": date,
            "country": country, "source_type": st}


class PartOfLargerCut(unittest.TestCase):
    def test_ueno_pattern_is_flagged(self):
        found = p.scan([row(183244, "Ueno Bank", 7000, "2026-12-01", "Multiple countries"),
                        row(188630, "Ueno Bank Ltd", 4000, "2026-12-05", "Paraguay")])
        self.assertEqual([(f["small"]["id"], f["big"]["id"]) for f in found], [(188630, 183244)])

    def test_distant_dates_or_other_company_not_flagged(self):
        self.assertEqual(p.scan([row(1, "Acme", 7000, "2026-01-01"), row(2, "Acme", 4000, "2026-12-01")]), [])
        self.assertEqual(p.scan([row(1, "Acme", 7000, "2026-12-01"), row(2, "Zed", 4000, "2026-12-01")]), [])

    def test_warn_pairs_and_near_equal_counts_not_flagged(self):
        self.assertEqual(p.scan([row(1, "Acme", 700, "2026-12-01", st="warn"),
                                 row(2, "Acme", 400, "2026-12-02", st="warn")]), [])
        self.assertEqual(p.scan([row(1, "Acme", 1000, "2026-12-01"), row(2, "Acme", 990, "2026-12-01")]), [])


if __name__ == "__main__":
    unittest.main()
