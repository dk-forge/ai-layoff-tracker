"""row_snapshot: a published total may move only by rows that can be named."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import row_snapshot as rs  # noqa: E402

P = {"from": "2026-01-01", "to": "2026-12-31", "stage": "verified", "date_basis": "notice"}


def row(jobs, d="2026-03-01", src="warn", co="Acme", st="CA"):
    return [jobs, d, d, src, co, st]


def snap(rows, excluded=(0, 0), params=P):
    jobs = sum(v[0] for v in rows.values()) - excluded[0]
    return {"params": dict(params), "rows": rows,
            "aggregate": {"jobs": jobs, "entries": len(rows) - excluded[1],
                          "excluded_jobs": excluded[0], "excluded_entries": excluded[1]}}


class Compare(unittest.TestCase):
    def test_added_row_explains_the_move(self):
        old = snap({"1": row(100)})
        new = snap({"1": row(100), "2": row(40, co="Beta")})
        c = rs.compare(old, new)
        self.assertEqual((c["agg_jobs"], c["row_jobs"], c["agg_entries"], c["row_entries"]), (40, 40, 1, 1))
        self.assertEqual(rs.unexplained(c), [])
        self.assertIn("2", c["added"])

    def test_changed_count_and_removed_row_are_explained(self):
        old = snap({"1": row(100), "2": row(50), "3": row(7)})
        new = snap({"1": row(130), "2": row(50)})
        c = rs.compare(old, new)
        self.assertEqual((c["agg_jobs"], c["row_jobs"]), (23, 23))
        self.assertEqual(rs.unexplained(c), [])
        self.assertEqual(set(c["changed"]), {"1"})
        self.assertEqual(set(c["removed"]), {"3"})

    def test_total_that_moves_without_rows_is_flagged(self):
        old = snap({"1": row(100)})
        new = snap({"1": row(100)})
        new["aggregate"]["jobs"] += 1446          # the 30 Dec shape: jobs up, no row differs
        c = rs.compare(old, new)
        self.assertTrue(rs.unexplained(c))
        self.assertEqual(c["unexplained_jobs"], 1446)

    def test_fold_between_counted_and_excluded_is_reported_not_flagged(self):
        old = snap({"1": row(100), "2": row(60)})
        new = snap({"1": row(100), "2": row(60)}, excluded=(60, 1))
        c = rs.compare(old, new)
        self.assertEqual(rs.unexplained(c), [])
        self.assertEqual((c["total_jobs"], c["fold_jobs"], c["fold_entries"]), (-60, 60, 1))
        self.assertIn("Dedup fold", rs.markdown({"s": c}))

    def test_rows_that_do_not_sum_to_their_own_aggregate_are_flagged(self):
        s = snap({"1": row(100)})
        s["aggregate"]["entries"] = 3
        self.assertTrue(rs.unexplained(rs.compare(None, s)))

    def test_basis_change_is_never_compared_like_for_like(self):
        old = snap({"1": row(100)})
        new = snap({"1": row(100)}, params=dict(P, stage="all"))
        c = rs.compare(old, new)
        self.assertNotIn("added", c)
        self.assertTrue(any("basis" in w for w in rs.unexplained(c)))

    def test_first_snapshot_with_consistent_rows_is_clean(self):
        self.assertEqual(rs.unexplained(rs.compare(None, snap({"1": row(5)}))), [])


class Run(unittest.TestCase):
    def test_unreadable_site_is_unknown_and_writes_nothing(self):
        def boom(params, cb):
            raise rs.Unreadable("503")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.json"
            p.write_text('{"keep":1}')
            code, msg = rs.run(p, {"a": P}, read=boom)
            self.assertEqual(code, 3)
            self.assertIn("UNKNOWN", msg)
            self.assertEqual(json.loads(p.read_text()), {"keep": 1})

    def test_second_run_compares_with_the_first_and_overwrites_one_file(self):
        reads = [snap({"1": row(100)}), snap({"1": row(100), "2": row(9)})]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.json"
            self.assertEqual(rs.run(p, {"a": P}, read=lambda *a: reads[0])[0], 0)
            code, md = rs.run(p, {"a": P}, read=lambda *a: reads[1])
            self.assertEqual(code, 0)
            self.assertIn("Added", md)
            self.assertEqual(list(Path(d).iterdir()), [p])
            self.assertEqual(len(json.loads(p.read_text())["slices"]["a"]["rows"]), 2)

    def test_unexplained_move_exits_2_but_still_records_the_reading(self):
        bad = snap({"1": row(100)})
        bad["aggregate"]["jobs"] += 5
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.json"
            rs.run(p, {"a": P}, read=lambda *a: snap({"1": row(100)}))
            self.assertEqual(rs.run(p, {"a": P}, read=lambda *a: bad)[0], 2)

    def test_slice_read_retries_when_the_aggregate_moves_midway(self):
        calls = {"agg": 0}
        aggs = [{"jobs": 1, "entries": 1, "excluded_jobs": 0, "excluded_entries": 0},
                {"jobs": 2, "entries": 1, "excluded_jobs": 0, "excluded_entries": 0}]
        orig_agg, orig_get = rs._aggregate, rs._get
        def fake_agg(params, cb):
            calls["agg"] += 1
            return aggs[0] if calls["agg"] == 1 else aggs[1]
        rs._aggregate = fake_agg
        rs._get = lambda *a, **k: {"total": 1, "data": [{"id": 1, "job_count": 2, "company_name": "A"}]}
        try:
            out = rs.read_slice(P, "cb", sleep=lambda s: None)
        finally:
            rs._aggregate, rs._get = orig_agg, orig_get
        self.assertEqual(out["aggregate"]["jobs"], 2)
        self.assertEqual(calls["agg"], 4)

    def test_every_observation_is_its_own_url(self):
        seen = []
        orig = rs._get
        def fake(path, params, cb, timeout=40):
            seen.append((path, tuple(sorted(params.items()))))
            if path == "aggregate":
                return {"totals": {"jobs": 2, "entries": 1}, "excluded": {"jobs": 0, "entries": 0}}
            return {"total": 1, "data": [{"id": 1, "job_count": 2, "company_name": "A"}]}
        rs._get = fake
        try:
            out = rs.read_slice(P, "cb", sleep=lambda s: None)
        finally:
            rs._get = orig
        aggs = [k for k in seen if k[0] == "aggregate"]
        self.assertEqual(len(aggs), 2)
        self.assertEqual(len(set(aggs)), 2)          # before and after never share a URL
        self.assertNotIn("obs", out["params"])       # the recorded basis stays the real one


if __name__ == "__main__":
    unittest.main()
