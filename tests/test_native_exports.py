"""Regression coverage for every public StudScript fixture and variant."""

import importlib.util
import unittest
from pathlib import Path

from studkit.native import artifacts
from studkit.pipeline import build, load_recipe


class NativeExamples(unittest.TestCase):
    def test_examples(self):
        for path in sorted(Path("examples").rglob("*.stud")):
            doc = load_recipe(path)
            for key in [None] + [v["name"] for v in doc.get("variants", [])]:
                with self.subTest(path=path, variant=key):
                    if doc.get("params", {}).get("op") and not importlib.util.find_spec(
                        "manifold3d"
                    ):
                        self.skipTest("Install the solids extra for boolean examples")
                    data = build(doc, variant=key)
                    files = artifacts(data)
                    self.assertTrue(files[data["name"] + ".glb"].startswith(b"glTF"))
                    self.assertEqual("Collisions.json" in files, "collisions" in data)
