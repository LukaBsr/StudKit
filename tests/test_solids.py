import unittest

from studkit.__main__ import build
from studkit.native import artifacts
from studkit.studscript import parse


class SolidRecipeTests(unittest.TestCase):
    def test_round_trip(self):
        recipe = parse("solid w=3 bevel=0.15 segments=2 material=amber")
        model = build(recipe)
        self.assertGreater(model["triangles"], 12)
        self.assertEqual(model["groups"][0][0], [])
        self.assertIn("solid.glb", artifacts(model))

    def test_plain(self):
        self.assertEqual(build(parse("solid"))["triangles"], 12)
