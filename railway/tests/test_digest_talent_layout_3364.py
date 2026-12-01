"""The talent daily's layout and late arrivals (owner, todo#3364).

1. "At a glance" is a bullet list.
2. "Open roles now" sits right after it (a slot the sender fills).
3. Announced plans are grouped under geography headings: region, then country.
   The flag is hidden from screen readers; the country name is text.
4. "How we count" and "Notes" are the last blocks, as bullets.
5. Hiring signals captured in the 24 hours before composing, published before
   the window, are listed once as "Reported earlier, found since our last
   edition", and never counted twice across editions.

Driven through the PHP harness. Without php on PATH these SKIP (UNKNOWN).
"""
import copy
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import digest_layout  # noqa: E402
import digest_send  # noqa: E402
from test_digest_talent_briefing import PHP, compose  # noqa: E402
from test_digest_talent_daily_human_first import fixture, sig  # noqa: E402

NOW = "2026-11-03T08:00:00Z"
SLOT_HTML = "<!--alt:open-roles-slot-->"
SLOT_TEXT = "[[alt:open-roles-slot]]"


def late_row(i, company, country, headcount, published, captured, **kw):
    row = sig(i, company, country, headcount, source=kw.pop("source", "Reporter"), **kw)
    row["published_date"] = published
    row["captured_at"] = captured
    return row


def with_late(rows, **extra):
    fx = fixture()
    fx["compose_now"] = NOW
    fx["talent_late"] = {"total": len(rows), "rows": rows}
    fx.update(extra)
    return fx


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class Layout(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.out = compose(fixture())
        cls.html = cls.out["html"]
        cls.text = cls.out["text"]

    def test_glance_is_a_bullet_list(self):
        glance = self.html.split('data-alt="glance"', 1)[1].split("</table>", 1)[0]
        # A two-column table: bold label, figure (DK 2026-12-01).
        # Figure rows (hiring, plans, job boards, open jobs) plus the biggest-plan row.
        self.assertEqual(glance.count('data-alt="glance-figure"'), 4)
        self.assertEqual(glance.count('<tr data-alt="glance-fact">'), 5)
        block = self.text.split("At a glance (Nov 2-3)\n", 1)[1].split("Hiring signals by region", 1)[0]
        self.assertEqual(re.findall(r"^  - ", block, re.M), ["  - "] * 5)
        # Then the region breakdown (owner review 2026-12-01), same rows as the lists.
        regional = self.html.split("Hiring signals by region", 1)[1].split("Reported signals", 1)[0]
        self.assertGreaterEqual(regional.count('data-alt="label'), 1)

    def test_open_roles_slot_is_right_after_the_glance(self):
        h = self.html
        self.assertLess(h.index("</table>"), h.index(SLOT_HTML))
        self.assertLess(h.index(SLOT_HTML), h.index('<h3><span aria-hidden="true">🏢</span> Announced hiring plans'))
        t = self.text
        self.assertLess(t.index("Reported signals: most"), t.index(SLOT_TEXT))
        self.assertLess(t.index(SLOT_TEXT), t.index("\nAnnounced hiring plans\n"))

    def test_plans_sit_under_region_then_country_with_a_hidden_flag(self):
        h = self.html
        self.assertLess(h.index('<h4 data-alt="geo-region">North America</h4>'),
                        h.index('<h4 data-alt="geo-region">Europe</h4>'))
        self.assertIn('<h5 data-alt="geo-country"><span aria-hidden="true">🇨🇦</span> Canada</h5>', h)
        self.assertIn('<h5 data-alt="geo-country"><span aria-hidden="true">🇮🇪</span> Ireland</h5>', h)
        self.assertIn("North America\n  🇨🇦 Canada\n  - Cohere:", self.text)
        # The line under a country heading does not repeat the country.
        cohere = re.search(r'<li data-alt="item-line"><strong>Cohere</strong>[^<]*', h).group(0)
        self.assertNotIn("Canada", cohere)

    def test_unplaced_plan_goes_under_country_not_recorded(self):
        fx = fixture()
        rows = fx["talent_q"]["rows"]
        rows.append(sig(60, "Nowhere Plan", "", 90, source="Wire"))
        agg = fx["talent"]   # the one aggregate object the fixture shares across its windows
        agg["total"] += 1
        agg["companies"] += 1
        agg["by_direction"][0]["n"] = str(int(agg["by_direction"][0]["n"]) + 1)
        fx["talent_q"]["total"] += 1
        out = compose(fx)
        self.assertIn('<h4 data-alt="geo-region">Country not recorded</h4>', out["html"])
        self.assertIn("Country not recorded\n  🌐 Country not recorded\n  - Nowhere Plan:", out["text"])

    def test_how_we_count_and_notes_are_last_bullets(self):
        t = self.text
        self.assertLess(t.index("\nJob-board changes\n"), t.index("\nHow we count\n"))
        self.assertLess(t.index("\nHow we count\n"), t.index("\nNotes\n"))
        tail = t.split("\nHow we count\n", 1)[1]
        for line in tail.splitlines():
            self.assertTrue(line == "" or line == "Notes" or line.startswith("  - "), line)
        self.assertTrue(t.rstrip().endswith("talent-intelligence-tracker/"))
        h = self.html
        self.assertLess(h.index("Explore every signal"), h.index('<h3><span aria-hidden="true">&#129518;</span> How we count</h3>'))
        self.assertNotIn("<p", h.split('<h3><span aria-hidden="true">&#129518;</span> How we count</h3>', 1)[1])

    def test_relay_keeps_the_order_and_one_how_we_count(self):
        arranged = digest_layout.arrange_section(self.html, "Talent Intelligence Tracker")
        self.assertEqual(arranged.count("How we count"), 1)
        order = [arranged.index(s) for s in ("At a glance", "Announced hiring plans",
                                             "Job-board changes", "Explore every signal", "How we count")]
        self.assertEqual(order, sorted(order))
        self.assertTrue(arranged.rstrip().endswith("</ul>"))

    def test_keeps_cta_and_accuracy_wording(self):
        self.assertIn("utm_source=tit_email&amp;utm_medium=email&amp;utm_campaign=daily_top"
                      "&amp;utm_content=match_cta", self.html.replace("&", "&amp;").replace("&amp;amp;", "&amp;"))
        self.assertIn("Reported signals: most are not independently verified.", self.text)
        self.assertNotRegex(self.text + self.html, "[–—]")


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class LateArrivals(unittest.TestCase):

    def test_late_signal_is_listed_with_its_label_and_dates(self):
        rows = [late_row(70, "LateCo", "DE", 300, "2026-10-30", "2026-11-03 02:00:00", source="Handelsblatt")]
        out = compose(with_late(rows))
        t = out["text"]
        self.assertIn("\nReported earlier, found since our last edition\n", t)
        self.assertIn("  - LateCo: 300 roles, announced plan · published 30 Oct · Handelsblatt", t)
        self.assertIn("Reported earlier, found since our last edition: 1", t)
        self.assertIn('<h3><span aria-hidden="true">🕑</span> Reported earlier, found since our last edition</h3>', out["html"])
        self.assertEqual(out["checks"]["late_arrivals"], "PASS")
        # Window totals are unchanged: the late row is not a window row.
        self.assertIn("Hiring signals: 7", t)
        self.assertIn("All signals: 9 = 7 about hiring", t)

    def test_nothing_is_double_counted(self):
        window_id = fixture()["talent_q"]["rows"][3]["signal_id"]   # Cohere, inside the window
        rows = [
            late_row(71, "Fresh", "FR", 120, "2026-10-29", "2026-11-02 12:00:00"),
            late_row(72, "AlreadySent", "FR", 130, "2026-10-29", "2026-11-02 07:59:59"),   # captured before the last edition
            late_row(73, "InWindow", "US", 140, "2026-11-02", "2026-11-03 01:00:00"),     # published inside the window
            late_row(74, "Future", "FR", 150, "2026-10-29", "2026-11-03 09:00:00"),       # captured after composing
        ]
        dup = copy.deepcopy(rows[0])
        dup["signal_id"] = window_id
        rows += [dup, copy.deepcopy(rows[0])]   # an id already in the window; a repeat of Fresh
        out = compose(with_late(rows))
        late = out["text"].split("\nReported earlier, found since our last edition\n", 1)[1].split("\n\n", 1)[0]
        self.assertEqual(len(re.findall(r"^  - ", late, re.M)), 1, late)
        self.assertIn("Fresh", late)
        for name in ("AlreadySent", "InWindow", "Future"):
            self.assertNotIn(name, late)

    def test_next_edition_does_not_repeat_it(self):
        rows = [late_row(75, "OnceOnly", "IT", 200, "2026-10-28", "2026-11-03 02:00:00")]
        first = compose(with_late(rows))
        self.assertIn("OnceOnly", first["text"])
        nxt = with_late(rows, compose_now="2026-11-04T08:00:00Z", **{"from": "2026-11-03", "to": "2026-11-04"})
        self.assertNotIn("OnceOnly", compose(nxt)["text"])

    def test_no_late_rows_means_no_block_and_no_extra_fact(self):
        out = compose(with_late([]))
        self.assertNotIn("Reported earlier", out["text"])
        self.assertEqual(out["checks"]["late_arrivals"], "PASS")

    def test_unreadable_late_list_is_held_never_estimated(self):
        out = compose(with_late([], talent_late_error=True))
        self.assertNotIn("Reported earlier", out["text"])
        self.assertEqual(out["checks"]["late_arrivals"], "UNKNOWN")
        self.assertIn("late arrivals", [h["claim"] for h in out["held"]])


@unittest.skipIf(PHP is None, "php is not on PATH. UNKNOWN, not a pass.")
class LateCutoffSurvivesIrregularGaps(unittest.TestCase):
    """Codex finding on #733: "now minus 24h" repeats or skips signals when two
    editions are 23 or 25 hours apart (DST, runner delay). The previous edition's
    real cutoff is stored when it goes out and is the next one's lower bound."""

    FMT = "%Y-%m-%d %H:%M:%S"

    def edition(self, now, rows, options=None, send_id=1):
        import datetime as dt
        day = now.strftime("%Y-%m-%d")
        prev = (now - dt.timedelta(days=1)).strftime("%Y-%m-%d")
        fx = with_late(rows, compose_now=now.strftime("%Y-%m-%dT%H:%M:%SZ"), send_id=send_id,
                       commit_send_id=send_id, **{"from": prev, "to": day})
        fx["options"] = dict(fx["options"], **(options or {}))
        out = compose(fx)
        late = out["text"].split("\nReported earlier, found since our last edition\n", 1)
        names = re.findall(r"^  - (\w+):", late[1].split("\n\n", 1)[0], re.M) if len(late) > 1 else []
        return names, out["options_after"]

    def run_gap(self, hours):
        import datetime as dt
        t1 = dt.datetime(2026, 11, 1, 11, 7)
        t2 = t1 + dt.timedelta(hours=hours)
        t3 = t2 + dt.timedelta(hours=24)
        # One row every 4 hours (the block lists at most 15) across the three editions, plus the exact edges.
        rows, i = [], 0
        cap = t1 - dt.timedelta(hours=30)
        while cap <= t3:
            rows.append(late_row(900 + i, f"R{i}", "FR", 100 + i, "2026-10-01", cap.strftime(self.FMT)))
            i += 1
            cap += dt.timedelta(minutes=240)
        for edge in (t1, t2, t3):
            for delta in (-1, 0, 1):
                rows.append(late_row(900 + i, f"R{i}", "FR", 100 + i, "2026-10-01",
                                     (edge + dt.timedelta(seconds=delta)).strftime(self.FMT)))
                i += 1
        first, state = self.edition(t1, rows, send_id=1)
        second, state = self.edition(t2, rows, {"alt_talent_late_cutoff": state["alt_talent_late_cutoff"]}, send_id=2)
        third, _ = self.edition(t3, rows, {"alt_talent_late_cutoff": state["alt_talent_late_cutoff"]}, send_id=3)
        return first, second, third, rows, (t1, t2, t3)

    def check(self, hours):
        first, second, third, rows, (t1, t2, t3) = self.run_gap(hours)
        self.assertEqual(len(set(second + third)), len(second + third), "a signal was listed twice")
        self.assertFalse(set(first) & set(second), "edition 2 repeated edition 1")
        # No gaps: every row captured in (t1, t3] is listed by exactly one of editions 2 and 3.
        import datetime as dt
        want = {r["company"] for r in rows
                if t1 < dt.datetime.strptime(r["captured_at"], self.FMT) <= t3}
        self.assertEqual(set(second + third), want)

    def test_a_23_hour_gap_has_no_duplicates_and_no_gaps(self):
        self.check(23)

    def test_a_25_hour_gap_has_no_duplicates_and_no_gaps(self):
        self.check(25)

    def test_a_delivered_edition_is_what_moves_the_cutoff(self):
        import datetime as dt
        t1 = dt.datetime(2026, 11, 1, 11, 7)
        rows = [late_row(950, "Held", "FR", 100, "2026-10-01", (t1 - dt.timedelta(hours=2)).strftime(self.FMT))]
        # A preview (no commit) must not consume the signal.
        fx = with_late(rows, compose_now=t1.strftime("%Y-%m-%dT%H:%M:%SZ"), send_id=0,
                       **{"from": "2026-10-31", "to": "2026-11-01"})
        out = compose(fx)
        self.assertIn("Held", out["text"])
        self.assertNotIn("alt_talent_late_cutoff", out["options_after"])


class Relay(unittest.TestCase):
    URL = "https://asktherecruiter.com/blog/ai-layoff-tracker/unsubscribe/x/"
    HTML = ('<h2>Talent Intelligence Tracker</h2><p>Lead</p><table><tr><td>GLANCE</td></tr></table>'
            + SLOT_HTML + "<h3>Announced hiring plans</h3><p>PLANS</p>"
            "<h3>How we count</h3><ul><li>HWC</li></ul><h3>Notes</h3><ul><li>NOTE</li></ul>")
    TEXT = "Talent Intelligence Tracker\nGLANCE\n\n" + SLOT_TEXT + "\n\nPLANS\n\nHow we count\n  - HWC\n"

    def payload(self):
        return {"freq": "daily", "from": "2026-11-12", "to": "2026-11-13", "manage_url": "",
                "sections": {"talent": {"html": self.HTML, "text": self.TEXT}}}

    def recipient(self, lists, roles=True):
        r = {"email": "reader@example.com", "lists": lists, "unsub_url": self.URL}
        if roles:
            r["open_roles_section"] = {"html": "<h2>Open roles now</h2><h3>France</h3><p>ORROW</p>",
                                       "text": "Open roles now\nORROW"}
        return r

    def build(self, recipient):
        return digest_send.build_message(self.payload(), recipient, "a@example.com", "b@example.com")

    def test_open_roles_land_right_after_the_glance(self):
        msg = self.build(self.recipient(["talent"]))
        for body in (msg.text,):
            self.assertLess(body.index("GLANCE"), body.index("ORROW"))
            self.assertLess(body.index("ORROW"), body.index("PLANS"))
        self.assertLess(msg.html.index("GLANCE"), msg.html.index("ORROW"))
        self.assertLess(msg.html.index("ORROW"), msg.html.index("PLANS"))
        self.assertLess(msg.html.index("ORROW"), msg.html.index("HWC"))
        self.assertEqual(msg.html.count("ORROW"), 1)
        self.assertEqual(msg.text.count("ORROW"), 1)
        self.assertNotIn("alt:open-roles", msg.html + msg.text)

    def test_no_open_roles_means_no_marker_left_behind(self):
        msg = self.build(self.recipient(["talent"], roles=False))
        self.assertNotIn("alt:open-roles", msg.html + msg.text)
        self.assertNotIn("[[", msg.text)

    def test_method_blocks_are_last_above_the_footer(self):
        msg = self.build(self.recipient(["talent"]))
        self.assertLess(msg.html.index("PLANS"), msg.html.index("HWC"))
        self.assertLess(msg.html.index("HWC"), msg.html.index("NOTE"))
        self.assertLess(msg.html.index("NOTE"), msg.html.index(self.URL))
        self.assertEqual(msg.html.count("How we count"), 1)


if __name__ == "__main__":
    unittest.main()
