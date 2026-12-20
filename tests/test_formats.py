import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from studkit.__main__ import build, load_recipe
from studkit.studscript import parse


class FormatTests(unittest.TestCase):
    def test_examples(self):
        for path in Path("examples").glob("*.json"):
            spec = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(path=path):
                self.assertEqual(load_recipe(path), spec)
                script = path.with_suffix(".stud")
                other = load_recipe(script) if script.exists() else parse(spec["model"])
                self.assertEqual(build(spec), build(other))

    def test_pack_and_bom(self):
        with tempfile.TemporaryDirectory() as root:
            recipe = Path(root) / "demo.STUD"
            recipe.write_text(
                "demo size=2\nname Item\nbudget 12\npalette slate=ffcc00\n",
                encoding="utf-8-sig",
            )
            pack = Path(root) / "demo.py"
            pack.write_text(
                'MODELS={"demo":lambda b,d,size:b.box("slate",(0,0,0),(size,1,1))}'
            )
            result = build(load_recipe(recipe), pack)
            self.assertEqual(result["name"], "Item")
            self.assertEqual(result["triangles"], 12)
            self.assertEqual(result["palette"]["slate"], "ffcc00")

    def test_cli(self):
        for suffix in ("json", "stud"):
            proc = subprocess.run(
                [sys.executable, "-m", "studkit", f"examples/gallery.{suffix}"],
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(proc.stdout.strip(), "arcade 4956 triangles")
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "bad.stud"
            path.write_text("arcade 2\nbudget invalid\n")
            proc = subprocess.run(
                [sys.executable, "-m", "studkit", str(path)],
                text=True,
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("line 2", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)
