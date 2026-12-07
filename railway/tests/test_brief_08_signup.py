"""Exercise the actual WordPress form, signed settings and confirmation with local fixtures."""
import base64
import functools
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

RAILWAY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAILWAY))
from cdp import Browser

PLUGIN = RAILWAY.parent / "wordpress-plugin/ai-layoff-tracker"
FIXTURE = Path(__file__).with_name("fixtures") / "brief_08_signup.php"


@functools.lru_cache(maxsize=1)
def render_fixture():
    run = subprocess.run(
        ["php", str(FIXTURE), str(PLUGIN / "includes/subscribe.php")],
        check=True, capture_output=True, text=True, timeout=30,
    )
    return json.loads(run.stdout)


def render_document(page, html):
    assets = PLUGIN / "assets"
    html = re.sub(r'<link[^>]+/fixture/assets/signup\.css[^>]+>', '', html)
    html = re.sub(r'<script[^>]+/fixture/assets/signup\.js[^>]+></script>', '', html)
    html = re.sub(
        r'/fixture/assets/signup-flags/([a-z]+\.png)',
        lambda match: "data:image/png;base64," + base64.b64encode(
            (assets / "signup-flags" / match[1]).read_bytes()
        ).decode(),
        html,
    )
    style = (assets / "signup.css").read_text()
    doc = ('<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">'
           '<style>body{margin:12px auto;max-width:760px;padding:0 12px;font:16px/1.5 system-ui}'
           + style + '</style><main>' + html + '</main>')
    page.call("Page.navigate", {"url": "about:blank"})
    page.eval_js("document.open(); document.write(" + json.dumps(doc) + "); document.close()")
    page.eval_js((assets / "signup.js").read_text())


class Brief08Signup(unittest.TestCase):
    def test_tracker_and_blog_share_three_unchecked_lists_and_a_hidden_honeypot(self):
        outcome = render_fixture()
        self.assertTrue(outcome["no_duplicate"])
        for surface in ("tracker", "blog"):
            with self.subTest(surface=surface):
                soup = BeautifulSoup(outcome[surface], "html.parser")
                boxes = soup.select('input[type="checkbox"][name^="alt_list_"]')
                self.assertEqual(len(boxes), 3)
                self.assertTrue(all(not box.has_attr("checked") for box in boxes))
                self.assertFalse(any("Website" in label.get_text() for label in soup.select("label")))
                trap = soup.select_one('input[name="alt_website"]')
                self.assertEqual(trap["tabindex"], "-1")
                self.assertEqual(trap["autocomplete"], "off")
                self.assertEqual(trap.parent["aria-hidden"], "true")
                self.assertIn("left:-9999px", trap.parent["style"])

    def test_blog_footer_points_to_the_signup_form(self):
        outcome = render_fixture()
        footer = BeautifulSoup(outcome["footer"], "html.parser")
        target = urlsplit(footer.select_one(".atr-ft-cta")["href"])
        self.assertEqual(target.path, "/blog/ai-layoff-tracker/")
        self.assertTrue(BeautifulSoup(outcome["tracker"], "html.parser").find(id=target.fragment))

    def test_confirmation_is_local_and_retryable(self):
        outcome = render_fixture()
        self.assertEqual(outcome["first_attempt"], "mail")
        self.assertEqual(outcome["retry"], "check")
        mail = outcome["confirmation"]
        self.assertEqual(mail["transport"], "local")
        self.assertNotIn("<img", mail["html"].lower())
        expected = "/confirm/" + outcome["pending"]["confirm_token"] + "/"
        self.assertIn(expected, mail["body"])
        self.assertIn(expected, mail["html"])
        self.assertIn("List-Unsubscribe-Post: List-Unsubscribe=One-Click", mail["headers"])
        self.assertEqual(outcome["pending"]["status"], "pending")
        self.assertEqual(outcome["confirmed"]["status"], "confirmed")

    def test_signed_page_keeps_places_lists_and_individual_frequencies(self):
        outcome = render_fixture()
        self.assertIsNone(outcome["invalid"])
        self.assertIsNone(outcome["blank_other"])
        self.assertEqual(outcome["confirmed"], outcome["after_get"])
        soup = BeautifulSoup(outcome["page"], "html.parser")
        self.assertEqual(soup.form["action"], outcome["manage"])
        self.assertEqual(soup.select_one('[name="alt_place"] option[selected]')["value"], "US:San Francisco")
        self.assertEqual(len(json.loads(soup.select_one('[name="alt_other_places"]')["value"])), 2)
        for key in ["layoff", "articles"]:
            self.assertTrue(soup.select_one(f'[name="alt_list_{key}"]').has_attr("checked"))
        self.assertEqual(soup.select_one('[name="alt_freq_layoff"] option[selected]')["value"], "daily")
        self.assertEqual(soup.select_one('[name="alt_freq_articles"] option[selected]')["value"], "weekly")
        self.assertEqual(outcome["saved"]["place"], {"value": "other", "suggestion": "Lisbon"})
        self.assertEqual(outcome["saved"]["other"], [])
        self.assertNotIn("<form", outcome["dead"])

    def test_mobile_picker_reveals_tell_us_and_chips_without_overflow(self):
        with Browser(width=375, height=812) as page:
            render_document(page, render_fixture()["blog"])
            result = page.eval_js("""(() => {
                const form = document.querySelector('.alt-digest-form');
                form.querySelector('details').open = true;
                const change = (select, value) => {
                    select.value = value;
                    select.dispatchEvent(new Event('change', {bubbles: true}));
                };
                const main = form.elements.alt_place;
                change(main, 'US:San Francisco');
                const flag = main.parentElement.querySelector('img');
                const flagVisible = !flag.hidden && flag.src.startsWith('data:image/png');
                const cityPin = main.selectedOptions[0].textContent.includes('📍');
                change(main, 'other');
                const tell = form.elements.alt_place_tell;
                const tellVisible = !tell.disabled && !tell.closest('label').hidden;
                tell.value = 'Lisbon';
                form.querySelector('[data-add-place]').click();
                const other = form.querySelector('[data-other] select');
                change(other, 'other');
                other.closest('[data-picker]').querySelector('input').value = 'Dublin';
                form.querySelector('[data-save-place]').click();
                const chip = form.querySelector('.tit-signup-chips li');
                const added = chip.textContent.includes('Dublin');
                chip.querySelector('button').click();
                form.elements.alt_email.value = 'reader@example.test';
                form.requestSubmit();
                return {flagVisible, cityPin, tellVisible, added,
                        removed: !form.querySelector('.tit-signup-chips li'),
                        rejected: !form.querySelector('[data-alt-list-error]').hidden,
                        noOverflow: document.documentElement.scrollWidth <= innerWidth};
            })()""")
            self.assertEqual(len(result), 7)
            self.assertTrue(all(result.values()), result)
