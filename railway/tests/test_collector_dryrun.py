"""The collector dry run reports what a fetcher keeps and what _entry rejects."""
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import collector_dryrun as cd
from railway.sources import warn_custom as wc


class DryRun(unittest.TestCase):
    def test_reports_kept_rejected_and_the_newest_row(self):
        def fake():
            wc._entry("ZZ", "Acme", 50, "2026-11-18")
            wc._entry("ZZ", "Old Co", 20, "2023-04-01")
            wc._entry("ZZ", "No Date Co", 30, "")
            return [wc._entry("ZZ", "Acme", 50, "2026-11-18"),
                    wc._entry("ZZ", "Old Co", 20, "2023-04-01")]
        wc.CUSTOM_STATES["ZZ"] = fake
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cd.main(["x", "zz", "1"])
        finally:
            del wc.CUSTOM_STATES["ZZ"]
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("kept=2", out)
        self.assertIn("max_date=2026-11-18", out)
        self.assertIn("rejected 1: blank date", out)
        self.assertIn("newest: 2026-11-18 50 Acme", out)

    def test_a_failing_fetcher_is_reported_and_exits_1(self):
        def boom():
            raise RuntimeError("nonce not found")
        wc.CUSTOM_STATES["ZZ"] = boom
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cd.main(["x", "zz"])
        finally:
            del wc.CUSTOM_STATES["ZZ"]
        self.assertEqual(rc, 1)
        self.assertIn("ZZ: FETCH FAILED: RuntimeError: nonce not found", buf.getvalue())

    def test_unknown_state_and_bad_args_exit_2(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(cd.main(["x", "QQ"]), 2)
            self.assertEqual(cd.main(["x"]), 2)
            self.assertEqual(cd.main(["x", "GA", "many"]), 2)

    def test_the_real_entry_function_is_restored(self):
        real = wc._entry
        wc.CUSTOM_STATES["ZZ"] = lambda: []
        try:
            with redirect_stdout(io.StringIO()):
                cd.main(["x", "ZZ"])
        finally:
            del wc.CUSTOM_STATES["ZZ"]
        self.assertIs(wc._entry, real)


if __name__ == "__main__":
    unittest.main()
