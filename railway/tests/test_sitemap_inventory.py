"""Synthetic XML and robots fixtures for the offline inventory."""
import tempfile
import unittest
from pathlib import Path

BASE = "https://asktherecruiter.com/blog/"
NS = 'http://www.sitemaps.org/schemas/sitemap/0.9'


def xml(kind, entry, urls):
    return f'<{kind} xmlns="{NS}">' + "".join(
        f"<{entry}><loc>{BASE}{path}</loc>{extra}</{entry}>" for path, extra in urls
    ) + f"</{kind}>"


class SitemapInventory(unittest.TestCase):
    def setUp(self):
        from sitemap_inventory import inventory
        self.inventory = inventory
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.snapshot = Path(temp.name)
        self.write("robots.txt", f"User-agent: *\nSitemap: {BASE}sitemap_index.xml\n")
        self.children = {
            "company-layoffs-sitemap.xml": ["company-layoffs/", "company-layoffs/fictitious/"],
            "layoff-facets-sitemap.xml": ["country-layoffs/example/", "state-layoffs/ny/",
                                        "industry-layoffs/technology/"],
            "layoff-reports-sitemap.xml": ["ai-layoff-tracker/report/archive/",
                                         "ai-layoff-tracker/report/2026-Q1/"],
            "layoff-editions-sitemap.xml": ["ai-layoff-tracker/editions/"],
            "layoff-digest-sitemap.xml": ["ai-layoff-tracker/digest/"],
            "layoff-logs-sitemap.xml": ["ai-layoff-tracker/corrections/", "ai-layoff-tracker/update-log/"],
            "page-sitemap.xml": ["ai-layoff-tracker/"],
            "layoffs-sitemap2.xml": ["layoff/fictitious/"],
        }
        self.write("sitemap_index.xml", xml("sitemapindex", "sitemap",
                                          [(name, "") for name in self.children]))
        for name, paths in self.children.items():
            self.write(name, xml("urlset", "url", [(path, "<lastmod>2026-03-16</lastmod>")
                                                  for path in paths]))

    def write(self, name, content):
        (self.snapshot / name).write_text(content, encoding="utf-8")

    def test_inventory_lists_urls_by_page_type(self):
        rows = self.inventory(self.snapshot)
        self.assertEqual(set(rows), {"company", "company_hub", "country", "state", "industry",
                                     "report_archive", "report_quarter", "editions_hub", "digest_hub",
                                     "corrections", "update_log", "page", "layoff_entry"})
        self.assertEqual(rows["country"], [{"url": BASE + "country-layoffs/example/",
                                           "lastmod": "2026-03-16",
                                           "sitemap": BASE + "layoff-facets-sitemap.xml"}])

    def test_reports_missing_robots_directive(self):
        self.write("robots.txt", f"User-agent: *\n# Sitemap: {BASE}sitemap_index.xml\n")
        with self.assertRaisesRegex(ValueError, "robots.txt"):
            self.inventory(self.snapshot)

    def test_reports_missing_child(self):
        (self.snapshot / "layoff-reports-sitemap.xml").unlink()
        with self.assertRaisesRegex(ValueError, "layoff-reports-sitemap.xml"):
            self.inventory(self.snapshot)

    def test_reports_child_absent_from_index(self):
        del self.children["layoff-logs-sitemap.xml"]
        self.write("sitemap_index.xml", xml("sitemapindex", "sitemap",
                                          [(name, "") for name in self.children]))
        with self.assertRaisesRegex(ValueError, "layoff-logs-sitemap.xml"):
            self.inventory(self.snapshot)

    def test_checks_an_independent_indexable_url_inventory(self):
        expected = [BASE + "layoff/fictitious/"]
        self.assertIn("layoff_entry", self.inventory(self.snapshot, expected))
        with self.assertRaisesRegex(ValueError, "layoff/other/"):
            self.inventory(self.snapshot, expected + [BASE + "layoff/other/"])

    def test_rejects_bad_lastmod_and_duplicate_urls(self):
        name = "page-sitemap.xml"
        path = self.children[name][0]
        self.write(name, xml("urlset", "url", [(path, "<lastmod>2026-02-31</lastmod>")]))
        with self.assertRaisesRegex(ValueError, "lastmod"):
            self.inventory(self.snapshot)
        self.write(name, xml("urlset", "url", [(path, ""), (path, "")]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.inventory(self.snapshot)

    def test_rejects_bad_index(self):
        self.write("sitemap_index.xml", '<sitemapindex><sitemap/></sitemapindex>')
        with self.assertRaisesRegex(ValueError, "sitemap_index.xml"):
            self.inventory(self.snapshot)
