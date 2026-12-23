import importlib.util
import unittest

from studkit.geometry import Build
from studkit.native import artifacts
from studkit.pipeline import build
from studkit.solids import boolean, box, checked_triangles, emit
from studkit.studscript import parse


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.body = box((0, 0, 0), (2, 2, 2), "iron", 0.1)

    def test_budget_boundary(self):
        self.assertEqual(len(checked_triangles(self.body, budget=44)), 44)
        b = Build("example")
        with self.assertRaisesRegex(ValueError, "budget"):
            emit(b, self.body, budget=43)
        self.assertEqual(b.triangles(), 0)
        with self.assertRaisesRegex(ValueError, "budget"):
            build(parse("solid bevel=0.1\nbudget 43"))

    def test_open_input(self):
        self.body.faces.pop()
        self.body.paint.pop()
        with self.assertRaisesRegex(ValueError, "closed"):
            checked_triangles(self.body)

    def test_invalid_point_and_paint(self):
        self.body.points[0] = (float("nan"), 0, 0)
        with self.assertRaisesRegex(ValueError, "finite"):
            checked_triangles(self.body)
        self.body.paint[0] = None
        with self.assertRaisesRegex(ValueError, "material"):
            checked_triangles(self.body)

    @unittest.skipUnless(importlib.util.find_spec("manifold3d"), "optional solids")
    def test_sealed_cavity(self):
        with self.assertRaisesRegex(ValueError, "cavities"):
            boolean("difference", self.body, box((0, 0, 0), (1, 1, 1), "edge"))

    @unittest.skipUnless(importlib.util.find_spec("manifold3d"), "optional solids")
    def test_emissive_cut(self):
        data = build(parse("solid op=difference tool_material=amber"))
        self.assertEqual(set(data["groups"][1][2]), {"amber"})
        self.assertEqual(set(data["groups"][0][2]), {"slate"})
        self.assertEqual(
            artifacts(data),
            artifacts(build(parse("solid op=difference tool_material=amber"))),
        )
