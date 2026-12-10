"""The shared place hierarchy in the tracker sign-up: search, labels, resolution."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
import base64

RAILWAY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAILWAY))
sys.path.insert(0, str(Path(__file__).parent))
from cdp import Browser
from test_brief_08_signup import LOCATIONS, PLUGIN, render_document, render_fixture

HARNESS = Path(__file__).with_name("fixtures") / "locations.php"
FALLBACK = Path(__file__).with_name("fixtures") / "locations_fallback.php"
NAMED = [
    ("seattle", "Seattle, Washington, United States"), ("paris", "Paris, France"),
    ("texas", "Texas, United States"), ("amsterdam", "Amsterdam, Netherlands"),
    ("rotterdam", "Rotterdam, Netherlands"), ("lyon", "Lyon, France"),
    ("nyc", "New York City, New York, United States"), ("sf", "San Francisco, California, United States"),
]


def fallback(place, *have):
    return json.loads(subprocess.check_output(["php", str(FALLBACK), place, *have], text=True))


def city_id(name, country):
    return next(row[0] for row in json.loads(LOCATIONS)["cities"] if row[1] == name and row[2] == country)


class LocationFallback(unittest.TestCase):
    """A digest or alert never comes up empty: city, metro, state, country, labelled."""

    def test_own_place_wins_with_no_note(self):
        rotterdam = city_id("Rotterdam", "NL")
        got = fallback(rotterdam, rotterdam, "NL")
        self.assertEqual((got["id"], got["fell_back"], got["note"]), (rotterdam, False, ""))

    def test_rotterdam_falls_back_to_its_metro_then_the_country_with_a_labelled_note(self):
        rotterdam = city_id("Rotterdam", "NL")
        self.assertEqual(fallback(rotterdam, "metro:rotterdam-the-hague", "NL")["id"], "metro:rotterdam-the-hague")
        got = fallback(rotterdam, "NL")
        self.assertEqual((got["id"], got["fell_back"]), ("NL", True))
        self.assertEqual(got["note"], "Nothing new in Rotterdam this week, here's the Netherlands.")

    def test_seattle_lyon_and_texas_fall_through_state_country_and_region(self):
        self.assertEqual(fallback(city_id("Seattle", "US"), "US-WA", "US")["id"], "US-WA")
        self.assertEqual(fallback(city_id("Lyon", "FR"), "europe")["id"], "europe")
        self.assertEqual(fallback("US-TX", "US")["note"], "Nothing new in Texas this week, here's the United States.")

    def test_unknown_place_or_nothing_anywhere_is_null_not_a_guess(self):
        self.assertIsNone(fallback("zz-nope", "NL"))
        self.assertIsNone(fallback(city_id("Paris", "FR")))


class LocationSearch(unittest.TestCase):
    def test_copy_matches_the_shared_source_pin(self):
        # Source of truth: dk-forge/asktherecruiter-sandbox shared/locations/locations.v1.json.
        digest = hashlib.sha256((PLUGIN / "assets/locations.v1.json").read_bytes()).hexdigest()
        self.assertEqual(digest, (PLUGIN / "assets/locations.v1.sha256").read_text().strip())

    def test_named_cities_resolve_to_state_country_and_world_region(self):
        data = json.loads(LOCATIONS)
        def city(name, cc):
            return next(row[0] for row in data["cities"] if row[1] == name and row[2] == cc)
        wanted = {("Seattle", "US"): ("US-WA", "US", "us"), ("Paris", "FR"): ("FR-11", "FR", "europe"),
                  ("Amsterdam", "NL"): ("NL-07", "NL", "europe"), ("Rotterdam", "NL"): ("NL-11", "NL", "europe"),
                  ("Lyon", "FR"): ("FR-84", "FR", "europe")}
        ids = [city(*key) for key in wanted]
        out = json.loads(subprocess.check_output(["php", str(HARNESS), *ids, "US-TX", "zz-nope"], text=True))
        for pid, (state, country, region) in zip(ids, wanted.values()):
            self.assertEqual((out[pid]["r"]["state"], out[pid]["r"]["country"], out[pid]["r"]["region"]),
                             (state, country, region))
        self.assertEqual(out[ids[0]]["label"], "Seattle, Washington, United States")
        self.assertEqual(out["chain"], [ids[0], "metro:greater-seattle", "US-WA", "US", "us"])
        self.assertEqual(out["US-TX"]["label"], "Texas, United States")
        self.assertIsNone(out["zz-nope"]["r"])

    def test_search_box_finds_cities_states_and_keeps_not_listed_last(self):
        for width in (375, 1280):
            with self.subTest(width=width), Browser(width=width, height=900) as page:
                render_document(page, render_fixture()["blog"])
                page.eval_js("window.LOCATIONS = " + LOCATIONS)
                page.eval_js("""
                    window.fetch = async () => ({ok: true, json: async () => LOCATIONS});
                    document.querySelector('.alt-digest-places').open = true;
                    window.search = document.querySelector('[role=combobox]');
                    window.list = document.getElementById(search.getAttribute('aria-controls'));
                    search.focus();
                """)
                for query, label in NAMED:
                    page.eval_js("search.value = ''")
                    page.eval_js(f"search.value = {json.dumps(query)}; search.dispatchEvent(new Event('input'))")
                    page.eval_js("new Promise(resolve => setTimeout(resolve, 300))", await_promise=True)
                    rows = page.eval_js("[...list.children].map(item => item.textContent)")
                    self.assertEqual(rows[0], label, (query, rows))
                    self.assertLessEqual(len(rows), 6, rows)
                    self.assertEqual(rows[-1], "Not listed", rows)
                page.eval_js("search.value = 'Zandvoortx, Netherlands'; search.dispatchEvent(new Event('input'))")
                page.eval_js("new Promise(resolve => setTimeout(resolve, 300))", await_promise=True)
                rows = page.eval_js("[...list.children].map(item => item.textContent)")
                self.assertEqual(rows[0], "Not listed? Use Netherlands", rows)
                page.eval_js("search.value = 'seat'; search.dispatchEvent(new Event('input'))")
                page.eval_js("new Promise(resolve => setTimeout(resolve, 300))", await_promise=True)
                if shots := os.environ.get("SIGNUP_SCREENSHOTS"):
                    image = page.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
                    (Path(shots) / f"alt-place-search-{width}.png").write_bytes(base64.b64decode(image["data"]))


if __name__ == "__main__":
    unittest.main()
