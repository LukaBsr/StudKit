import unittest

from studkit.__main__ import build
from studkit.studscript import parse


class CollisionTests(unittest.TestCase):
    def test_passages(self):
        data = build(
            parse("""building Tavern {
  inn high floors=2
  interior tavern
  furniture medieval
  bedrooms 3
  stairs automatic
  collisions automatic
  seed 42
}""")
        )
        boxes = data["collisions"]
        self.assertEqual(len(boxes), data["report"]["collision_boxes"])
        steps = [b for b in boxes if b["name"] == "step"]
        self.assertEqual(len(steps), 16)

        def clear(x, y, z):
            for b in boxes:
                a, h, d = b["center"]
                w, v, depth = b["size"]
                if abs(a - x) < w / 2 + 1 and abs(d - z) < depth / 2 + 0.3:
                    self.assertTrue(
                        h + v / 2 <= y + 0.001 or h - v / 2 >= y + 6, (x, y, z, b)
                    )

        clear(0, 0.25, 12.75)
        for x in (-11, -4, 3):
            clear(x, 12.25, -2.5)
        for i, b in enumerate(steps, 1):
            x, y, z = b["center"]
            top = y + b["size"][1] / 2
            self.assertEqual(top, 0.25 + i * 0.75)
            clear(x, top, z)
        clear(10.5, 12.25, 8)
        self.assertEqual(top, 12.25)

    def test_transforms(self):
        data = build(
            parse("""building Seats {
 collisions automatic
 group at 4 0 0 rotate 90 {
   table at 1 0 3 scale 2
 }
}""")
        )
        box = data["collisions"][0]
        self.assertEqual(box["size"], (5, 5.2, 8))
        for value, expected in zip(box["center"], (7, 2.6, -1), strict=True):
            self.assertAlmostEqual(value, expected)
        for line in ("table rotate 45", "shop"):
            with self.assertRaises(ValueError):
                build(parse("building Bad {\ncollisions automatic\n" + line + "\n}"))

    def test_opt_in(self):
        self.assertNotIn("collisions", build(parse("building Test {\nchair\n}")))
        with self.assertRaises(ValueError):
            parse("building Bad {\ncollisions sometimes\nchair\n}")
