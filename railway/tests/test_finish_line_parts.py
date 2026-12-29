"""The finish-line crawl can be read in parts (a CI matrix), and the merged
claim covers the sitemap list only when every part reported and every URL was
really read. A missing part, a refused read or a bad page is never a pass."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import finish_line as fl  # noqa: E402

URLS = [f"https://asktherecruiter.com/blog/p/{i}/" for i in range(40)]


def _get(status_for=None):
    status_for = status_for or {}

    def get(url):
        return status_for.get(url, 200), '<a href="/blog/other/">x</a>'
    return get


class Parts(unittest.TestCase):
    def test_every_url_belongs_to_exactly_one_part(self):
        seen = [fl.part_of(u, 4) for u in URLS]
        self.assertEqual(set(seen), {0, 1, 2, 3})
        self.assertEqual(sum(1 for u in URLS if fl.part_of(u, 4) == 0) + sum(
            1 for u in URLS if fl.part_of(u, 4) != 0), len(URLS))

    def _all_parts(self, status_for=None, skip=()):
        return [fl.read_part(URLS, i, 4, 0, get=_get(status_for)) for i in range(4) if i not in skip]

    def test_complete_merge_claims_coverage(self):
        m = fl.merge_parts(self._all_parts())
        self.assertTrue(m["complete"])
        self.assertEqual(m["pages_read"], 40)
        self.assertEqual(m["bad_pages"], [])

    def test_a_missing_part_is_unknown_not_a_pass(self):
        m = fl.merge_parts(self._all_parts(skip=(2,)))
        self.assertFalse(m["complete"])
        self.assertEqual(m["missing_parts"], [2])

    def test_a_read_refused_by_the_hourly_cap_is_not_counted_as_read(self):
        m = fl.merge_parts(self._all_parts({URLS[3]: fl.NOT_CHECKED}))
        self.assertEqual(m["not_checked"][0], URLS[3])
        self.assertEqual(m["pages_read"], 39)
        self.assertEqual(m["bad_pages"], [])

    def test_a_404_is_reported_and_the_jobs_challenge_is_not(self):
        jobs = "https://asktherecruiter.com/jobs"
        urls = URLS + [jobs]
        parts = [fl.read_part(urls, i, 4, 0, get=_get({URLS[1]: 404, jobs: 403})) for i in range(4)]
        m = fl.merge_parts(parts)
        self.assertEqual([u for u, _ in m["bad_pages"]], [URLS[1]])

    def test_verdict_names_missing_parts(self):
        m = fl.merge_parts(self._all_parts(skip=(1,)))
        r = {"bad_pages": [], "bad_links": [], "not_checked": [], "browser_pages": 0, "pages_ok": 0,
             "truncated": True, "merged": {k: m[k] for k in ("pages_read", "pages_listed", "missing_parts", "links_unchecked", "complete")},
             "unsourced": {}, "cta_missing": [], "data_date": "2026-12-29", "data_age_days": 0,
             "max_pages": 1, "max_links": 1}
        self.assertTrue(any("did not report" in w for w in fl.verdict(r)))


if __name__ == "__main__":
    unittest.main()


class NoParts(unittest.TestCase):
    def test_no_part_file_at_all_is_unknown(self):
        m = fl.merge_parts([])
        self.assertFalse(m["complete"])
        self.assertEqual(m["missing_parts"], ["all"])


class Discovery(unittest.TestCase):
    INDEX = "https://asktherecruiter.com/blog/sitemap_index.xml"

    def _get(self, pages):
        return lambda u: pages.get(u, (404, ""))

    def test_reads_child_sitemaps_from_xml_bodies(self):
        pages = {self.INDEX: (200, "<sitemapindex><loc>https://x/a-sitemap.xml</loc></sitemapindex>"),
                 "https://x/a-sitemap.xml": (200, "<urlset><loc>https://x/1/</loc><loc>https://x/2/</loc></urlset>")}
        urls, failed = fl.sitemap_urls(self.INDEX, get=self._get(pages), pattern="a-sitemap")
        self.assertEqual(urls, ["https://x/1/", "https://x/2/"])
        self.assertEqual(failed, [])

    def test_an_empty_xml_body_is_a_failure_not_an_empty_inventory(self):
        pages = {self.INDEX: (200, "<?xml version=\"1.0\"?><sitemapindex><loc>https://x/a-sitemap.xml</loc><loc>https://x/b-sitemap.xml</loc></sitemapindex>"),
                 "https://x/a-sitemap.xml": (200, "<urlset><loc>https://x/1/</loc></urlset>"),
                 "https://x/b-sitemap.xml": (200, "")}
        urls, failed = fl.sitemap_urls(self.INDEX, get=self._get(pages), pattern="sitemap")
        self.assertEqual(urls, ["https://x/1/"])
        self.assertEqual(failed, ["https://x/b-sitemap.xml"])

    def test_a_200_html_challenge_child_is_a_failure(self):
        pages = {self.INDEX: (200, "<sitemapindex><loc>https://x/a-sitemap.xml</loc><loc>https://x/b-sitemap.xml</loc></sitemapindex>"),
                 "https://x/a-sitemap.xml": (200, "<urlset><loc>https://x/1/</loc></urlset>"),
                 "https://x/b-sitemap.xml": (200, "<html><title>Temporarily unavailable</title><body>try later <loc>https://x/not-a-url/</loc></body></html>")}
        urls, failed = fl.sitemap_urls(self.INDEX, get=self._get(pages), pattern="sitemap")
        self.assertEqual(urls, ["https://x/1/"])
        self.assertEqual(failed, ["https://x/b-sitemap.xml"])

    def test_a_200_html_index_is_a_failure(self):
        pages = {self.INDEX: (200, "<html><title>Checking your browser</title></html>")}
        urls, failed = fl.sitemap_urls(self.INDEX, get=self._get(pages))
        self.assertEqual((urls, failed), ([], [self.INDEX]))

    def test_a_valid_empty_urlset_is_not_a_failure(self):
        pages = {self.INDEX: (200, "<sitemapindex><loc>https://x/a-sitemap.xml</loc></sitemapindex>"),
                 "https://x/a-sitemap.xml": (200, '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>')}
        urls, failed = fl.sitemap_urls(self.INDEX, get=self._get(pages), pattern="sitemap")
        self.assertEqual((urls, failed), ([], []))

    def test_mixed_valid_and_html_children_make_discovery_refuse_a_manifest(self):
        # --discover requires failed == [] and urls, so one bad child is UNKNOWN, not a smaller inventory.
        pages = {self.INDEX: (200, "<sitemapindex><loc>https://x/a-sitemap.xml</loc><loc>https://x/b-sitemap.xml</loc></sitemapindex>"),
                 "https://x/a-sitemap.xml": (200, "<urlset><loc>https://x/1/</loc></urlset>"),
                 "https://x/b-sitemap.xml": (200, "<html>maintenance</html>")}
        urls, failed = fl.sitemap_urls(self.INDEX, get=self._get(pages), pattern="sitemap")
        self.assertTrue(urls and failed)

    def test_a_failed_sitemap_makes_the_merged_claim_unknown(self):
        parts = [fl.read_part(URLS, i, 2, 0, get=_get(), discovery_failed=["https://x/b-sitemap.xml"]) for i in range(2)]
        m = fl.merge_parts(parts)
        self.assertFalse(m["complete"])
        self.assertEqual(m["discovery_failed"], ["https://x/b-sitemap.xml"])

    def test_a_refused_read_keeps_the_claim_incomplete(self):
        parts = [fl.read_part(URLS, i, 2, 0, get=_get({URLS[0]: fl.NOT_CHECKED})) for i in range(2)]
        m = fl.merge_parts(parts)
        self.assertFalse(m["complete"])
        self.assertEqual(m["pages_read"], 39)


class Manifest(unittest.TestCase):
    """One discovery, one immutable page list: parts and merge work from it."""

    def _man(self, urls=URLS, parts=4):
        return fl.build_manifest(urls, parts)

    def _parts(self, man, get=None, skip=()):
        return [fl.read_part(man["urls"], i, man["parts"], 0, get=get or _get(), digest=man["digest"])
                for i in range(man["parts"]) if i not in skip]

    def test_a_complete_run_from_the_manifest_claims_coverage(self):
        man = self._man()
        m = fl.merge_parts(self._parts(man), man)
        self.assertTrue(m["complete"])
        self.assertEqual(m["invalid_parts"], [])
        self.assertEqual(m["pages_listed"], len(URLS))

    def test_equal_count_inventory_drift_is_unknown(self):
        # A part read from a list with the same number of URLs but one different member.
        man = self._man()
        drifted = self._man(URLS[:-1] + ["https://asktherecruiter.com/blog/p/other/"])
        self.assertEqual(len(man["urls"]), len(drifted["urls"]))
        self.assertNotEqual(man["digest"], drifted["digest"])
        parts = self._parts(man, skip=(2,)) + [fl.read_part(drifted["urls"], 2, 4, 0, get=_get(), digest=drifted["digest"])]
        m = fl.merge_parts(parts, man)
        self.assertFalse(m["complete"])
        self.assertEqual(m["invalid_parts"], [2])

    def test_a_part_with_the_right_digest_but_the_wrong_page_set_is_invalid(self):
        man = self._man()
        parts = self._parts(man)
        parts[1]["statuses"].pop(next(iter(parts[1]["statuses"])))
        m = fl.merge_parts(parts, man)
        self.assertFalse(m["complete"])
        self.assertEqual(m["invalid_parts"], [1])

    def test_a_final_read_failure_keeps_the_claim_unknown(self):
        man = self._man()
        refused = {URLS[5]: fl.NOT_CHECKED}
        m = fl.merge_parts(self._parts(man, get=_get(refused)), man)
        self.assertFalse(m["complete"])
        self.assertIn(URLS[5], m["not_checked"])

    def test_a_missing_part_is_unknown_with_a_manifest(self):
        man = self._man()
        m = fl.merge_parts(self._parts(man, skip=(3,)), man)
        self.assertFalse(m["complete"])
        self.assertEqual(m["missing_parts"], [3])

    def test_a_tampered_manifest_is_refused(self):
        import tempfile
        man = self._man()
        man["urls"] = man["urls"][:-1] + ["https://asktherecruiter.com/blog/p/other/"]
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(man, f)
        with self.assertRaises(ValueError):
            fl.load_manifest(f.name)
        os.unlink(f.name)

    def test_a_missing_manifest_is_refused_not_ignored(self):
        with self.assertRaises(ValueError):
            fl.load_manifest("/nonexistent/page-list.json")

    def test_verdict_names_unusable_page_list(self):
        man = self._man()
        parts = self._parts(man)
        parts[0]["digest"] = "0" * 64
        m = fl.merge_parts(parts, man)
        r = {"bad_pages": [], "bad_links": [], "not_checked": [], "browser_pages": 1, "pages_ok": 1, "truncated": True,
             "merged": m, "unsourced": {}, "cta_missing": [], "data_date": "2026-12-29", "data_age_days": 0,
             "max_pages": 1, "max_links": 1}
        self.assertTrue(any("shared page list" in w for w in fl.verdict(r)))
