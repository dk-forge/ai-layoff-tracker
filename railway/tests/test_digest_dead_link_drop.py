"""A dead source link on another host is dropped and logged; it never blocks the send."""
import unittest

import digest_gate


class _M:
    def __init__(self, html):
        self.html, self.headers, self.text = html, {}, "x"


class DeadLinkDrop(unittest.TestCase):
    def _gate(self, codes):
        html = ('<html><body><p><a href="https://other.example/a">Story</a> '
                '<a href="https://asktherecruiter.com/blog/x/">Ours</a></p></body></html>')
        return digest_gate.run_gate([_M(html)], check_network=True,
                                    status=lambda u: codes.get(u, 200))

    def test_external_404_is_dropped_not_a_failure(self):
        r = self._gate({"https://other.example/a": 404})
        self.assertEqual(r["dead_links"], ["https://other.example/a"])
        links = [f for f in r["failures"] if f.startswith("http")]
        self.assertEqual(links, [])

    def test_own_host_404_still_fails(self):
        r = self._gate({"https://asktherecruiter.com/blog/x/": 404})
        links = [f for f in r["failures"] if f.startswith("http")]
        self.assertEqual(links, ["https://asktherecruiter.com/blog/x/: 404"])
        self.assertEqual(r["dead_links"], [])

    def test_unlink_keeps_the_text(self):
        out = digest_gate.unlink_dead('<a href="https://other.example/a">Story</a> and <a href="https://k.example/">K</a>',
                                      ["https://other.example/a"])
        self.assertEqual(out, 'Story and <a href="https://k.example/">K</a>')


if __name__ == "__main__":
    unittest.main()
