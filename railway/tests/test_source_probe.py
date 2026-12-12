"""The WARN source probe may only reach hosts the collectors already read."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import source_probe as sp


class Allowlist(unittest.TestCase):
    def test_hosts_come_from_the_collector_modules(self):
        hosts = sp.allowed_hosts()
        self.assertIn("www.tcsg.edu", hosts)
        self.assertGreater(len(hosts), 10)

    def test_a_known_host_is_allowed_and_others_are_refused(self):
        hosts = sp.allowed_hosts()
        self.assertIsNone(sp.refusal("https://www.tcsg.edu/warn-public-view/", hosts))
        self.assertIn("not one", sp.refusal("https://example.com/", hosts))
        self.assertIn("not one", sp.refusal("https://evil.www.tcsg.edu.example.com/", hosts))

    def test_scheme_credentials_and_port_are_refused(self):
        hosts = sp.allowed_hosts()
        for bad in ("http://www.tcsg.edu/", "https://user:pw@www.tcsg.edu/",
                    "https://www.tcsg.edu:8443/", "file:///etc/passwd"):
            self.assertIsNotNone(sp.refusal(bad, hosts), bad)

    def test_a_bad_regex_or_missing_args_exit_2(self):
        self.assertEqual(sp.main(["x"]), 2)
        self.assertEqual(sp.main(["x", "https://www.tcsg.edu/", "("]), 2)


if __name__ == "__main__":
    unittest.main()
