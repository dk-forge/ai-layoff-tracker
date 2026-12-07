"""Render the pinned flag-icons artwork into the local signup flag atlas.

Use the hash-pinned Railway environment for Pillow and rsvg-convert from the
OS. Pass the flag-icons 7.6.0 npm tarball as the first argument and, optionally,
the TIT assets/signup-flags directory as the second.
"""
import base64
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tarfile

from PIL import Image

PLUGIN = Path(__file__).resolve().parents[1] / "wordpress-plugin/ai-layoff-tracker"
ARCHIVE_HASH = "hir/PsXwr0EESyizKrXJzmkzpLIMf+1vlNKLqAfvdh+bsU94a7LYWTiubkHKqptGoCPzOUGcm6c4PfC9/BaGSQ=="


def generate(archive, destinations):
    flags = archive.read_bytes()
    if base64.b64encode(hashlib.sha512(flags).digest()).decode() != ARCHIVE_HASH:
        raise ValueError("Flag artwork digest does not match flag-icons 7.6.0")
    taxonomy = json.loads((PLUGIN / "data/signup-taxonomy.json").read_text())
    width, height = 40, 30
    atlas = Image.new("RGBA", (26 * width, 26 * height))
    with tarfile.open(fileobj=BytesIO(flags), mode="r:gz") as sources:
        license_text = sources.extractfile("package/LICENSE").read()
        for code in sorted(key for key in taxonomy["places"] if len(key) == 2):
            flag = sources.extractfile(f"package/flags/4x3/{code.lower()}.svg").read()
            rendered = subprocess.run(
                ["rsvg-convert", "--width", str(width), "--height", str(height)],
                input=flag, capture_output=True, check=True,
            ).stdout
            x, y = [ord(letter) - ord("A") for letter in code]
            with Image.open(BytesIO(rendered)) as image:
                atlas.paste(image, (x * width, y * height))
    for destination in destinations:
        atlas.save(destination / "iso-atlas.png", optimize=True)
        (destination / "flag-icons-LICENSE").write_bytes(license_text)


if __name__ == "__main__":
    generate(Path(sys.argv[1]), [PLUGIN / "assets/signup-flags", *map(Path, sys.argv[2:])])
