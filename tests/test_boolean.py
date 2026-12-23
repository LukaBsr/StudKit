import importlib.util
import unittest
from unittest.mock import patch

from studkit.native import artifacts
from studkit.pipeline import build
from studkit.solids import boolean, box
from studkit.studscript import parse


def volume(solid):
    total = 0
    for face in solid.faces:
        (x, y, z), (a, b, c), (u, v, w) = [solid.points[i] for i in face]
        total += x * (b * w - c * v) + y * (c * u - a * w) + z * (a * v - b * u)
    return total / 6


class OptionalTests(unittest.TestCase):
    def test_dependency_hint(self):
        with patch.dict("sys.modules", {"manifold3d": None}):
            with self.assertRaisesRegex(ValueError, "studkit"):
                build(parse("solid op=difference"))
            self.assertEqual(build(parse("solid"))["triangles"], 12)


@unittest.skipUnless(importlib.util.find_spec("manifold3d"), "install the solids extra")
class BooleanTests(unittest.TestCase):
    def test_overlapping_boxes(self):
        a = box((0, 0, 0), (2, 2, 2), "slate")
        b = box((1, 0, 0), (2, 2, 2), "iron")
        for op, expected in [("union", 12), ("intersection", 4), ("difference", 4)]:
            result = boolean(op, a, b)
            self.assertAlmostEqual(volume(result), expected)
            self.assertTrue(set(result.paint) <= {"slate", "iron"})

    def test_through_cut(self):
        spec = parse(
            "solid w=4 h=5 d=1 op=difference tool_w=2 tool_h=3 tool_material=brass"
        )
        model = build(spec)
        self.assertEqual(set(model["groups"][0][2]), {"slate", "brass"})
        self.assertIn("solid.glb", artifacts(model))
        self.assertEqual(
            model,
            build(
                {
                    "model": "solid",
                    "params": {
                        "w": 4,
                        "h": 5,
                        "d": 1,
                        "op": "difference",
                        "tool_w": 2,
                        "tool_h": 3,
                        "tool_material": "brass",
                    },
                }
            ),
        )

    def test_chained_materials(self):
        base = box((0, 0, 0), (5, 5, 1), "slate", 0.1)
        for x, m in [(-1, "brass"), (1, "tile")]:
            base = boolean("difference", base, box((x, 0, 0), (1, 1, 2), m))
        self.assertEqual(set(base.paint), {"slate", "brass", "tile"})

    def test_empty_and_unknown(self):
        for line in [
            "solid op=intersection tool_x=9",
            "solid op=unknown",
            "solid tool_y=2",
        ]:
            with self.assertRaises(ValueError):
                build(parse(line))
