"""A state list that changes a count in place updates the stored row; nothing else does.

Rows in the fixture are verbatim copies of live rows read on 29 Dec 2026 (Host International
Orlando 92/117/122, Freight Handlers Lakeland, Virginia notices with a count nudged by 1 to 5).
"""
import copy
import json
import os
import unittest

import warn_count_update as wcu

FIX = json.load(open(os.path.join(os.path.dirname(__file__), "fixtures", "warn_count_update_live_rows.json")))


def row(i):
    return copy.deepcopy(FIX[str(i)])


def entry_from(i, **changes):
    e = row(i)
    e.pop("id", None)
    e.update(changes)
    return e


def fetcher(*ids):
    return lambda company, state: [row(i) for i in ids]


class CountUpdate(unittest.TestCase):

    def test_host_international_count_change_updates_the_one_stored_row(self):
        # Stored: only the 117 row. The Florida list now says 122 for the same site and effective date.
        kept, updates, notes = wcu.plan_count_updates([entry_from(189302)], fetcher(179083))
        self.assertEqual(kept, [])
        self.assertEqual([(u["id"], u["old_count"], u["new_count"]) for u in updates], [(179083, 117, 122)])

    def test_host_with_three_stored_rows_changes_nothing_and_says_so(self):
        kept, updates, notes = wcu.plan_count_updates([entry_from(189302)], fetcher(136261, 179083, 189302))
        self.assertEqual((len(kept), updates), (1, []))
        self.assertTrue(any("3 stored rows match" in n for n in notes))

    def test_freight_handlers_five_sites_are_never_merged(self):
        batch = [entry_from(133986), entry_from(133985, job_count=38), entry_from(133986, job_count=38)]
        kept, updates, notes = wcu.plan_count_updates(batch, fetcher(133985, 133986))
        self.assertEqual((len(kept), updates), (3, []))
        self.assertTrue(any("several entries for the same site" in n for n in notes))

    def test_a_single_freight_handlers_entry_with_two_stored_rows_changes_nothing(self):
        kept, updates, notes = wcu.plan_count_updates([entry_from(133986, job_count=39)], fetcher(133985, 133986))
        self.assertEqual((len(kept), updates), (1, []))

    def test_virginia_pairs_update_in_place(self):
        for newer, older in ((188607, 134421), (188606, 134280), (188610, 134969)):
            kept, updates, _ = wcu.plan_count_updates([entry_from(newer)], fetcher(older))
            self.assertEqual(kept, [], newer)
            self.assertEqual((updates[0]["id"], updates[0]["new_count"]), (older, row(newer)["job_count"]), newer)

    def test_the_effective_date_is_never_changed_and_the_old_values_are_logged(self):
        _, updates, _ = wcu.plan_count_updates([entry_from(188607)], fetcher(134421))
        reason = wcu.update_reason(updates[0], "2026-12-30")
        for text in ("117 -> 118", "effective 2026-07-14 unchanged", "virginiaworks.gov", "undo: edit job_count back to 117", "excerpt was reworded", "AND the excerpt's count back to 117"):
            self.assertIn(text, reason)

    def test_other_states_are_never_touched(self):
        ca = entry_from(188607, state="CA", source_url="https://edd.ca.gov/warn.xlsx")
        stored = lambda c, s: [dict(row(134421), state="CA", source_url="https://edd.ca.gov/warn.xlsx")]
        kept, updates, notes = wcu.plan_count_updates([ca], stored)
        self.assertEqual((len(kept), updates, notes), (1, [], []))

    def test_a_different_site_or_notice_date_is_a_different_notice(self):
        other_site = entry_from(188607, excerpt=row(188607)["excerpt"].replace("Henrico", "Norfolk"))
        other_notice = entry_from(188607, announcement_date="2026-06-01")
        for entry in (other_site, other_notice):
            kept, updates, _ = wcu.plan_count_updates([entry], fetcher(134421))
            self.assertEqual((len(kept), updates), (1, []))

    def test_a_row_corrected_by_hand_stays_pinned_and_the_new_count_is_held_back(self):
        # 117 -> 118 was applied (edited=1); the list now says 119. It must not become a second row.
        pinned = lambda company, state: [dict(row(134421), edited=1, job_count=118)]
        kept, updates, notes = wcu.plan_count_updates([entry_from(188607, job_count=119)], pinned)
        self.assertEqual((kept, updates), ([], []))
        self.assertTrue(any("PENDING FOR A PERSON" in n for n in notes))

    def test_the_excerpt_follows_the_amended_count(self):
        _, updates, _ = wcu.plan_count_updates([entry_from(188607)], fetcher(134421))
        self.assertIn("118 employees affected, effective 2026-07-14", updates[0]["new_excerpt"])
        self.assertNotIn("117", updates[0]["new_excerpt"])
        self.assertEqual(wcu.amended_excerpt("1,245 employees affected", 1245, 1255), "1,255 employees affected")
        self.assertIsNone(wcu.amended_excerpt("no count here", 117, 118))

    def test_an_updated_row_with_the_current_count_is_skipped_not_inserted_again(self):
        # Day 2 after an automatic update: the stored row is now edited=1 and carries the new count.
        updated = lambda company, state: [dict(row(134421), edited=1, job_count=118)]
        kept, updates, notes = wcu.plan_count_updates([entry_from(188607)], updated)
        self.assertEqual((kept, updates), ([], []))

    def test_a_sharp_change_is_logged_and_not_applied(self):
        kept, updates, notes = wcu.plan_count_updates([entry_from(188607, job_count=300)], fetcher(134421))
        self.assertEqual((len(kept), updates), (1, []))
        self.assertTrue(any("sharp change" in n for n in notes))

    def test_missing_site_or_dates_change_nothing(self):
        no_site = entry_from(188607, excerpt="Layoff at Hilex Poly Co. LLC. 118 employees affected.")
        no_dates = entry_from(188607, announcement_date="", layoff_date="")
        for entry in (no_site, no_dates):
            kept, updates, notes = wcu.plan_count_updates([entry], fetcher(134421))
            self.assertEqual((len(kept), updates), (1, []))
            self.assertTrue(notes)

    def test_the_same_count_is_already_stored_and_skipped(self):
        kept, updates, notes = wcu.plan_count_updates([entry_from(134421)], fetcher(134421))
        self.assertEqual((kept, updates), ([], []))

    def test_a_failed_read_keeps_the_entry(self):
        def boom(company, state):
            raise OSError("down")
        kept, updates, notes = wcu.plan_count_updates([entry_from(188607)], boom)
        self.assertEqual((len(kept), updates), (1, []))


if __name__ == "__main__":
    unittest.main()


class StoredRowsRead(unittest.TestCase):
    """The stored-rows read in warn_import follows pagination; a truncated read is inconclusive."""

    def _fetch_with_pages(self, pages, total):
        import warn_import

        class Resp:
            def __init__(self, data):
                self.status_code = 200
                self._data = data

            def json(self):
                return {"data": self._data, "total": total}

        seen = []

        def fake_get(url, params=None, **kw):
            seen.append(params["page"])
            return Resp(pages[params["page"] - 1])

        captured = {}

        def fake_plan(entries, fetch):
            captured["fetch"] = fetch
            return entries, [], []

        old = (warn_import.blog_reads.get, wcu.plan_count_updates, os.environ.get("WP_SITE_URL"))
        warn_import.blog_reads.get = fake_get
        wcu.plan_count_updates = fake_plan
        os.environ["WP_SITE_URL"] = "https://example.invalid/blog"
        try:
            warn_import._apply_count_updates([entry_from(188607)])
            return captured["fetch"]("Acme", "VA"), seen
        finally:
            warn_import.blog_reads.get, wcu.plan_count_updates = old[0], old[1]
            if old[2] is None:
                os.environ.pop("WP_SITE_URL", None)
            else:
                os.environ["WP_SITE_URL"] = old[2]

    def test_every_page_is_read(self):
        rows, seen = self._fetch_with_pages([[{"id": i} for i in range(100)], [{"id": 100}, {"id": 101}]], 102)
        self.assertEqual((len(rows), seen), (102, [1, 2]))

    def test_a_population_beyond_ten_pages_is_inconclusive(self):
        page = [{"id": i} for i in range(100)]
        with self.assertRaises(OSError):
            self._fetch_with_pages([page] * 12, 5000)


class EditPayload(unittest.TestCase):
    """In "on" mode the /edit call carries the count AND the excerpt, and a failed call keeps the entry."""

    def _run(self, ok):
        import warn_import
        sent = []

        class Resp:
            def __init__(self, status, body):
                self.status_code, self._body = status, body

            def json(self):
                return self._body

        def fake_post(url, json=None, headers=None, timeout=None):
            sent.append((url, json))
            return Resp(200, {"edited": [json["edits"][0]["id"]]}) if ok else Resp(500, {})

        real_plan = wcu.plan_count_updates

        def fake_plan(entries, fetch):
            _, updates, notes = real_plan(entries, fetcher(134421))
            return [], updates, notes

        saved = (warn_import.requests.post, wcu.plan_count_updates, dict(os.environ))
        warn_import.requests.post, wcu.plan_count_updates = fake_post, fake_plan
        os.environ.update({"WP_SITE_URL": "https://example.invalid/blog", "WP_API_KEY": "k", "WARN_COUNT_UPDATE": "on"})
        try:
            return warn_import._apply_count_updates([entry_from(188607)]), sent
        finally:
            warn_import.requests.post, wcu.plan_count_updates = saved[0], saved[1]
            os.environ.clear()
            os.environ.update(saved[2])

    def test_the_edit_carries_count_and_excerpt_and_drops_the_entry(self):
        out, sent = self._run(True)
        self.assertEqual(out, [])
        fields = sent[0][1]["edits"][0]["fields"]
        self.assertEqual(fields["job_count"], 118)
        self.assertIn("118 employees affected", fields["excerpt"])
        self.assertEqual(set(fields), {"job_count", "excerpt"})

    def test_an_unconfirmed_edit_holds_the_entry_back(self):
        # The edit may have committed before the reply was lost; forwarding the entry could add a duplicate row.
        import warn_import
        before = warn_import.FAILED_BATCHES
        out, sent = self._run(False)
        self.assertEqual(out, [])
        self.assertEqual(len(sent), 1)
        self.assertEqual(warn_import.FAILED_BATCHES, before + 1)  # shows in the run's terminal status
        warn_import.FAILED_BATCHES = before

    def test_a_confirmed_edit_is_not_a_failure(self):
        import warn_import
        before = warn_import.FAILED_BATCHES
        self._run(True)
        self.assertEqual(warn_import.FAILED_BATCHES, before)
