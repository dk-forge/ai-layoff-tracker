import pathlib, unittest

T = (pathlib.Path(__file__).resolve().parents[2] / "wordpress-plugin/ai-layoff-tracker/templates/page-tracker.php").read_text()


class MethodologyExplainerOpen(unittest.TestCase):
    def test_why_our_numbers_differ_is_not_collapsed(self):
        at = T.index("<summary>Why our numbers differ from other trackers</summary>")
        opening = T[T.rindex("<details", 0, at):at]
        self.assertRegex(opening, r"\bopen\b")


if __name__ == "__main__":
    unittest.main()
