import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studkit.__main__ import main


class NativeCLI(unittest.TestCase):
    def test_blender_free(self):
        with tempfile.TemporaryDirectory() as out:
            args = [
                "studkit",
                "examples/inns/wayfarer.stud",
                "--out",
                out,
                "--mode",
                "native",
            ]
            with (
                patch("sys.argv", args),
                patch("subprocess.run", side_effect=AssertionError),
                patch("shutil.which", side_effect=AssertionError),
            ):
                main()
            folder = Path(out) / "Wayfarer"
            self.assertEqual(
                {p.name for p in folder.iterdir()},
                {"Wayfarer.glb", "Shapes.json", "Palette.png", "Collisions.json"},
            )
            self.assertEqual((folder / "Wayfarer.glb").read_bytes()[:4], b"glTF")
            self.assertEqual(
                len(json.loads((folder / "Collisions.json").read_bytes())), 59
            )
