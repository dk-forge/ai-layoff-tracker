"""The WARN relay: scraped from a US address, posted from the whitelisted one.

From 2026-09-16 the import ran on a European VPS and 18 US state registers
refused it. warn_relay.py lets a US-hosted job scrape and the VPS job post.
These tests hold the two promises that make that safe: an accepted relay
REPLACES the three US scrape seams (nothing is fetched twice), and anything
less than a fresh, matching relay falls back to scraping locally, which is the
behaviour the relay replaced. No network: every seam and every host call is a
stub.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import warn_relay  # noqa: E402


def _e(state, company, jobs=50, date="2026-09-01"):
    return {"source_type": "warn", "source_name": f"{state} WARN notice",
            "verification_level": "warn", "company_name": company, "ticker": None,
            "job_count": jobs, "layoff_date": date, "industry": None,
            "country": "United States", "state": state, "roles": None,
            "excerpt": "x", "source_url": "https://example.gov/warn"}


class ScrapeAndLoad(unittest.TestCase):
    def _doc(self, **over):
        doc = {"v": warn_relay.VERSION,
               "params": {"states": ["all"], "min_employees": 0, "start_date": ""},
               "generic": [_e("OR", "A")], "custom": [_e("FL", "B")],
               "custom_unreachable": {"MA": "refused"},
               "new": {"NM": {"entries": [_e("NM", "C")], "error": None},
                       "KS": {"entries": [], "error": "boom"}},
               "scraped_at": 1_000_000}
        doc.update(over)
        return doc

    def _write(self, doc):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as fh:
            json.dump(doc, fh)
        self.addCleanup(os.remove, path)
        return path

    def test_scrape_carries_all_three_seams_and_their_side_channels(self):
        import sources.warn_custom as wc

        def fake_custom(states):
            wc.SOURCE_UNREACHABLE["MA"] = "refused"
            return [_e("FL", "B")]

        def ks():
            raise ValueError("boom")

        with mock.patch("sources.warn.pull_warn", return_value=[_e("OR", "A")]), \
             mock.patch.object(wc, "pull_warn_custom", side_effect=fake_custom), \
             mock.patch("sources.warn_new_states.NEW_CUSTOM_STATES",
                        {"NM": lambda: [_e("NM", "C")], "KS": ks}):
            doc = warn_relay.scrape(["all"], now=lambda: 1_000_000)
        wc.SOURCE_UNREACHABLE.clear()
        self.assertEqual(json.loads(json.dumps(doc)), self._doc())

    def test_a_fresh_matching_relay_is_accepted(self):
        doc = warn_relay.load(self._write(self._doc()), ["all"], now=lambda: 1_000_600)
        self.assertEqual(doc["generic"][0]["state"], "OR")

    def test_everything_else_falls_back_to_a_local_scrape(self):
        now = lambda: 1_000_600  # noqa: E731
        self.assertIsNone(warn_relay.load("", ["all"], now=now))
        self.assertIsNone(warn_relay.load("/nonexistent/relay.json", ["all"], now=now))
        self.assertIsNone(warn_relay.load(self._write(self._doc(v=99)), ["all"], now=now))
        self.assertIsNone(warn_relay.load(self._write(self._doc()), ["CA"], now=now))
        self.assertIsNone(warn_relay.load(self._write(self._doc()), ["all"], 50, now=now))
        self.assertIsNone(warn_relay.load(
            self._write(self._doc()), ["all"],
            now=lambda: 1_000_000 + warn_relay.MAX_AGE_SECONDS + 1))
        self.assertIsNone(warn_relay.load(self._write(self._doc(generic=None)), ["all"], now=now))
        bad = self._write(self._doc())
        with open(bad, "w") as fh:
            fh.write("<html>One moment, please</html>")
        self.assertIsNone(warn_relay.load(bad, ["all"], now=now))


class MississippiDates(unittest.TestCase):
    def test_legacy_pdf_padding_does_not_remove_a_blank_logical_cell(self):
        from sources import warn_new_states as wn
        fields = ["", "Example Co\nJackson (Hinds)", "Central", "123", "456",
                  "Layoff", "75", "12/20/2026", "Restructuring"]
        padded = [cell for value in fields for cell in (value, None, " ")]
        self.assertEqual(wn._ms_columns(padded), fields)

    def test_blank_cells_do_not_shift_employer_or_count(self):
        from sources import warn_new_states as wn
        landing = mock.Mock(text='<a href="/media/1/warn.pdf">Notices</a>')
        pdf = mock.Mock(status_code=200, content=b"%PDF")
        for employer in (["Example Co\nJackson (Hinds)"], ["Example Co", "Jackson", "Hinds"]):
            for blank in (0, 1, -3):
                row = ["11/18/2026", *employer, "Central", "123", "456", "Layoff",
                       "75", "12/20/2026", "Restructuring"]
                row[blank] = None
                with self.subTest(employer=employer, blank=blank), \
                     mock.patch.object(wn.blog_reads, "get", side_effect=[landing, pdf]), \
                     mock.patch.object(wn, "_pdf_tables", return_value=[[row]]), \
                     mock.patch.object(wn, "llm_count_from_text", return_value=99) as fallback:
                    events = wn.fetch_ms()
                    fallback.assert_not_called()
                    if blank == 0:
                        event, = events
                        self.assertEqual(event["company_name"], "Example Co")
                        self.assertIsNone(event.get("announcement_date"))
                        self.assertEqual(event["layoff_date"], "2026-12-20")
                    else:
                        self.assertEqual(events, [])

    def test_notice_and_action_dates_stay_separate_in_both_grids(self):
        from sources import warn_new_states as wn
        landing = mock.Mock(text='<a href="/media/1/warn.pdf">Notices</a>')
        pdf = mock.Mock(status_code=200, content=b"%PDF")
        for employer in (["Example Co\nJackson (Hinds)"], ["Example Co", "Jackson", "Hinds"]):
            for notice, expected in (("11/18/2026", "2026-11-18"),
                                     ("02/30/2026", None), ("01/04/2027", None)):
                row = [notice, *employer, "Central", "123", "456", "Layoff",
                       "75", "12/20/2026", "Restructuring"]
                with self.subTest(employer=employer, notice=notice), \
                     mock.patch.object(wn.blog_reads, "get", side_effect=[landing, pdf]), \
                     mock.patch.object(wn, "_pdf_tables", return_value=[[row]]):
                    event, = wn.fetch_ms()
                    self.assertEqual(event["layoff_date"], "2026-12-20")
                    self.assertEqual(event.get("announcement_date"), expected)


class ImportUsesTheRelay(unittest.TestCase):
    """warn_import.main() with a relay must not call a single US scraper."""

    def test_ms_announced_outage_is_distinct_from_a_missing_listing(self):
        from sources import warn_new_states as wn
        with mock.patch.object(wn.blog_reads, "get") as get:
            get.return_value.text = "<font>MDES Services are Offline</font>"
            with self.assertRaisesRegex(RuntimeError, "MDES Services are Offline"):
                wn.fetch_ms()
            get.return_value.text = "<title>Important Update</title>"
            self.assertEqual(wn.fetch_ms(), [])
            get.return_value.text = 'MDES Services are Offline <a href="/media/1/warn.pdf">WARN</a>'
            get.return_value.status_code = 404
            wn.fetch_ms()
            self.assertTrue(get.call_args.args[0].endswith("warn.pdf"))

    def test_relay_replaces_the_scrape_and_reaches_bulk(self):
        import warn_import as wi
        import sources.warn_custom as wc
        import sources.warn_new_states as wn
        doc = ScrapeAndLoad()._doc()
        doc["new"]["MS"] = {"entries": [], "error": "MDES Services are Offline"}
        posted = []

        def never(*a, **k):
            raise AssertionError("a US scraper ran although a relay was accepted")

        def fake_bulk(entries):
            posted.extend(entries)
            return len(entries)

        notes = []
        env = {"WARN_STATES": "all", "WARN_RELAY_FILE": "relay.json",
               "WARN_SKIP_QUEBEC": "1", "WARN_SKIP_WUP_MAZOWIECKIE": "1",
               "WP_SITE_URL": "https://example.invalid", "WP_API_KEY": "k"}
        with mock.patch.dict(os.environ, env), \
             mock.patch.object(wi.warn_relay, "load", return_value=doc), \
             mock.patch.object(wi, "pull_warn", side_effect=never), \
             mock.patch.object(wi, "pull_warn_custom", side_effect=never), \
             mock.patch.object(wn, "NEW_CUSTOM_STATES", {"NM": never, "KS": never, "MS": never}), \
             mock.patch.object(wi, "report_source_health",
                               side_effect=lambda *a, **k: notes.append(a) or True), \
             mock.patch.object(wi, "post_bulk", side_effect=fake_bulk), \
             mock.patch.object(wi, "db_frontier_dates", return_value={}), \
             mock.patch.object(wi, "load_state_baselines", return_value={}), \
             mock.patch.object(wi, "save_state_baselines"), \
             mock.patch.object(wi, "assess_state_freshness", return_value=({}, [], [])), \
             mock.patch.object(wi.source_freshness, "save_ledger", create=True), \
             mock.patch.object(wi.source_alert, "announce", create=True, return_value=None), \
             mock.patch.object(wc, "tx_workbook_supplement",
                               side_effect=lambda c: list(c) + [_e("TX", "T")]), \
             mock.patch.object(wi, "requests"):
            try:
                wi.main()
            except SystemExit as exc:
                self.assertIn(exc.code, (0, None))
        self.assertEqual(sorted(e["company_name"] for e in posted), ["A", "B", "C", "T"])
        self.assertEqual(wc.SOURCE_UNREACHABLE.get("MA"), "refused")
        wc.SOURCE_UNREACHABLE.clear()
        # KS raised in the relay: it must still read as an ERRORED new-state.
        joined = " ".join(str(n) for n in notes)
        self.assertIn("KS", joined)
        health = next(n for n in notes if n[0] == "warn_custom_states")
        self.assertEqual(health[1], "degraded")
        self.assertIn("MS=0", health[3])
        self.assertIn("MDES Services are Offline", health[3])
        self.assertIn("likely site drift: KS", health[3])


if __name__ == "__main__":
    unittest.main()
