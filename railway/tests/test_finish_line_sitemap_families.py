"""The weekly finish-line page list must take in EVERY tracker sitemap family the
plugin publishes, not only layoffs-sitemap and company-layoffs-sitemap. A family
left out would let the run claim complete page coverage without it (Codex P2 on 1028)."""
import os
import re
import unittest

WF = os.path.join(os.path.dirname(__file__), "..", "..", ".github", "workflows", "finish-line.yml")
BASE = "https://asktherecruiter.com/blog/"
TRACKER = ["layoffs-sitemap.xml", "layoffs-sitemap7.xml", "company-layoffs-sitemap.xml",
           "layoff-facets-sitemap.xml", "layoff-facet-combos-sitemap.xml", "layoff-reports-sitemap.xml",
           "layoff-ai-year-sitemap.xml", "layoff-editions-sitemap.xml", "layoff-digest-sitemap.xml",
           "layoff-logs-sitemap.xml"]
NOT_ALT = ["talent-intelligence-tracker/places-sitemap.xml", "post-sitemap.xml", "page-sitemap.xml"]


def _patterns():
    text = open(WF, encoding="utf-8").read()
    return re.findall(r"--sitemap-pattern '([^']+)'", text)


class SitemapFamilies(unittest.TestCase):
    def test_every_job_uses_the_same_pattern(self):
        pats = _patterns()
        self.assertEqual(len(pats), 3)
        self.assertEqual(len(set(pats)), 1)

    def test_every_tracker_sitemap_family_is_in_the_page_list(self):
        pat = _patterns()[0]
        for name in TRACKER:
            self.assertTrue(re.search(pat, BASE + name), name)

    def test_other_sites_sitemaps_are_not(self):
        pat = _patterns()[0]
        for name in NOT_ALT:
            self.assertFalse(re.search(pat, BASE + name), name)

    def test_a_part_has_time_for_its_share_of_the_pages(self):
        # ~12,600 pages / 8 parts at 1.0 s delay + page time is ~50 min plus links:
        # a 60 minute limit leaves no margin, and a part that times out never reports.
        text = open(WF, encoding="utf-8").read()
        block = text[text.index("  parts:"):text.index("  finish-line:")]
        self.assertGreaterEqual(int(re.search(r"timeout-minutes: (\d+)", block).group(1)), 90)


if __name__ == "__main__":
    unittest.main()
