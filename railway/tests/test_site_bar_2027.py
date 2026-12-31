"""One top bar for the whole site (Dk 2026-12-30): off by default, easy rollback, every old link kept, menus close."""
import os
import re
import shutil
import subprocess
import textwrap
import unittest

PLUGIN = os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin", "ai-layoff-tracker")


def read(*parts):
    with open(os.path.join(PLUGIN, *parts), encoding="utf-8") as f:
        return f.read()


PHP = read("includes", "site-bar-2027.php")
JS = read("assets", "site-bar-2027.js")
CSS = read("assets", "site-bar-2027.css")
MAIN = read("ai-layoff-tracker.php")


class Switch(unittest.TestCase):
    def test_off_unless_the_option_says_on_or_a_preview_is_asked_for(self):
        self.assertIn("get_option('alt_bar_2027', 'on') !== 'off'", PHP)
        self.assertIn("$_GET['bar'] === '2027'", PHP)

    def test_a_file_outside_the_plugin_folder_switches_it_off_without_wp_admin(self):
        self.assertIn("uploads/alt-switches/bar-2027-off", PHP)
        self.assertRegex(PHP, r"if \(alt_bar_2027_flag_off\(\)\) return false;")

    def test_off_means_no_script_and_no_stylesheet(self):
        self.assertRegex(PHP, r"function alt_bar_2027_enqueue\(\) \{\s*if \(!alt_bar_2027_on\(\)\) return;")

    def test_the_include_is_guarded_in_the_main_file(self):
        self.assertRegex(MAIN, r"is_readable\(\$alt_site_bar\)")


class Bar(unittest.TestCase):
    def test_the_old_header_is_hidden_only_after_the_bar_is_built(self):
        self.assertIn("header.atr-header.alt-bar-on > *:not(.alt-bar)", CSS)
        self.assertRegex(JS, r"hdr\.className\+=' alt-bar-on'")

    def test_one_row_only_the_section_links_live_in_the_page_as_plain_links(self):
        self.assertNotIn("alt-bar-sec ", CSS)
        self.assertIn("alt-bar-chips", JS)
        self.assertIn("alt-bar-foot", JS)

    def test_no_old_section_link_is_dropped(self):
        for url in ("methodology/", "sources/", "press/", "ai-quotes/", "places/", "recall/",
                    "/blog/category/career-growth/", "/blog/category/salary-negotiation/",
                    "/blog/students/", "first-resume-with-no-experience/", "/pricing", "#atr-newsletter"):
            self.assertIn(url, JS)

    def test_wording_matches_the_homepage(self):
        for text in ("Tools", "Trackers", "See my match score", "Find a job", "Log in", "Tell me when you launch"):
            self.assertIn(text, JS)
        self.assertNotIn("Sign in", JS)

    def test_community_is_not_in_the_bar_for_anyone_it_lives_in_the_footer(self):
        self.assertNotIn("community.asktherecruiter.com", JS)
        self.assertNotIn("atr_community_member", JS)

    def test_menus_close_on_second_click_outside_tap_escape_focus_away_and_link(self):
        for needle in ("wasOpen", "'pointerdown'", "'focusin'", "e.key==='Escape'", "t.closest('a')"):
            self.assertIn(needle, JS)

    def test_no_log_out_item_until_the_apps_logout_page_is_live_and_never_a_local_token_wipe(self):
        # Interim (sandbox 7478 not live): a fake or partial sign-out would leave resume text on a shared computer.
        # When /logout is live, put the item back pointing at APP+'/logout' and change this test.
        self.assertNotIn("Log out", JS)
        self.assertNotIn("removeItem", JS)

    def test_no_network_call_and_no_secret(self):
        self.assertIsNone(re.search(r"fetch\(|XMLHttpRequest|sendBeacon|document\.cookie", JS))


@unittest.skipUnless(shutil.which("node"), "node not installed")
class Behaviour(unittest.TestCase):
    def run_script(self, signed_in, member, session=None):
        js = textwrap.dedent("""
            var store = %s;
            global.localStorage = {length: Object.keys(store).length, key: function(i){return Object.keys(store)[i];}, getItem: function(k){return store[k]||null;}, removeItem: function(k){delete store[k];}};
            global.location = {pathname: '/blog/ai-layoff-tracker/', reload: function(){}};
            function node(tag){var n={tag:tag,children:[],className:'',style:{},attrs:{},hidden:false,_h:'',
              set innerHTML(v){this._h=v;}, get innerHTML(){return this._h;},
              appendChild:function(c){this.children.push(c);return c;}, setAttribute:function(k,v){this.attrs[k]=v;}, removeAttribute:function(){},
              querySelector:function(sel){ if(sel==='.alt-bar')return this.children.filter(function(c){return c.className==='alt-bar';})[0]||null; if(sel==='a[href="/"]')return null; return null;},
              querySelectorAll:function(){return [];}, addEventListener:function(){}, contains:function(){return false;}, cloneNode:function(){return node('a');}};return n;}
            var hdr = node('header');
            var out = [];
            global.document = {documentElement:{classList:{add:function(){},remove:function(){}}}, querySelector:function(sel){return sel==='header.atr-header'?hdr:null;}, createElement:node, addEventListener:function(){}};
            %s
            var bar = hdr.children[0];
            console.log(JSON.stringify({built: !!bar, cls: hdr.className, html: bar.children.concat(bar.children[0].children).map(function(c){return c._h||'';}).join('|')}));
        """) % (
            ("{'sb-abcdefg-auth-token': JSON.stringify(%s)%s}" % (session or "{access_token:'x',expires_at:4102444800,user:{email:'a@b.co'}}", ",'atr_community_member':'1'" if member else "")) if signed_in else "{}",
            JS,
        )
        out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def test_signed_out_bar_has_log_in_and_the_launch_button_but_no_community(self):
        o = self.run_script(False, False)
        self.assertIn("alt-bar-on", o)
        self.assertIn("Log in", o)
        self.assertIn("Tell me when you launch", o)
        self.assertNotIn("Career profile", o)

    def test_an_expired_access_token_with_a_refresh_token_is_still_signed_in(self):
        o = self.run_script(True, False, "{access_token:'x',expires_at:1,refresh_token:'r',user:{email:'a@b.co'}}")
        self.assertIn("Career profile", o)
        self.assertNotIn(">Log in<", o)

    def test_an_expired_access_token_without_a_refresh_token_is_signed_out(self):
        o = self.run_script(True, False, "{access_token:'x',expires_at:1}")
        self.assertIn("Log in", o)
        self.assertNotIn("Career profile", o)
    def test_the_name_menu_shows_a_first_name_or_account_never_an_email(self):
        named = self.run_script(True, False, "{access_token:'x',expires_at:4102444800,user:{email:'a@b.co',user_metadata:{full_name:'Jordan Lee'}}}")
        self.assertIn("Jordan", named)
        self.assertNotIn("Lee", named)
        for meta in ("", "user_metadata:{full_name:'a@b.co'},", "user_metadata:{},"):
            with self.subTest(meta=meta):
                o = self.run_script(True, False, "{access_token:'x',expires_at:4102444800,%suser:{email:'a@b.co'}}" % meta)
                self.assertIn("Account", o)
                self.assertNotIn("a@b.co", o)

    def test_signed_in_member_menu_has_account_and_no_community_log_out_or_log_in_link(self):
        o = self.run_script(True, True)
        self.assertIn("Career profile", o)
        self.assertNotIn("Community", o)
        self.assertNotIn('Log out', o)
        self.assertIn('>Home</a>', o)
        self.assertNotIn(">Log in<", o)


if __name__ == "__main__":
    unittest.main()


class SwitchWorkflow(unittest.TestCase):
    def test_bar_switch_workflow_writes_and_removes_the_off_file(self):
        wf = open(os.path.join(PLUGIN, "..", "..", ".github", "workflows", "bar-switch.yml"), encoding="utf-8").read()
        self.assertIn("bar-2027-off", wf)
        self.assertIn("alt-switches", wf)
        self.assertIn("workflow_dispatch", wf)
        self.assertNotIn("blog-look", wf)


class DarkContrast(unittest.TestCase):
    def test_foot_and_chips_take_light_text_when_the_device_asks_for_dark_too(self):
        css = read("assets", "site-bar-2027.css")
        self.assertRegex(css, r'prefers-color-scheme: dark\) \{ html:not\(\[data-theme="light"\]\) \.alt-bar-chips, html:not\(\[data-theme="light"\]\) \.alt-bar-foot')


class LooksLikeTheAppHome(unittest.TestCase):
    def test_wordmark_nav_pill_and_burger_match_the_app_home_header(self):
        css = read("assets", "site-bar-2027.css")
        self.assertRegex(css, r"\.alt-bar-logo span \{[^}]*Hanken Grotesk[^}]*font-size: 21px")
        self.assertIn("--ab-muted: #404858", css)
        self.assertIn(".alt-bar a.alt-bar-link { color: var(--ab-muted); }", css)
        self.assertRegex(css, r"\.alt-bar-pill \{[^}]*min-height: 44px[^}]*font-weight: 800")
        self.assertRegex(css, r"\.alt-bar-burger \{[^}]*width: 44px; height: 44px[^}]*background: none")

    def test_the_sticky_strip_rule_is_a_real_rule_not_nested_under_the_drawer(self):
        css = read("assets", "site-bar-2027.css")
        self.assertRegex(css, r"(?m)^html\.alt-bar-open #alt-atr-bar \{ display: none !important; \}")


class LoginLinkGoesToSignIn(unittest.TestCase):
    def test_log_in_in_bar_drawer_and_footer_is_the_app_sign_in_page(self):
        js = read("assets", "site-bar-2027.js")
        self.assertNotIn("login=1", js)
        self.assertEqual(js.count("a(APP+'/signin','Log in'"), 2)
        self.assertNotIn("login=1", read("includes", "site-footer.php"))
        self.assertNotIn("login=1", read("assets", "header-dashboard-link.js"))

    def test_phone_menu_height_uses_the_visible_viewport(self):
        self.assertIn("max-height: calc(100dvh - 80px)", read("assets", "site-bar-2027.css"))
