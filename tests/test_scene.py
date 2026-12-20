import unittest

from studkit.geometry import Build
from studkit.scene import compose


def tile(b, detail):
    for color in ("base", "glow"):
        b.add(color, [(1, 0, 0), (0, 1, 0), (0, 0, 1)], [(0, 1, 2)])


class SceneTests(unittest.TestCase):
    def make(self, parts, budget=5000):
        b = Build("tile", ["glow"])
        compose(b, parts, {"tile": tile}, {"base": "ffffff", "glow": "ffffff"}, budget)
        return b

    def test_transforms(self):
        parts = [
            dict(
                model="tile", at=[3, 4, 5], rotate=90, scale=2, repeat=2, step=[4, 0, 0]
            )
        ]
        b = self.make(parts)
        for points, faces, paint in b.groups:
            self.assertEqual(points[0], (3, 4, 3))
            self.assertEqual(points[3], (7, 4, 3))
            self.assertEqual(faces[-1], (3, 4, 5))
            self.assertEqual(len(paint), 2)
        self.assertEqual(b.groups, self.make(parts).groups)

    def test_invalid(self):
        for kw in (
            dict(at=[1]),
            dict(step=[1, 2, 3]),
            dict(repeat=2),
            dict(repeat=257, step=[1, 0, 0]),
            dict(rotate=float("inf")),
            dict(scale=0),
            dict(scale=True),
            dict(foo=1),
        ):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.make([dict(model="tile", **kw)])
        with self.assertRaisesRegex(ValueError, "budget"):
            self.make([dict(model="tile", repeat=2, step=[1, 0, 0])], 3)
