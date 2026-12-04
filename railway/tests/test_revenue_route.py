"""Offline attribution and placement checks for tracker revenue routes."""
import json
import re
import unittest
from urllib.parse import parse_qs, urlsplit

from cdp import Browser
from test_atr_signup_cta import PLUGIN, _hrefs, _run_php
from test_digest_route_is_findable import _Rendered

TEMPLATES = PLUGIN / 'templates'
SUBSCRIBE = PLUGIN / 'includes/subscribe.php'
SIGNUP_HELPERS = re.findall(
    r'^function alt_digest_(?:form_action|signup_url|signup_campaign|signup_utm)\(.*?^\}',
    SUBSCRIBE.read_text(), re.M | re.S,
)


def signup_urls():
    return _run_php("""
function admin_url($path) { return 'https://example.test/blog/wp-admin/' . $path; }
function home_url($path) { return 'https://example.test/blog' . $path; }
function get_query_var($name) { return $GLOBALS['fixture_dimension'] ?? ''; }
""" + '\n'.join(SIGNUP_HELPERS) + """
echo alt_digest_form_action('layoff') . "\n";
foreach (array('country', 'state', 'industry') as $dim) {
    $GLOBALS['fixture_dimension'] = $dim;
    echo alt_digest_form_action('facet') . "\n";
}
echo alt_digest_signup_url('digest_edition') . "\n";
$_GET = array('utm_source' => 'ai-layoff-tracker', 'utm_medium' => 'referral',
              'utm_campaign' => 'digest_edition', 'utm_content' => 'newsletter');
echo alt_digest_form_action('layoff') . "\n";
$_GET['utm_campaign'] = array('bad');
echo alt_digest_form_action('layoff') . "\n";
echo alt_digest_form_action('post') . "\n";
""").splitlines()


class RevenueRoute(unittest.TestCase):
    def test_newsletter_action_and_referral_keep_page_type(self):
        for url, campaign in zip(signup_urls(), (
            'tracker_home', 'facet_country', 'facet_state', 'facet_industry',
            'digest_edition', 'digest_edition', 'tracker_home', None,
        ), strict=True):
            with self.subTest(campaign=campaign, url=url):
                parts = urlsplit(url)
                self.assertEqual(parts.netloc, 'example.test')
                if parts.fragment:
                    self.assertEqual(parts.fragment, 'alt-digest')
                    self.assertEqual(parts.path, '/blog/ai-layoff-tracker/')
                else:
                    self.assertEqual(parts.path, '/blog/wp-admin/admin-post.php')
                expected = {} if campaign is None else {
                    'utm_source': ['ai-layoff-tracker'], 'utm_medium': ['referral'],
                    'utm_campaign': [campaign], 'utm_content': ['newsletter'],
                }
                self.assertEqual(parse_qs(parts.query), expected)
        self.assertIn('esc_url(alt_digest_form_action($context))', SUBSCRIBE.read_text())

    def test_automated_templates_wire_both_routes(self):
        for path, cta, signup in (
            ('page-tracker.php', "alt_atr_cta_line_html('tracker_home')", "alt_digest_subscribe_form('layoff')"),
            ('page-company-directory.php', 'alt_layoff_resume_line_html($alt_label', "alt_digest_placement('company')"),
            ('page-company-index.php', "alt_atr_cta_line_html('directory_letter')", 'alt_digest_placement($alt_index_campaign)'),
            ('page-facet.php', "alt_atr_cta_facet_html($alt_f['dim']", "alt_digest_placement('facet')"),
            ('single-layoff.php', "alt_atr_cta_line_html('entry')", "alt_digest_placement('entry')"),
            ('page-ai-quotes.php', "alt_atr_cta_line_html('ai_quotes')", "alt_digest_placement('quotes')"),
            ('page-report.php', 'alt_atr_cta_line_html($alt_report_campaign)', 'alt_digest_placement($alt_report_campaign)'),
            ('page-quarterly-report.php', "alt_atr_cta_line_html('report_snapshot')", "alt_digest_placement('report_snapshot')"),
            ('page-editions.php', 'alt_atr_cta_line_html($alt_edition_campaign)', 'alt_digest_placement($alt_edition_campaign)'),
        ):
            with self.subTest(path=path):
                source = (TEMPLATES / path).read_text()
                self.assertIn(cta, source)
                self.assertIn(signup, source)

    def test_inline_cta_replaces_floating_bar_when_rendered(self):
        html = _run_php("""
$GLOBALS['alt_test_tracker'] = true;
echo alt_atr_cta_line_html('entry');
alt_atr_cta_sticky_bar();
""")
        (url,) = _hrefs(html)
        self.assertEqual(parse_qs(urlsplit(url).query)['utm_campaign'], ['entry'])
        self.assertNotIn('id="alt-atr-bar"', html)

    def test_standalone_pages_link_to_the_tagged_hub_form(self):
        for path, placement in (
            ('includes/digest-public-archive.php', 'alt_digest_signup_url($campaign)'),
            ('includes/public-logs.php', "alt_digest_signup_url('public_log')"),
            ('templates/page-chart-embed.php', "alt_digest_signup_url('embed')"),
            ('templates/page-widget.php', "alt_digest_signup_url('widget')"),
        ):
            with self.subTest(path=path):
                self.assertIn(placement, (PLUGIN / path).read_text())

    def test_signup_submit_event_carries_the_campaign(self):
        action, *_ = signup_urls()
        script = (PLUGIN / 'assets/reach.js').read_text()
        html = f"""<form action="{action}" class="alt-digest-form" data-alt-context="layoff">
            <input name="alt_email" value="reader@example.test">
        </form>
        <script>const events = []; function gtag(...event) {{ events.push(event); }}</script>
        <script>{script}</script>"""
        with Browser(375, 812) as page:
            page.eval_js('document.write(' + json.dumps(html) + '); document.close();')
            events = page.eval_js("""
                document.querySelector('form').dispatchEvent(new Event('submit', {bubbles: true}));
                events;
            """)
        self.assertEqual(events, [['event', 'digest_signup', {
            'surface': 'layoff', 'page_type': 'other', 'campaign': 'tracker_home',
        }]])


class MobileRevenueRoute(_Rendered):
    def test_tracker_cta_is_on_screen_and_in_flow_at_375(self):
        with Browser(375, 812) as page:
            self._page(page, self._html())
            box = page.eval_js("""(() => {
                const link = document.querySelector('.alt-hero-cta-m a');
                const box = link.getBoundingClientRect();
                const hit = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
                const position = getComputedStyle(link.parentElement).position;
                const figure = document.querySelector('.alt-hero-figure').getBoundingClientRect();
                return { top: box.top, bottom: box.bottom, left: box.left, right: box.right,
                         hit: hit === link, position, figureTop: figure.top };
            })()""")
        self.assertEqual(box['position'], 'static')
        self.assertTrue(box['hit'], box)
        self.assertGreaterEqual(box['top'], 0)
        self.assertLessEqual(box['bottom'], min(812, box['figureTop']))
        self.assertGreaterEqual(box['left'], 0)
        self.assertLessEqual(box['right'], 375)

    def test_automated_page_ctas_stay_in_flow_at_375(self):
        calls = (
            "alt_layoff_resume_line_html('An example employer')",
            "alt_atr_cta_facet_html('country', 'United Kingdom')",
            "alt_atr_cta_facet_html('state', 'New York')",
            "alt_atr_cta_facet_html('industry', 'Professional and business services')",
            *(f"alt_atr_cta_line_html('{surface}')" for surface in (
                'directory', 'directory_letter', 'entry', 'ai_quotes', 'report_week',
                'report_month', 'report_quarter', 'report_year', 'report_archive',
                'report_snapshot', 'editions', 'edition',
            )),
        )
        with Browser(375, 812) as page:
            for call in calls:
                with self.subTest(call=call):
                    cta = _run_php(f"echo {call}; alt_atr_cta_sticky_bar();")
                    html = ('<!doctype html><meta name="viewport" content="width=device-width">'
                            '<style>main{padding:0 18px;font:16px system-ui}</style>'
                            f'<main><h1>Layoff records</h1>{cta}<p id="records">Source-linked records</p></main>')
                    page.call('Page.setDocumentContent', {
                        'frameId': page.call('Page.getFrameTree')['frameTree']['frame']['id'],
                        'html': html,
                    })
                    box = page.eval_js("""(() => {
                        const container = document.querySelector('.alt-atr-cta');
                        const link = container.querySelector('a');
                        const b = link.getBoundingClientRect();
                        const hit = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
                        return { top: b.top, bottom: b.bottom, left: b.left, right: b.right,
                                 position: getComputedStyle(container).position, hit: hit === link,
                                 bodyTop: document.getElementById('records').getBoundingClientRect().top };
                    })()""")
                    self.assertEqual(box['position'], 'static')
                    self.assertTrue(box['hit'], box)
                    self.assertGreaterEqual(box['top'], 0)
                    self.assertLessEqual(box['bottom'], min(812, box['bodyTop']))
                    self.assertGreaterEqual(box['left'], 0)
                    self.assertLessEqual(box['right'], 375)

    def test_embed_footer_and_widget_links_fit_the_mobile_frames(self):
        helper = re.search(
            r'^function alt_resume_cta_url\(.*?^\}',
            (PLUGIN / 'ai-layoff-tracker.php').read_text(), re.M | re.S,
        ).group()
        for template, css, height, cta, campaign in (
            ('page-chart-embed.php', 'layoffs.css', 400, '.alt-embed-foot a[rel~="nofollow"]', 'embed'),
            ('page-widget.php', 'widget.css', 280, '.alt-widget-cta', 'widget'),
        ):
            with self.subTest(template=template):
                html = _run_php("""
define('ABSPATH', '/');
define('ALT_PLUGIN_URL', 'https://example.test/plugin/');
define('ALT_VERSION', 'test');
function home_url($path) { return 'https://example.test/blog' . $path; }
function rest_url($path) { return home_url('/wp-json/' . $path); }
function includes_url($path) { return home_url('/wp-includes/' . $path); }
function language_attributes() { echo 'lang="en"'; }
function bloginfo($key) { echo 'UTF-8'; }
function esc_url_raw($url) { return $url; }
function wp_json_encode($value, $flags = 0) { return json_encode($value, $flags); }
""" + helper + '\n' + '\n'.join(SIGNUP_HELPERS) +
                    f"\nrequire {json.dumps(str(TEMPLATES / template))};")
                html = re.sub(r'<script\b[^>]*>.*?</script>', '', html, flags=re.S)
                html = re.sub(r'<link rel="stylesheet"[^>]*>', '', html)
                html = html.replace('</head>', '<style>' + (PLUGIN / 'assets' / css).read_text() + '</style></head>')
                with Browser(375, height) as page:
                    self._page(page, html)
                    result = page.eval_js(f"""(() => {{
                        const link = document.querySelector({json.dumps(cta)});
                        const b = link.getClientRects()[0];
                        const foot = document.querySelector('.alt-embed-foot');
                        return {{ bottom: b.bottom, href: link.href, visible:
                            document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2) === link,
                            overlap: foot && foot.getBoundingClientRect().top <
                                document.querySelector('.alt-embed-shell').getBoundingClientRect().bottom }};
                    }})()""")
                self.assertTrue(result['visible'], result)
                self.assertFalse(result['overlap'], result)
                self.assertLessEqual(result['bottom'], height)
                self.assertEqual(parse_qs(urlsplit(result['href']).query)['utm_campaign'], [campaign])
                self.assertIn(f'utm_campaign={campaign}&amp;utm_content=newsletter', html)
