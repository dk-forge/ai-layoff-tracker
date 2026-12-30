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

    def test_weekly_window_catches_oracle_and_dateless_is_separate(self):
        rows = [row(70257, "Oracle", 21000, "2026-04-06", "Multiple countries"),
                row(178693, "Oracle", 12000, "2026-08-17", "India"),
                row(178965, "Oracle", 10000, "", "India")]
        self.assertEqual(p.scan(rows, judged=set()), [])
        self.assertEqual(len(p.scan(rows, 365, judged=set())), 1)
        self.assertEqual(len(p.scan(rows, dateless=True, judged=set())), 2)

    def test_judged_pair_does_not_come_back(self):
        rows = [row(1, "Acme", 7000, "2026-12-01"), row(2, "Acme", 4000, "2026-12-02")]
        self.assertEqual(len(p.scan(rows, judged=set())), 1)
        self.assertEqual(p.scan(rows, judged={("2", "1")}), [])

    def test_unsure_and_partial_without_overlap_stay_in_the_list(self):
        import json, os, tempfile
        path = os.path.join(tempfile.mkdtemp(), "v.json")
        with open(path, "w") as fh:
            json.dump([{"small": 1, "big": 2, "verdict": "unsure"},
                       {"small": 3, "big": 4, "verdict": "partly_inside", "overlap": 0},
                       {"small": 5, "big": 6, "verdict": "partly_inside", "overlap": 1600},
                       {"small": 7, "big": 8, "verdict": "separate"}], fh)
        self.assertEqual(p.load_judged(path), {("5", "6"), ("7", "8")})

    def test_non_latin_and_accented_names_keep_their_identity(self):
        self.assertEqual(p.name_key("株式会社トヨタ"), "株式会社トヨタ")
        self.assertEqual(p.name_key("شركة النور"), "شركة النور")
        self.assertEqual(p.name_key("Société Générale"), "société générale")
        a = row(1, "株式会社トヨタ", 7000, "2026-12-01")
        b = row(2, "株式会社トヨタ", 4000, "2026-12-02")
        self.assertEqual(len(p.scan([a, b], judged=set())), 1)

    def test_different_non_latin_employers_are_not_matched(self):
        a = row(1, "株式会社トヨタ", 7000, "2026-12-01")
        b = row(2, "株式会社ホンダ", 4000, "2026-12-02")
        self.assertEqual(p.scan([a, b], judged=set()), [])

    def test_daily_list_is_capped_largest_effect_first(self):
        found = [{"small": row(i, "A", 100 + i, "2026-12-01"), "big": row(0, "A", 9999, "2026-12-01")}
                 for i in range(1, 15)]
        shown, more = p.capped(found)
        self.assertEqual(len(shown), 10)
        self.assertEqual(more, 4)
        self.assertEqual(shown[0]["small"]["id"], 14)

    def test_weekly_report_prints_dateless_pairs_it_counts(self):
        import io, contextlib
        rows = [row(1, "Acme", 7000, "2026-12-01"), row(2, "Acme", 4000, "")]
        orig = p.dss.fetch_top_rows
        p.dss.fetch_top_rows = lambda top=None: (rows, True)
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                p.main(["--weekly"])
        finally:
            p.dss.fetch_top_rows = orig
        self.assertIn("flagged 0 + 1 dateless", buf.getvalue())
        self.assertIn("2 Acme 4,000 inside? 1 Acme 7,000", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
