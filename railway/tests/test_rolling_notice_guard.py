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


    def test_two_sites_filed_together_are_not_mistaken_for_a_daily_repeat(self):
        norfolk = notice(company_name="Acme Corp", layoff_date="2026-12-29")
        stored = [notice(company_name="Acme Corp", layoff_date="2026-12-28")]
        kept, dropped = guard.drop_rolling_repeats([norfolk], TODAY, lambda c, s: stored)
        self.assertEqual((len(kept), dropped), (1, []))

    def test_old_copies_on_other_days_do_not_count_as_a_daily_pattern(self):
        stored = [stored_haynes("2026-10-31"), stored_haynes("2026-11-30"), stored_haynes("2026-12-10")]
        kept, dropped = guard.drop_rolling_repeats([notice()], TODAY, lambda c, s: stored)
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
