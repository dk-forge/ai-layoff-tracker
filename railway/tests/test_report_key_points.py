"""Key points and FAQ on report pages: pure PHP run under the php CLI."""
import json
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
        self.assertIn("No verified cut", text)

    def test_template_places_the_block_after_the_export_card(self):
        card_end = TEMPLATE.index("</article>")
        self.assertGreater(TEMPLATE.index("alt_report_key_points_html"), card_end)

    def test_largest_cut_and_industry_use_verified_rows_only(self):
        start = TEMPLATE.index("alt_kp_co =")
        block = TEMPLATE[start:TEMPLATE.index("alt_report_key_points_html", start)]
        self.assertEqual(block.count("announced=0"), 2, block)


if __name__ == "__main__":
    unittest.main()
