"""Signed-in app users get a Dashboard link in the blog header (Dk 2026-12-23).

The script runs in the browser because the blog page is cached and identical
for everyone. The real header (header.atr-header) has no sign-in link, only the
"Tailor my resume" button, so the script ADDS one link before that button's
group. Pinned: only with a finite, future session expiry; never twice; nothing
else on the page is touched; no header means no change and no error; the token
is never sent or stored.
"""
import json
import os
import re
import shutil
import subprocess
import textwrap

import unittest

PLUGIN = os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin", "ai-layoff-tracker")
SRC = open(os.path.join(PLUGIN, "includes", "header-dashboard-link.php"), encoding="utf-8").read()
SCRIPT = open(os.path.join(PLUGIN, "assets", "header-dashboard-link.js"), encoding="utf-8").read()
MAIN = open(os.path.join(PLUGIN, "ai-layoff-tracker.php"), encoding="utf-8").read()
NODE = shutil.which("node")
FAR = 4102444800


def _run(storage, has_header=True, phone=None):
    """A tiny fake of the real header: a buttons group holding the CTA link, plus an inline login CTA elsewhere."""
    harness = textwrap.dedent("""
        const store = %s;
        global.localStorage = { get length(){return Object.keys(store).length;},
          key:(i)=>Object.keys(store)[i], getItem:(k)=>store[k] ?? null };
        const mk = (tag) => ({ tag, attrs:{}, children:[], style:{}, parentNode:null,
          setAttribute(k,v){ this.attrs[k]=v; }, textContent:'',
          insertBefore(n, ref){ n.parentNode=this; this.children.splice(this.children.indexOf(ref),0,n); },
          appendChild(n){ n.parentNode=this; this.children.push(n); },
          querySelector(sel){ return find(this, sel); } });
        const find = (root, sel) => { for (const c of root.children) {
          if (sel.includes('data-alt-dashboard-link') && c.attrs['data-alt-dashboard-link']) return c;
          if (sel === 'a.wp-block-button__link' && c.cls === 'wp-block-button__link') return c;
          if (sel === '.wp-block-navigation__container' && c.cls === 'wp-block-navigation__container') return c;
          if (sel === '.atr-nav-cta' && c.cls === 'atr-nav-cta') return c;
          if (sel === '[data-alt-phone-menu]' && c.attrs['data-alt-phone-menu']) return c;
          const r = find(c, sel); if (r) return r; } return null; };
        const header = mk('header'); const group = mk('div'); group.cls='wp-block-buttons';
        const cta = mk('a'); cta.cls='wp-block-button__link'; cta.textContent='Tailor my resume';
        cta.parentNode = group; group.children.push(cta); cta.closest = (s)=> s==='.wp-block-buttons' ? group : null;
        const nav = mk('ul'); nav.cls = 'wp-block-navigation__container'; nav.parentNode = header; header.children.push(nav);
        group.parentNode = header; header.children.push(group);
        const pricing = mk('li'); pricing.textContent = 'Pricing'; pricing.parentNode = nav; nav.children.push(pricing);
        const navCta = mk('li'); navCta.cls = 'atr-nav-cta'; navCta.textContent = 'Tailor'; navCta.parentNode = nav; nav.children.push(navCta);
        const inline = mk('a'); inline.attrs.href='https://asktherecruiter.com/?login=1'; inline.textContent='Log in';
        if (%s !== null) global.window = { matchMedia: () => ({ matches: %s, addEventListener(){} }) };
        global.document = { createElement: mk,
          querySelector:(s)=> %s && s==='header.atr-header' ? header : null };
        %s
        %s
        console.log(JSON.stringify({
          added: header.children.filter(c=>c.attrs['data-alt-dashboard-link']==='1').map(c=>({text:c.textContent,href:c.attrs.href})),
          signin: header.children.filter(c=>c.attrs['data-alt-dashboard-link']==='signin').map(c=>({text:c.textContent,href:c.attrs.href})),
          order: header.children.filter(c=>c!==group&&c!==nav).map(c=>c.textContent),
          phoneMenu: nav.children.map(li=>li.children.length?li.children[0].textContent+'>'+li.children[0].attrs.href:li.textContent),
          jobs: header.children.filter(c=>c.attrs['data-alt-jobs-link']).map(c=>c.attrs.href),
          community: header.children.filter(c=>c.attrs['data-alt-community-link']).map(c=>c.attrs.href),
          ctaLast: header.children[header.children.length-1]===group,
          ctaText: cta.textContent, inline: inline.textContent + '|' + inline.attrs.href }));
    """) % (json.dumps(storage), "null" if phone is None else "true", "true" if phone else "false", "true" if has_header else "false", SCRIPT, "(function(){})();")
    out = subprocess.run([NODE, "-e", harness], capture_output=True, text=True, check=True).stdout
    return json.loads(out.strip().splitlines()[-1])


def _session(**kw):
    return {"sb-abcdefg-auth-token": json.dumps({"access_token": "x", **kw})}


@unittest.skipUnless(NODE, "node not installed")
class DashboardLink(unittest.TestCase):
    def test_signed_in_adds_one_dashboard_link_before_the_cta_and_changes_nothing_else(self):
        got = _run(_session(expires_at=FAR))
        self.assertEqual(got["added"], [{"text": "Dashboard", "href": "https://asktherecruiter.com/dashboard"}])
        self.assertTrue(got["ctaLast"])
        self.assertEqual(got["order"], ["Jobs", "Dashboard"])
        self.assertEqual(got["signin"], [])
        self.assertEqual(got["ctaText"], "Tailor my resume")
        self.assertEqual(got["inline"], "Log in|https://asktherecruiter.com/?login=1")

    def test_no_finite_future_session_adds_sign_in_only_and_never_throws(self):
        for storage in ({}, _session(), _session(expires_at=0), _session(expires_at=1),
                        _session(expires_at="soon"), {"sb-abcdefg-auth-token": "not json"},
                        {"other-key": json.dumps({"access_token": "x", "expires_at": FAR})}):
            with self.subTest(storage=storage):
                got = _run(storage)
                self.assertEqual(got["added"], [])
                self.assertEqual(got["signin"], [{"text": "Log in", "href": "https://asktherecruiter.com/?login=1"}])
                self.assertEqual(got["inline"], "Log in|https://asktherecruiter.com/?login=1")

    def test_an_expired_access_token_with_a_refresh_token_still_shows_dashboard(self):
        # The access token lasts about an hour and only the app refreshes it (30 Dec 2026).
        got = _run(_session(expires_at=1, refresh_token="r"))
        self.assertEqual(got["added"], [{"text": "Dashboard", "href": "https://asktherecruiter.com/dashboard"}])
        self.assertEqual(got["signin"], [])

    def test_an_expired_access_token_without_a_refresh_token_shows_log_in(self):
        for extra in ({}, {"refresh_token": ""}, {"refresh_token": 5}):
            with self.subTest(extra=extra):
                got = _run(_session(expires_at=1, **extra))
                self.assertEqual(got["added"], [])
                self.assertEqual(got["signin"], [{"text": "Log in", "href": "https://asktherecruiter.com/?login=1"}])

    def test_the_stored_session_going_away_at_sign_out_turns_the_bar_back_to_log_in(self):
        self.assertEqual(_run(_session(expires_at=1, refresh_token="r"))["signin"], [])
        self.assertEqual(_run({})["added"], [])

    def test_jobs_is_shown_to_everyone_signed_in_or_not(self):
        for storage in ({}, _session(expires_at=FAR)):
            with self.subTest(storage=storage):
                self.assertEqual(_run(storage)["jobs"], ["https://asktherecruiter.com/jobs"])

    def test_community_shows_only_to_a_signed_in_member_and_is_hidden_when_unknown(self):
        member = {**_session(expires_at=FAR), "atr_community_member": "1"}
        got = _run(member)
        self.assertEqual(got["community"], ["https://community.asktherecruiter.com/"])
        self.assertEqual(got["order"], ["Jobs", "Community", "Dashboard"])
        for storage in (_session(expires_at=FAR), {**_session(expires_at=FAR), "atr_community_member": "0"},
                        {"atr_community_member": "1"}, {**_session(expires_at=1), "atr_community_member": "1"}):
            with self.subTest(storage=storage):
                self.assertEqual(_run(storage)["community"], [])

    def test_phone_menu_lists_jobs_for_everyone_and_community_only_for_a_signed_in_member(self):
        jobs = "Jobs>https://asktherecruiter.com/jobs"
        comm = "Community>https://community.asktherecruiter.com/"
        self.assertEqual(_run({})["phoneMenu"], ["Pricing", jobs, "Tailor"])
        self.assertEqual(_run(_session(expires_at=FAR))["phoneMenu"], ["Pricing", jobs, "Tailor"])
        member = {**_session(expires_at=FAR), "atr_community_member": "1"}
        self.assertEqual(_run(member)["phoneMenu"], ["Pricing", jobs, comm, "Tailor"])
        self.assertEqual(_run({"atr_community_member": "1"})["phoneMenu"], ["Pricing", jobs, "Tailor"])

    def test_signed_in_on_a_phone_the_button_is_short_so_it_fits_beside_dashboard(self):
        self.assertEqual(_run(_session(expires_at=FAR), phone=True)["ctaText"], "Tailor")
        self.assertEqual(_run(_session(expires_at=FAR), phone=False)["ctaText"], "Tailor my resume")
        self.assertIn("(max-width:1100px)", SCRIPT)
        self.assertEqual(_run({}, phone=True)["ctaText"], "Start free")

    def test_a_page_without_the_header_is_left_alone(self):
        self.assertEqual(_run(_session(expires_at=FAR), has_header=False)["added"], [])
        self.assertEqual(_run({}, has_header=False)["signin"], [])


class Wiring(unittest.TestCase):
    def test_script_never_sends_or_stores_the_token_and_is_enqueued_from_a_file(self):
        self.assertIsNone(re.search(r"fetch\(|XMLHttpRequest|sendBeacon|setItem|document\.cookie", SCRIPT))
        self.assertNotIn("<script", SRC)
        self.assertIn("wp_enqueue_script('alt-header-dashboard-link'", SRC)
        self.assertIn("header-dashboard-link.php", MAIN)

    def test_the_bar_script_loads_on_every_front_end_page_so_both_trackers_and_the_blog_share_it(self):
        body = SRC.split("function alt_header_dashboard_link_enqueue()")[1].split("add_action")[0]
        self.assertIn("is_admin()", body)
        self.assertIsNone(re.search(r"is_(page|singular|single|front_page|home|category|archive)\(|has_shortcode|get_the_ID|\$post", body))

    def test_on_phones_the_bar_hides_both_links_because_the_menu_lists_them(self):
        css = open(os.path.join(PLUGIN, "includes", "blog-legacy-css.php"), encoding="utf-8").read()
        phone = css.split("@media (max-width: 600px){")[-1].split("}\n@media")[0]
        self.assertIn(".atr-header [data-alt-jobs-link] { display: none !important; }", phone)
        self.assertIn(".atr-header [data-alt-community-link] { display: none !important; }", phone)

    def test_a_members_bar_may_wrap_where_it_does_not_fit_one_row(self):
        css = open(os.path.join(PLUGIN, "includes", "blog-legacy-css.php"), encoding="utf-8").read()
        self.assertIn("atr-has-community", SCRIPT)
        self.assertRegex(css, r"max-width: 1240px\)\{\s*\.atr-header\.atr-has-community \{ flex-wrap: wrap !important;")

    def test_phone_menu_items_are_hidden_above_600px_where_the_bar_shows_them(self):
        css = open(os.path.join(PLUGIN, "includes", "blog-legacy-css.php"), encoding="utf-8").read()
        self.assertRegex(css, r"@media \(min-width: 601px\)\{\s*\.atr-header \.atr-nav-phone-only \{ display: none !important; \}")

    def test_escape_closes_open_header_submenus_and_refocuses_the_toggle(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        js = textwrap.dedent("""
            var handlers = {}; var log = [];
            var toggle = {click: function(){ log.push('click'); }, focus: function(){ log.push('focus'); }};
            global.document = {
              addEventListener: function(t, f){ handlers[t] = f; },
              querySelectorAll: function(sel){ return sel.indexOf('aria-expanded="true"') > -1 ? [toggle] : []; },
              querySelector: function(){ return null; }, getElementById: function(){ return null; }
            };
            global.window = {};
            %s
            handlers.keydown({key: 'a'});
            handlers.keydown({key: 'Escape'});
            console.log(log.join(','));
        """) % SCRIPT
        out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.stdout.strip(), "click,focus", out.stderr)


if __name__ == "__main__":
    unittest.main()

