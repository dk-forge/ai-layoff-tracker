"""idle_sweep pages until the last page and keeps only idling rows (todo#3941). Offline."""
import idle_sweep

IDLE = {"id": 1, "job_count": 9500, "excerpt": "ServiceNow sent 9,500 workers home on partial pay in a hiring freeze."}
REAL = {"id": 2, "job_count": 1200, "excerpt": "The company laid off 1,200 employees."}


def test_sweep_keeps_idle_rows_only_and_stops_on_short_page():
    calls = []

    def fetch(page):
        calls.append(page)
        return {"total": 2, "data": [IDLE, REAL]}

    read, total, found = idle_sweep.sweep(fetch=fetch, max_pages=5)
    assert (read, total, calls) == (2, 2, [1])
    assert [r["id"] for r in found] == [1]


def test_sweep_pages_while_pages_are_full():
    full = [dict(REAL, id=i) for i in range(idle_sweep.PER_PAGE)]
    pages = {1: {"total": 201, "data": full}, 2: {"total": 201, "data": [IDLE]}}
    read, total, found = idle_sweep.sweep(fetch=lambda p: pages[p], max_pages=5)
    assert (read, [r["id"] for r in found]) == (201, [1])
