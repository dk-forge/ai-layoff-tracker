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
from PIL import Image

RAILWAY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAILWAY))
from cdp import Browser
from contrast_audit import PROBE_JS, violations

PLUGIN = RAILWAY.parent / "wordpress-plugin/ai-layoff-tracker"
FIXTURE = Path(__file__).with_name("fixtures") / "brief_08_signup.php"
LOCATIONS = (PLUGIN / "assets/locations.v1.json").read_text(encoding="utf-8")


@functools.lru_cache(maxsize=1)
def render_fixture():
    run = subprocess.run(
        ["php", str(FIXTURE), str(PLUGIN / "includes/subscribe.php")],
        check=True, capture_output=True, text=True, timeout=30,
    )
    return json.loads(run.stdout)


def render_document(page, html, *, javascript=True):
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
    atlas = base64.b64encode((assets / "signup-flags/iso-atlas.png").read_bytes()).decode()
    style = (assets / "signup.css").read_text().replace(
        "signup-flags/iso-atlas.png", "data:image/png;base64," + atlas)
    doc = ('<!doctype html><meta name="viewport" content="width=device-width, initial-scale=1">'
           '<style>body{margin:12px auto;max-width:760px;padding:0 12px;font:16px/1.5 system-ui}'
           + style + '</style><main>' + html + '</main>')
    page.call("Page.navigate", {"url": "about:blank"})
    page.eval_js("document.open(); document.write(" + json.dumps(doc) + "); document.close()")
    if javascript:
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
        self.assertEqual(outcome["saved"]["industry"], {"value": "other", "suggestion": "Public health"})
        self.assertEqual(outcome["saved"]["role"], {"value": "data", "suggestion": ""})
        self.assertEqual(soup.select_one('[name="alt_role"] option[selected]')["value"], "data")
        self.assertEqual(soup.select_one('[name="alt_industry_tell"]')["value"], "Public health")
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
                other.closest('[data-picker]').querySelector('.tit-signup-tell input').value = 'Dublin';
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


    def test_all_alt_surfaces_use_the_same_taxonomy_and_native_fields(self):
        def unique_keys(pairs):
            obj = dict(pairs)
            self.assertEqual(len(obj), len(pairs))
            return obj

        taxonomy = json.loads((PLUGIN / "data/signup-taxonomy.json").read_text(),
                              object_pairs_hook=unique_keys)
        countries = {key: value for key, value in taxonomy["places"].items() if len(key) == 2}
        self.assertEqual(len(countries), 249)
        self.assertEqual(len({place["label"] for place in countries.values()}), 249)
        self.assertEqual(len([key for key in taxonomy["places"] if key.startswith("US-")]), 51)
        self.assertEqual(countries["DE"]["label"], "Germany")
        with Image.open(PLUGIN / "assets/signup-flags/iso-atlas.png") as atlas:
            for code in countries:
                x, y = ((ord(letter) - ord("A")) * size
                        for letter, size in zip(code, (40, 30)))
                self.assertIsNotNone(atlas.crop((x, y, x + 40, y + 30)).getbbox(), code)
        prefs = BeautifulSoup(render_fixture()["page"], "html.parser")
        self.assertEqual({option["value"] for option in prefs.select("#alt_talent_country option")},
                         {"", *countries})
        self.assertEqual(render_fixture()["open_roles"]["talent_country"], "DE")
        self.assertEqual([choice["value"] for choice in render_fixture()["native_places"]["other"]],
                         ["other", "US-CA"])
        for surface in ("tracker", "blog", "page"):
            with self.subTest(surface=surface):
                soup = BeautifulSoup(render_fixture()[surface], "html.parser")
                for name, kind in (("alt_place", "places"), ("alt_extra_place", "places"),
                                   ("alt_industry", "industry"), ("alt_role", "role")):
                    select = soup.select_one(f"select[name={name}]")
                    self.assertFalse(select.has_attr("hidden"))
                    options = {option["value"]: option.get_text(strip=True)
                               for option in select.find_all("option") if option["value"]}
                    expected = taxonomy[kind]
                    if kind == "places":
                        self.assertEqual(set(options), {*expected, "other"})
                    else:
                        self.assertEqual(options, expected)
                    self.assertIsNotNone(soup.select_one(f"input[name={name}_tell]"))

    def test_search_keyboard_flags_and_rendered_contrast(self):
        for width in (375, 1280):
            with self.subTest(width=width), Browser(width=width, height=900) as page:
                render_document(page, render_fixture()["blog"])
                page.eval_js("window.LOCATIONS = " + LOCATIONS)
                page.eval_js("""
                    window.fetch = async () => ({ok: true, json: async () => LOCATIONS});
                    document.querySelector('.alt-digest-places').open = true;
                    const search = document.querySelector('[role=combobox]');
                    search.click();
                    search.value = 'ger';
                    search.dispatchEvent(new Event('input'));
                """)
                page.eval_js("new Promise(resolve => setTimeout(resolve, 400))", await_promise=True)
                page.eval_js("document.querySelector('[role=combobox]').dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowDown'}))")
                details = page.eval_js("""(() => {
                    const search = document.querySelector('[role=combobox]');
                    const active = document.getElementById(search.getAttribute('aria-activedescendant'));
                    const list = document.getElementById(search.getAttribute('aria-controls'));
                    return [search.getAttribute('aria-expanded'), active.textContent,
                        !!active.querySelector('.tit-signup-flag-atlas[aria-hidden=true]'), list.textContent.includes('Ghana'),
                        document.documentElement.scrollWidth <= innerWidth];
                })()""")
                self.assertEqual(details, ["true", "Germany", True, False, True])
                rows = page.eval_js(PROBE_JS)
                self.assertFalse(violations(rows), rows)
                selected = page.eval_js("""(() => {
                    const search = document.querySelector('[role=combobox]');
                    search.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter'}));
                    const form = search.closest('form');
                    form.elements.alt_list_layoff.checked = true;
                    form.elements.alt_email.value = 'fixture@example.test';
                    let submitted;
                    form.addEventListener('submit', event => {
                        event.preventDefault();
                        submitted = new FormData(form).get('alt_place');
                    });
                    form.requestSubmit();
                    search.click();
                    search.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'}));
                    return [form.elements.alt_place.value, submitted, search.value,
                        search.getAttribute('aria-expanded')];
                })()""")
                self.assertEqual(selected, ["DE", "DE", "Germany", "false"])

    def test_places_note_and_result_keep_dark_text_in_dark_theme(self):
        css = (PLUGIN / "assets/layoffs.css").read_text()
        form = render_fixture()["tracker"]
        with Browser(width=375, height=812) as page:
            for classes in ("", "entry-content", "wp-block-post-content"):
                with self.subTest(wrapper=classes):
                    render_document(page, f'<div class="{classes}"><div class="alt-wrap">{form}</div></div>')
                    page.eval_js("""
                        document.documentElement.dataset.theme = 'dark';
                        const style = document.head.appendChild(document.createElement('style'));
                        style.textContent = %s + `
                            body { color: var(--alt-ink); background: var(--alt-page); }
                            .alt-wrap p { color: var(--alt-ink); }
                        `;
                        document.querySelector('.alt-digest-places').open = true;
                        document.querySelector('[data-add-place]').click();
                        document.querySelector('[data-save-place]').click();
                    """ % json.dumps(css))
                    rows = {r["sel"]: r for r in page.eval_js(PROBE_JS)}
                    for selector in ("p.tit-signup-note", "p.tit-signup-result"):
                        self.assertEqual(rows[selector]["color"], "rgb(29,42,36)")
                        self.assertGreaterEqual(rows[selector]["ratio"], 4.5)


    def test_native_selects_submit_with_javascript_disabled(self):
        with Browser(width=375, height=812) as page:
            render_document(page, render_fixture()["blog"], javascript=False)
            result = page.eval_js("""(() => {
                const form = document.querySelector('.alt-digest-form');
                form.querySelector('details').open = true;
                form.elements.alt_place.value = 'ZW';
                form.elements.alt_industry.value = 'other';
                form.elements.alt_industry_tell.value = 'Fixture industry';
                const data = new FormData(form);
                return [form.elements.alt_place.getBoundingClientRect().width > 0,
                    !form.querySelector('[role=combobox]'), data.get('alt_place'),
                    data.get('alt_industry_tell'), document.documentElement.scrollWidth <= innerWidth];
            })()""")
            self.assertEqual(result, [True, True, "ZW", "Fixture industry", True])
