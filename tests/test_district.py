import unittest

from studkit.district import layout
from studkit.pipeline import build
from studkit.studscript import parse


class DistrictTests(unittest.TestCase):
    def test_inward_fronts_and_spacing(self):
        for pairs in range(1, 5):
            parts = layout(pairs, gap=6, width=12)
            halls = [p for p in parts if p["model"] == "hall"]
            self.assertEqual(len(halls), 2 * pairs)
            for i, h in enumerate(halls):
                x, _, z = h["at"]
                self.assertEqual(x, -18 if i < pairs else 18)
                self.assertEqual(h["rotate"], 90 if x < 0 else -90)
                self.assertEqual(z, 24 * (i % pairs - (pairs - 1) / 2))

    def test_nested_and_standalone(self):
        scene = build(
            parse("""building Row {
  district low pairs=1 at 9 2 0 rotate 90
  require triangles <= 20000
}""")
        )
        single = build(parse("district low pairs=1\nbudget 20000"))
        self.assertEqual(scene["triangles"], single["triangles"])
        self.assertEqual(scene["report"]["instances"], 10)
        self.assertAlmostEqual(scene["report"]["bounds"][0][0], 9 - 34)
        self.assertAlmostEqual(scene["report"]["bounds"][0][1], 1.5)

    def test_bounds_and_budgets(self):
        for args in (dict(pairs=True), dict(gap=5), dict(width=29), dict(floors=4)):
            with self.assertRaises(ValueError):
                layout(**args)
        with self.assertRaisesRegex(ValueError, "budget"):
            build({"model": "district", "budget": 100})
        with self.assertRaisesRegex(ValueError, "256 instances"):
            build(
                {
                    "name": "Crowd",
                    "parts": [
                        {"model": "district", "repeat": 100, "step": [100, 0, 0]}
                    ],
                    "require": {"triangles": 1000000},
                }
            )
