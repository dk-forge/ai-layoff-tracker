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

    def test_entity_encoded_href_and_text_alternative(self):
        url = "https://other.example/story?a=1&b=2"
        html = '<a href="https://other.example/story?a=1&#038;b=2">Story</a> <a href="https://other.example/story?a=1&amp;b=2">Again</a>'
        self.assertEqual(digest_gate.unlink_dead(html, [url]), "Story Again")
        sq = "<a class='x' href='https://other.example/story?a=1&#38;b=2'>Single</a> <a href=\"https://keep.example/\">K</a>"
        self.assertEqual(digest_gate.unlink_dead(sq, [url]), 'Single <a href="https://keep.example/">K</a>')
        self.assertEqual(digest_gate.strip_dead_text("Story " + url + " end", [url]), "Story  end")


if __name__ == "__main__":
    unittest.main()
