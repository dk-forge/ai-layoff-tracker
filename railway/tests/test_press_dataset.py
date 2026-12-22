"""The press kit page carries a Dataset node that is a slice of the hub dataset."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "wordpress-plugin/ai-layoff-tracker"
MOD = PLUGIN / "includes/press-dataset.php"
STUB = ("function add_action(...$a){}function home_url($p='/'){return 'https://x.example/blog'.$p;}"
        "function rest_url($p=''){return 'https://x.example/blog/wp-json/'.$p;}"
        f"require '{MOD}';")


def _run(code):
    return subprocess.run(["php", "-r", STUB + code], capture_output=True, text=True, check=True).stdout


class Wiring(unittest.TestCase):
    def test_loaded(self):
        main = (PLUGIN / "ai-layoff-tracker.php").read_text()
        self.assertIn("includes/press-dataset.php", main)
        # New include must be guarded: FTPS can upload the main file first.
        self.assertIn("if (is_readable($alt_press_dataset))", main)
        self.assertNotIn("require_once ALT_PLUGIN_DIR . 'includes/press-dataset.php'", main)


@unittest.skipUnless(shutil.which("php"), "UNKNOWN, NOT RUN: no php binary")
class Behaviour(unittest.TestCase):
    def test_node_is_a_verified_slice_of_the_hub(self):
        d = json.loads(_run("echo json_encode(alt_press_dataset_node('2026-12-20'));"))
        self.assertEqual(d["@type"], "Dataset")
        self.assertEqual(d["@id"], "https://x.example/blog/ai-layoff-tracker/press/#dataset")
        self.assertEqual(d["isPartOf"]["@id"], "https://x.example/blog/ai-layoff-tracker/#dataset")
        self.assertIn("stage=verified", d["distribution"][0]["contentUrl"])
        self.assertEqual(d["dateModified"], "2026-12-20")

    def test_bad_modified_date_is_dropped(self):
        d = json.loads(_run("echo json_encode(alt_press_dataset_node('yesterday'));"))
        self.assertNotIn("dateModified", d)


if __name__ == "__main__":
    unittest.main()
