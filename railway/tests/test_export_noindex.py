"""Export downloads must never be indexable.

Search Console, 8 Dec 2026: 171 URLs of the form /blog/wp-admin/admin-post.php?action=alt_export_json
were "Crawled - currently not indexed". Every handler that sends a file sets X-Robots-Tag.
"""
import pathlib
import re
import unittest

EXPORT = pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin" / "ai-layoff-tracker" / "includes" / "export.php"


class ExportNoindex(unittest.TestCase):
    def test_every_download_handler_sends_noindex(self):
        src = EXPORT.read_text()
        downloads = [m.start() for m in re.finditer(r"Content-Disposition: attachment", src)]
        self.assertGreaterEqual(len(downloads), 4)
        for pos in downloads:
            # the robots header is set in the same handler, before the file headers
            handler_start = src.rfind("\nfunction ", 0, pos)
            self.assertIn("X-Robots-Tag: noindex", src[handler_start:pos])


if __name__ == "__main__":
    unittest.main()
