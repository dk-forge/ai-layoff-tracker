import unittest
import published_total_gate as g


def s(jobs, at):
    return {"jobs": jobs, "entries": 1, "captured_at": at}


class Gate(unittest.TestCase):
    def test_small_move_publishes_and_big_unexplained_jump_is_held(self):
        pub = {"worldwide_all_time": s(22_000_000, "2026-12-28T00:00:00Z")}
        ok, _ = g.run({"worldwide_all_time": s(22_010_000, "2026-12-29T00:00:00Z")}, pub)
        self.assertEqual(ok["worldwide_all_time"]["jobs"], 22_010_000)
        held, rep = g.run({"worldwide_all_time": s(22_900_000, "2026-12-29T00:00:00Z")}, pub)
        self.assertEqual(held["worldwide_all_time"]["jobs"], 22_000_000)
        self.assertEqual(held["worldwide_all_time"]["state"], "held")
        self.assertEqual(rep[0][0], "HOLD")

    def test_unreadable_input_is_held_not_passed(self):
        self.assertEqual(g.decide("us_all_time", {}, s(1, "2026-12-28T00:00:00Z"))[0], "HOLD")

    def test_label_has_one_home_and_basis_is_stored(self):
        out, _ = g.run({"ai_all_time": s(100, "2026-12-29T00:00:00Z")}, {})
        self.assertEqual(out["ai_all_time"]["state"], g.VERIFICATION_WORD)
        self.assertEqual(g.VERIFICATION_WORD, "documented")
        self.assertIn("excluded rows removed", out["ai_all_time"]["basis"])

    def test_missing_slice_and_broken_published_record_are_held_not_crashes(self):
        out, rep = g.run({}, {})
        self.assertTrue(rep and all(r[0] == "HOLD" for r in rep))
        out, rep = g.run({"us_all_time": s(5, "2026-12-29T00:00:00Z"),
                          "ai_all_time": s(5, "2026-12-29T00:00:00Z"),
                          "worldwide_all_time": s(5, "2026-12-29T00:00:00Z")},
                         {"us_all_time": {"jobs": 4}})
        self.assertEqual([r[0] for r in rep if r[1].startswith("us_all")], ["HOLD"])
        self.assertNotIn("us_all_time", out)

    def test_naive_timestamp_is_held_not_a_crash(self):
        pub = {"us_all_time": s(100, "2026-12-28T00:00:00Z")}
        self.assertEqual(g.decide("us_all_time", s(100, "2026-12-29"), pub)[0], "HOLD")
        self.assertEqual(g.decide("us_all_time", s(100, "2026-12-29T00:00:00Z"),
                                  s(100, "2026-12-28"))[0], "HOLD")


if __name__ == "__main__":
    unittest.main()
