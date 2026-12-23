import tempfile
import unittest
from pathlib import Path

from studkit.pipeline import build


class CoreTests(unittest.TestCase):
    def test_budget_and_palette(self):
        self.assertEqual(build({"model": "block"})["triangles"], 12)
        for settings in (
            {"budget": 11},
            {"budget": True},
            {"name": "../out"},
            {"detail": "ultra"},
            {"palette": {"iron": "invalid"}},
            {"unknown": 1},
        ):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                build({"model": "block", **settings})

    def test_private_pack(self):
        with tempfile.TemporaryDirectory() as root:
            pack = Path(root) / "pack.py"
            pack.write_text(
                'MODELS={"sample":lambda b,d:b.box("gold",(0,0,0),(1,1,1))}'
            )
            self.assertEqual(build({"model": "sample"}, pack)["triangles"], 12)
            with self.assertRaises(ValueError):
                build({"model": "sample"})
