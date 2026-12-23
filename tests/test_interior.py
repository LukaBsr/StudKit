import unittest

from studkit.interior import furnish, tavern
from studkit.pipeline import build
from studkit.studscript import parse


class InteriorTests(unittest.TestCase):
    def test_seed_and_rooms(self):
        for rooms in range(1, 4):
            parts = tavern(bedrooms=rooms, seed=42)
            self.assertEqual(parts, tavern(bedrooms=rooms, seed=42))
            self.assertNotEqual(parts, tavern(bedrooms=rooms, seed=6))
            self.assertEqual(sum(p["model"] == "bed" for p in parts), rooms)
            self.assertTrue(
                all(p["at"][1] == 12.25 for p in parts if p["model"] == "bed")
            )
        for params in (
            {"bedrooms": 0},
            {"bedrooms": 4},
            {"floors": True},
            {"seed": 1.5},
            {"furniture": "unknown"},
        ):
            with self.assertRaises(ValueError):
                tavern(**params)

    def test_recipe(self):
        recipe = parse("""building Guesthouse {
  inn low floors=2
  interior tavern
  furniture medieval
  bedrooms 3
  seed 42
}""")
        report = build(recipe)["report"]
        self.assertEqual(report["instances"], len(tavern()))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            parse("building Bad {\ninn\nseed 2\nseed 3\n}")

    def test_specialists(self):
        for model, style in (
            ("shop", "retail"),
            ("tower", "guard"),
            ("forge", "workshop"),
        ):
            scene = {
                "name": "Test",
                "parts": [dict(model=model, params=dict(interior=style))],
                "require": {"triangles": 10000},
            }
            self.assertEqual(build(scene)["report"]["instances"], 3)
            with self.assertRaises(ValueError):
                furnish(model, "bad")
