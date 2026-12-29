import datetime
import unittest

import rolling_notice_guard as guard

TODAY = datetime.date(2026, 12, 29)


def notice(**changes):
    row = {"source_type": "warn", "company_name": "Haynes Furniture Company Inc.", "state": "VA",
           "job_count": 83, "layoff_date": "2026-12-29", "announcement_date": "2026-10-30",
           "source_url": "https://www.virginiaworks.gov/warn-notices"}
    row.update(changes)
    return row


def stored_haynes(day):
    return notice(layoff_date=day)


class RollingNoticeGuard(unittest.TestCase):

    def test_todays_copy_of_a_notice_stored_under_an_earlier_date_is_dropped(self):
        stored = [stored_haynes("2026-12-26"), stored_haynes("2026-12-27"), stored_haynes("2026-12-28")]
        kept, dropped = guard.drop_rolling_repeats([notice()], TODAY, lambda c, s: stored)
        self.assertEqual(kept, [])
        self.assertEqual(len(dropped), 1)


    def test_one_stored_copy_is_not_enough_for_a_source_not_known_to_redate(self):
        # NY lists real notices under two effective dates (Mezz57th, 7 and 23 Dec 2026).
        ny = dict(source_url="https://dol.ny.gov/warn-dashboard", company_name="Mezz57th, LLC", state="NY", job_count=71,
                  announcement_date="2026-09-08")
        stored = [notice(layoff_date="2026-12-07", **ny)]
        kept, dropped = guard.drop_rolling_repeats([notice(**ny)], TODAY, lambda c, s: stored)
        self.assertEqual((len(kept), dropped), (1, []))

    def test_an_uncertain_repeat_is_logged_not_silent(self):
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            guard.drop_rolling_repeats([notice(source_url="https://dol.ny.gov/warn-dashboard")], TODAY,
                                       lambda c, s: [notice(layoff_date="2026-12-07", source_url="https://dol.ny.gov/warn-dashboard")])
        self.assertIn("possible repeat KEPT", buf.getvalue())

    def test_the_first_repeat_is_dropped_once_one_copy_is_stored(self):
        # 29 Dec 2026: only the keeper (182889) was stored after the clean-up and the
        # guard, which then waited for three copies, let one more Haynes row through.
        stored = [stored_haynes("2026-10-31")]
        kept, dropped = guard.drop_rolling_repeats([notice()], TODAY, lambda c, s: stored)
        self.assertEqual((kept, len(dropped)), ([], 1))

    def test_a_second_site_of_the_same_company_is_a_separate_layoff(self):
        norfolk = notice(excerpt="Layoff at Haynes Furniture Company Inc. in Norfolk VA. 83 employees affected.")
        stored = [notice(layoff_date="2026-12-28",
                         excerpt="Layoff at Haynes Furniture Company Inc. in Virginia Beach VA. 83 employees affected.")]
        kept, dropped = guard.drop_rolling_repeats([norfolk], TODAY, lambda c, s: stored)
        self.assertEqual((len(kept), dropped), (1, []))

    def test_the_real_haynes_rows_189299_and_182889_are_a_repeat(self):
        # Verbatim excerpts of the two live rows (29 Dec 2026): the older one stored a shorter site name.
        old = notice(layoff_date="2026-10-31",
                     excerpt="Layoff at Haynes Furniture Company Inc. in Virginia VA. 83 employees affected, effective 2026-10-31. Filed under the VA WARN Act.")
        new = notice(excerpt="Layoff at Haynes Furniture Company Inc. in Virginia Beach VA. 83 employees affected, effective 2026-12-29. Filed under the VA WARN Act.")
        kept, dropped = guard.drop_rolling_repeats([new], TODAY, lambda c, s: [old])
        self.assertEqual((kept, len(dropped)), ([], 1))

    def test_the_first_copy_still_counts_after_60_days_for_a_known_redating_source(self):
        # Keeper 182889 is dated 2026-10-31: day 61 is 31 Dec 2026, and the notice is still re-dated daily.
        stored = [stored_haynes("2026-10-31")]
        for offset in range(0, 120):
            day = datetime.date(2026, 12, 29) + datetime.timedelta(days=offset)
            kept, dropped = guard.drop_rolling_repeats([notice(layoff_date=day.isoformat())], day, lambda c, s: stored)
            self.assertEqual((kept, len(dropped)), ([], 1), day)

    def test_the_same_site_under_another_date_is_a_repeat(self):
        text = "Layoff at Haynes Furniture Company Inc. in Virginia Beach VA. 83 employees affected."
        stored = [notice(layoff_date="2026-12-28", excerpt=text)]
        kept, dropped = guard.drop_rolling_repeats([notice(excerpt=text)], TODAY, lambda c, s: stored)
        self.assertEqual((kept, len(dropped)), ([], 1))

    def test_the_proof_outlives_the_suppression_across_weeks_of_daily_runs(self):
        stored = [stored_haynes("2026-12-26"), stored_haynes("2026-12-27"), stored_haynes("2026-12-28")]
        for offset in range(0, 40):
            day = TODAY + datetime.timedelta(days=offset)
            repeat = notice(layoff_date=day.isoformat())
            kept, dropped = guard.drop_rolling_repeats([repeat], day, lambda c, s: stored)
            self.assertEqual((kept, len(dropped)), ([], 1), day)

    def test_copies_older_than_the_evidence_window_do_not_count_for_other_sources(self):
        other = dict(source_url="https://example.gov/warn")
        stored = [notice(layoff_date=d, **other) for d in ("2026-09-01", "2026-09-15", "2026-10-01")]  # all older than 60 days
        kept, dropped = guard.drop_rolling_repeats([notice(**other)], TODAY, lambda c, s: stored)
        self.assertEqual((len(kept), dropped), (1, []))

    def test_a_notice_never_seen_before_is_kept(self):
        kept, dropped = guard.drop_rolling_repeats([notice()], TODAY, lambda c, s: [])
        self.assertEqual((len(kept), dropped), (1, []))


    def test_a_different_job_count_or_filing_date_is_a_different_notice(self):
        stored = [stored_haynes("2026-12-26"), stored_haynes("2026-12-27"), stored_haynes("2026-12-28")]
        for change in ({"job_count": 90}, {"announcement_date": "2026-11-15"}):
            kept, dropped = guard.drop_rolling_repeats([notice(**change)], TODAY, lambda c, s: stored)
            self.assertEqual((len(kept), dropped), (1, []))


    def test_the_same_effective_date_is_left_to_the_normal_dedup(self):
        stored = [stored_haynes("2026-12-29")]
        kept, dropped = guard.drop_rolling_repeats([notice()], TODAY, lambda c, s: stored)
        self.assertEqual((len(kept), dropped), (1, []))


    def test_multi_site_notices_with_identical_dates_are_not_touched(self):
        sites = [notice(company_name="Constellis, LLC", state="CA", job_count=5, layoff_date="2026-10-31",
                        announcement_date="2026-09-29", source_url="https://edd.ca.gov/x.xlsx") for _ in range(28)]
        reads = []
        kept, dropped = guard.drop_rolling_repeats(sites, TODAY, lambda c, s: reads.append(c) or [])
        self.assertEqual((len(kept), dropped, reads), (28, [], []))


    def test_an_ordinary_notice_far_from_today_is_never_looked_up(self):
        reads = []
        entry = notice(layoff_date="2027-02-15")
        kept, _ = guard.drop_rolling_repeats([entry], TODAY, lambda c, s: reads.append(c) or [])
        self.assertEqual((kept, reads), ([entry], []))


    def test_a_failed_read_keeps_the_notice(self):
        def broken(company, state):
            raise OSError("down")
        kept, dropped = guard.drop_rolling_repeats([notice()], TODAY, broken)
        self.assertEqual((len(kept), dropped), (1, []))


    def test_each_company_is_read_once_per_run(self):
        reads = []
        entries = [notice(job_count=83), notice(job_count=84)]
        guard.drop_rolling_repeats(entries, TODAY, lambda c, s: reads.append(c) or [])
        self.assertEqual(len(reads), 1)
