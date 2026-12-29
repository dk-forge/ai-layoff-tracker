"""Key points and FAQ on report pages: pure PHP run under the php CLI."""
from html import unescape
import json
from urllib.parse import parse_qsl, urlsplit
import re
import unittest
from pathlib import Path
import subprocess

PLUGIN = Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker"
REPORT = (PLUGIN / "includes" / "report-seo.php").read_text()
TEMPLATE = (PLUGIN / "templates" / "page-report.php").read_text()


def _fn(name):
    m = re.search(r"function " + re.escape(name) + r"\(.*?\n}\n", REPORT, re.S)
    assert m, name
    return m.group(0)


def _php(code):
    p = subprocess.run(["php", "-r", code], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


STUBS = ("function esc_html($v){return htmlspecialchars($v);}"
         "function wp_json_encode($v,$f=0){return json_encode($v,$f);}")
DATA = ("['label'=>'November 2026','kind'=>'Monthly','us'=>false,'jobs'=>31000,'entries'=>240,"
        "'countries'=>38,'ai_jobs'=>4200,'ai_pct'=>14,'delta'=>-12,'prev_label'=>'October 2026',"
        "'top_company'=>'Acme','top_jobs'=>3000,'top_industry'=>'Technology']")


class KeyPoints(unittest.TestCase):
    def run_php(self, data):
        code = STUBS + _fn("alt_report_key_points") + _fn("alt_report_key_points_html") + \
            "$c=alt_report_key_points(%s); echo json_encode([$c, alt_report_key_points_html($c)]);" % data
        return _php(code)

    def test_points_and_faq_come_from_the_period_figures(self):
        c, html = self.run_php(DATA)
        text = " ".join(c["points"])
        for want in ("31,000", "240", "38 countries", "4,200", "12% below October 2026", "Acme", "Technology"):
            self.assertIn(want, text)
        self.assertEqual(len(c["faq"]), 3)
        self.assertIn("November 2026", c["faq"][0][0])
        self.assertIn("effective date", c["faq"][0][1])

    def test_schema_is_built_from_the_visible_faq(self):
        c, html = self.run_php(DATA)
        ld = json.loads(re.search(r'application/ld\+json">(.*?)</script>', html, re.S).group(1))
        self.assertEqual(ld["@type"], "FAQPage")
        self.assertEqual([q["name"] for q in ld["mainEntity"]], [f[0] for f in c["faq"]])
        for q in ld["mainEntity"]:
            self.assertIn(q["acceptedAnswer"]["text"].split(".")[0][:30], html)

    def test_empty_period_renders_nothing(self):
        c, html = self.run_php("['label'=>'December 2026','jobs'=>0,'entries'=>0]")
        self.assertIsNone(c)
        self.assertEqual(html, "")

    def test_missing_figures_drop_their_sentences(self):
        c, html = self.run_php("['label'=>'2026','us'=>true,'jobs'=>500,'entries'=>5]")
        text = " ".join(c["points"])
        self.assertNotIn("0 countries", text)
        self.assertNotIn("Largest single cut", text)
        self.assertIn("No documented cut", text)

    def test_template_places_the_block_after_the_export_card(self):
        card_end = TEMPLATE.index("</article>")
        self.assertGreater(TEMPLATE.index("alt_report_key_points_html"), card_end)

    def test_largest_cut_and_industry_use_verified_rows_only(self):
        start = TEMPLATE.index("alt_kp_co =")
        block = TEMPLATE[start:TEMPLATE.index("alt_report_key_points_html", start)]
        self.assertEqual(block.count("announced=0"), 2, block)


class VerifiedRankings(unittest.TestCase):
    def test_rankings_match_effective_verified_headline(self):
        import sqlite3

        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE cuts(id, company, job_count, layoff_date, country, state,
                              ai_explicit, industry, announced, superset_of, source_url);
            INSERT INTO cuts VALUES
              (1,'Filed',100,'2026-12-01','US','CA',0,'Tech',0,0,''),
              (2,'Plan',300,'2026-12-02','FR','',0,'Building',1,0,''),
              (3,'Filed',500,'2026-12-03','US','CA',1,'Tech',1,0,''),
              (4,'Member',200,'2026-12-04','US','CA',0,'Tech',0,1,''),
              (5,'Prior',600,'2026-11-30','US','CA',0,'Tech',0,0,'');
        """)

        def query(marker):
            sql = TEMPLATE.split(marker, 1)[1].split('"SELECT', 1)[1].split('"', 1)[0]
            sql = "SELECT" + sql
            sql = sql.replace('$t ', 'cuts ').replace('$geo', '')
            sql = sql.replace('$alt_t', 'cuts').replace('$alt_geo', '').replace('%s', '?')
            return db.execute(sql, ('2026-12-01', '2026-12-31')).fetchall()

        db.create_function("MONTH", 1, lambda value: int(value[5:7]))
        with self.subTest(scope="headline"):
            stats = query('function alt_report_period_stats(')[0]
            self.assertEqual((stats[1], stats[-2], stats[-1]), (100, 900, 1))
        with self.subTest(scope="verified monthly AI share"):
            self.assertEqual(query('$rows = $wpdb->get_results($wpdb->prepare('),
                             [(12, 100, 0)])

        for name, expected in [('largest', 'Filed'), ('inds', 'Tech'), ('top_co', 'Filed')]:
            with self.subTest(ranking=name):
                rows = query('$alt_' + name + ' = $wpdb->get_results')
                self.assertEqual([r[:2] for r in rows], [(expected, 100)])

    def test_report_receipts_keep_the_verified_filter(self):
        link = TEMPLATE.split('$alt_rlink = function', 1)[1].split('};', 1)[0]
        self.assertIn("'stage' => 'verified'", link)

    def test_ai_footer_opens_the_same_verified_period_and_country(self):
        helper = TEMPLATE[TEMPLATE.index("$alt_rlink = function"):TEMPLATE.index("$alt_cur = alt_report_period_stats")]
        footer = re.search(r'<p class="alt-op-aiwords-foot">.*?</p>', TEMPLATE, re.S).group()
        stubs = ("function home_url($path){return $path;}"
                 "function add_query_arg($args,$path){return $path.'?'.http_build_query($args);}"
                 "function esc_url($url){return htmlspecialchars($url);}")
        for us in (True, False):
            setup = "$alt_from='2026-12-28'; $alt_to='2027-01-03'; $alt_us=" + json.dumps(us) + ";"
            href = _php(stubs + setup + helper + "ob_start(); ?>" + footer +
                        "<?php echo json_encode(ob_get_clean());")
            url = urlsplit(unescape(re.search(r'href="([^"]+)"', href).group(1)))
            expected = {"ai": "1", "stage": "verified", "date_basis": "effective",
                        "from": "2026-12-28", "to": "2027-01-03"}
            if us:
                expected["country"] = "United States"
            self.assertEqual(url.path, "/ai-layoff-tracker/")
            self.assertEqual(dict(parse_qsl(url.query)), expected)

    def test_report_explains_ai_attribution_without_blame(self):
        self.assertNotIn("blamed on AI", TEMPLATE)
        self.assertNotIn("in the employer's own words", TEMPLATE)
        self.assertNotIn("by the employer", _fn("alt_report_key_points"))
        self.assertNotIn("blamed on AI", _fn("alt_report_key_points"))
        self.assertIn("cited AI as the cause", TEMPLATE)


if __name__ == "__main__":
    unittest.main()
