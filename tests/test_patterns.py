import unittest

from studkit.geometry import Build
from studkit.scene import compose


def triangle(b, detail):
    b.add("stone", [(1, 0, 0), (2, 0, 0), (1, 1, 0)], [(0, 1, 2)])


def make(part):
    b = Build("sample")
    count = compose(b, [part], {"sample": triangle}, {"stone": "ffffff"})
    return b.groups[0], count


class PatternTests(unittest.TestCase):
    def test_reflection(self):
        (points, faces, _), count = make(dict(mirror="x", model="sample", at=[2, 0, 0]))
        self.assertEqual(count, 2)
        self.assertEqual(points[3], (-3, 0, 0))
        self.assertEqual(faces[-1], (5, 4, 3))

    def test_local_rotation(self):
        (points, _, _), count = make(
            dict(radial=4, parts=[dict(model="sample", at=[2, 0, 0])])
        )
        self.assertEqual(count, 4)
        self.assertAlmostEqual(points[3][2], -3)
        self.assertAlmostEqual(points[6][0], -3)
        self.assertAlmostEqual(points[9][2], 3)

    def test_parent(self):
        (points, _, _), _ = make(
            dict(
                parts=[dict(model="sample", at=[2, 0, 0])],
                scale=2,
                rotate=90,
                at=[1, 2, 3],
            )
        )
        self.assertAlmostEqual(points[0][0], 1)
        self.assertAlmostEqual(points[0][2], -3)

    def test_limits(self):
        node = dict(model="sample")
        for _ in range(8):
            node = dict(parts=[node])
        self.assertEqual(make(node)[1], 1)
        for part in [
            dict(parts=[node]),
            dict(parts=[]),
            dict(model="sample", mirror="y"),
            dict(model="sample", radial=True),
            dict(model="sample", mirror="x", repeat=2),
            dict(radial=17, parts=[dict(model="sample", radial=16)]),
        ]:
            with self.subTest(part=part), self.assertRaises(ValueError):
                make(part)
