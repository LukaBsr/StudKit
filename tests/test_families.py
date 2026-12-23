import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from studkit.pipeline import build
from studkit.studscript import parse

SOURCE = """building Base {
 let size=1
 block scale $size
 require triangles <= 24
}
variant Pair extends Large {
 block at 4 0 0
}
variant Large extends Base {
 let size=2
 palette slate=abcdef
}
"""


class FamilyTests(unittest.TestCase):
    def test_inheritance(self):
        doc = parse(SOURCE)
        original = build(doc)
        result = build(doc, variant="Pair")
        self.assertEqual(result["name"], "Pair")
        self.assertEqual(result["palette"]["slate"], "abcdef")
        self.assertEqual(result["report"]["bounds"], [[-2, 0, -2], [5, 4, 2]])
        self.assertEqual(build(doc), original)
        self.assertEqual(result, build(json.loads(json.dumps(doc)), variant="Pair"))
        doc["base"]["require"]["triangles"] = 12
        with self.assertRaises(ValueError):
            build(doc, variant="Pair")

    def test_failures(self):
        for replacement in (
            "Large extends Pair",
            "Large extends Missing",
            "Pair extends Base",
        ):
            with self.assertRaises(ValueError):
                build(parse(SOURCE.replace("Large extends Base", replacement)))
        with self.assertRaises(ValueError):
            build(parse(SOURCE), variant="Missing")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as root:
            for suffix, data in [("stud", SOURCE), ("json", json.dumps(parse(SOURCE)))]:
                path = Path(root) / ("family." + suffix)
                path.write_text(data)
                result = subprocess.run(
                    [sys.executable, "-m", "studkit", str(path), "--variant", "Pair"],
                    capture_output=True,
                    check=True,
                    text=True,
                )
                self.assertIn("Pair 24 triangles", result.stdout)
