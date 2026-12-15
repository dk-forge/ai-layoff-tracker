"""idle_sweep pages until the last page and keeps only idling rows (todo#3941). Offline."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import idle_sweep  # noqa: E402

IDLE = {"id": 1, "job_count": 9500, "excerpt": "ServiceNow sent 9,500 workers home on partial pay in a hiring freeze."}
REAL = {"id": 2, "job_count": 1200, "excerpt": "The company laid off 1,200 employees."}


class IdleSweepTests(unittest.TestCase):
    def test_keeps_idle_rows_only_and_stops_on_short_page(self):
        calls = []

        def fetch(page):
            calls.append(page)
            return {"total": 2, "data": [IDLE, REAL]}

        read, total, found = idle_sweep.sweep(fetch=fetch, max_pages=5)
        self.assertEqual((read, total, calls), (2, 2, [1]))
        self.assertEqual([r["id"] for r in found], [1])

    def test_pages_while_pages_are_full(self):
        full = [dict(REAL, id=i + 10) for i in range(idle_sweep.PER_PAGE)]
        pages = {1: {"total": 201, "data": full}, 2: {"total": 201, "data": [IDLE]}}
        read, total, found = idle_sweep.sweep(fetch=lambda p: pages[p], max_pages=5)
        self.assertEqual((read, [r["id"] for r in found]), (201, [1]))


if __name__ == "__main__":
    unittest.main()
