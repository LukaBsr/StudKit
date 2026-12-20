"""Integration checks for modular architecture recipes."""

import unittest

from studkit.__main__ import build


class ArchitectureTests(unittest.TestCase):
    def test_detail_and_repeatability(self):
        for model in ("column", "arch", "window", "arcade"):
            with self.subTest(model=model):
                counts = [
                    build({"model": model, "detail": detail})["triangles"]
                    for detail in ("low", "high", "max")
                ]
                self.assertLess(counts[0], counts[1])
                self.assertLess(counts[1], counts[2])
                recipe = {"model": model}
                self.assertEqual(build(recipe), build(recipe))

    def test_arcade_range(self):
        counts = [
            build({"model": "arcade", "detail": "max", "params": {"bays": bays}})[
                "triangles"
            ]
            for bays in range(1, 6)
        ]
        self.assertEqual(len(set(counts)), 5)
        self.assertEqual(counts, sorted(counts))

    def test_arcade_rejects_invalid_bays(self):
        for bays in (0, 6, 1.5, True, "2"):
            with self.subTest(bays=bays), self.assertRaises(ValueError):
                build({"model": "arcade", "params": {"bays": bays}})
