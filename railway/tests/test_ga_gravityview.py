"""GA (TCSG GravityView) must send the page's `embed` token, else it answers stale_config."""
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from railway.sources import warn_custom as wc

PAGE = ('<script>var x={"url":"\\/wp-admin\\/admin-ajax.php","type":"POST","data":'
        '{"action":"gv_datatables_data","view_id":77460,"post_id":77462,'
        '"embed":"523d5378892e","nonce":"18c8b2283f","getData":false,'
        '"configHash":"4375c1866dbe","shortcode_atts":{"id":77460,"detail":null,'
        '"embed_state":"abc.def"}}};</script>')


def _resp(payload=None, text=""):
    r = types.SimpleNamespace(text=text, status_code=200)
    r.json = lambda: payload
    return r


class _FakeSession:
    """Stands in for WarnSession: the robots check has its own tests."""

    def __init__(self, page, post):
        self._page, self._post = page, post

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, url, **kw):
        return self._page

    def post(self, url, **kw):
        return self._post(url, **kw)


def _session(page, post):
    return mock.patch.object(wc, "WarnSession", lambda: _FakeSession(page, post))


class GaGravityView(unittest.TestCase):
    def test_embed_token_is_sent_with_the_nonce(self):
        sent = {}

        def post(url, data=None, **kw):
            sent.update(data)
            return _resp({"data": []})
        with _session(_resp(text=PAGE), post):
            wc.fetch_ga()
        self.assertEqual(sent["embed"], "523d5378892e")
        self.assertEqual(sent["nonce"], "18c8b2283f")
        self.assertEqual(sent["configHash"], "4375c1866dbe")
        self.assertEqual(sent["shortcode_atts[embed_state]"], "abc.def")
        self.assertEqual(sent["shortcode_atts[detail]"], "")
        self.assertEqual(sent["length"], "-1")

    def test_a_gravityview_error_is_loud_not_zero_rows(self):
        err = {"data": [], "error": "x", "gv_error": {"code": "stale_config"}}
        with _session(_resp(text=PAGE), lambda url, **kw: _resp(err)):
            with self.assertRaises(RuntimeError):
                wc.fetch_ga()

    def test_an_answer_without_data_is_loud(self):
        for answer in ({}, [], {"error": "x"}):
            with _session(_resp(text=PAGE), lambda url, a=answer, **kw: _resp(a)):
                with self.assertRaises(RuntimeError):
                    wc.fetch_ga()

    def test_a_page_with_no_config_object_is_loud(self):
        page = _resp(text='"action":"gv_datatables_data","nonce":"18c8b2283f"')
        with _session(page, lambda url, **kw: _resp({"data": []})):
            with self.assertRaises(RuntimeError):
                wc.fetch_ga()


if __name__ == "__main__":
    unittest.main()
