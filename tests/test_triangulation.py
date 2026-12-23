import math
import random
import unittest
from unittest.mock import patch

from studkit.geometry import Build
from studkit.triangulation import triangulate


class TriangulationTests(unittest.TestCase):
    def test_concave_face_keeps_the_notch(self):
        points = [
            (0, 0, 0),
            (3, 0, 0),
            (3, 3, 0),
            (2, 3, 0),
            (2, 1, 0),
            (1, 1, 0),
            (1, 3, 0),
            (0, 3, 0),
        ]
        face = tuple(range(len(points)))
        for indices, direction in [(face, 1), (face[::-1], -1)]:
            triangles = triangulate(points, [indices], ["stone"])
            self.assertEqual(len(triangles), 6)
            double_area = 0
            for a, b, c, material, normal in triangles:
                self.assertEqual(material, "stone")
                self.assertEqual(normal, (0, 0, direction))
                (x, y, _), (u, v, _), (s, t, _) = [points[i] for i in (a, b, c)]
                double_area += abs((u - x) * (t - y) - (v - y) * (s - x))
                cx, cy = (x + u + s) / 3, (y + v + t) / 3
                self.assertFalse(1 < cx < 2 and cy > 1)
            self.assertEqual(double_area, 14)

    def test_convex_quads_match_the_general_path(self):
        rng = random.Random(4)

        def flat(*corners):
            return [(*corner, 0.0) for corner in corners]

        def wedge():
            # The third corner moves from the diagonal by up to a tenth.
            t = 0.5 + rng.choice((-1, 1)) * 10 ** rng.uniform(-16, -1)
            return flat((0, 0), (1, 0), (t, t), (0, 1))

        def sliver():
            width, height = (10 ** rng.uniform(-13, 0) for _ in range(2))
            return flat((0, 0), (width, 0), (width, height), (0, height))

        shapes = {
            "box": lambda: flat((0, 0), (3, 0), (3, 2), (0, 2)),
            "tied axes": lambda: [(0, 0, 0), (1, 0, 1), (1, 1, 1), (0, 1, 0)],
            "bent": lambda: [
                (x, y, rng.gauss(0, 0.3)) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))
            ],
            "random": lambda: flat(*((rng.random(), rng.random()) for _ in range(4))),
            "grid": lambda: [
                tuple(rng.randint(-1, 1) for _ in range(3)) for _ in range(4)
            ],
            "wedge": wedge,
            "sliver": sliver,
        }
        for name, shape in shapes.items():
            for _ in range(300):
                quad = shape()
                start = rng.randrange(4)
                quad = (quad[start:] + quad[:start])[:: rng.choice((-1, 1))]
                angle = rng.choice((0, math.pi / 4, rng.uniform(0, 6)))
                size = rng.choice((1, 1, 1e-300, 1e-6, 1e6, 1.2e308))
                shift = rng.choice((0, 0, 1000 * size if size < 1e300 else 0))
                cos, sin = math.cos(angle), math.sin(angle)
                points = [
                    (
                        (cos * x - sin * z) * size + shift,
                        y * size - shift,
                        (sin * x + cos * z) * size,
                    )
                    for x, y, z in quad
                ]
                if not all(math.isfinite(value) for p in points for value in p):
                    continue
                with self.subTest(shape=name, points=points):
                    actual = self.outcome(points)
                    with patch("studkit.triangulation._convex_quad", return_value=None):
                        self.assertEqual(actual, self.outcome(points))

    def outcome(self, points):
        # repr keeps every digit and the sign of zero.
        try:
            return repr(triangulate(points, [(0, 1, 2, 3)], ["stone"]))
        except ValueError as error:
            return str(error)

    def test_only_clearly_convex_quads_skip_ear_clipping(self):
        square = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
        for name, points, general in [
            ("square", square, False),
            ("reversed", square[::-1], False),
            ("bent", [*square[:3], (0, 1, 0.2)], False),
            ("concave", [*square[:2], (0.2, 0.2, 0), square[3]], True),
            ("straight corner", [*square[:2], (0.5, 0.5, 0), square[3]], True),
            ("bow-tie", [square[i] for i in (0, 1, 3, 2)], True),
            ("repeated point", [*square[:3], square[0]], True),
            ("sliver", [(x, y * 1e-10, z) for x, y, z in square], True),
        ]:
            with (
                self.subTest(name),
                patch(
                    "studkit.triangulation._project",
                    side_effect=ValueError("general path"),
                ) as project,
            ):
                self.assertEqual(self.outcome(points) == "general path", general)
                self.assertEqual(project.called, general)

    def test_collinear_boundary_vertices_survive(self):
        points = [(0, 0, 0), (0, 0, 1), (0, 0, 2), (0, 2, 2), (0, 2, 0)]
        triangles = triangulate(points, [(0, 1, 2, 3, 4)], ["stone"])
        self.assertEqual(len(triangles), 3)
        self.assertEqual(
            {i for triangle in triangles for i in triangle[:3]}, set(range(5))
        )
        self.assertTrue(all(normal == (-1, 0, 0) for *_, normal in triangles))

    def test_disconnected_closed_solids_face_outward(self):
        model = Build("Test")
        centers = [(10000, 50, 25), (-10000, -40, -700)]
        for material, center in zip(["left", "right"], centers):
            model.box(material, center, (2, 4, 6))
        points, faces, paint = model.groups[0]
        faces[:6] = [face[::-1] for face in faces[:6]]
        faces[9] = faces[9][::-1]

        triangles = triangulate(points, faces, paint)
        self.assertEqual(
            [material for *_, material, _ in triangles], ["left"] * 12 + ["right"] * 12
        )
        for a, b, c, material, normal in triangles:
            center = centers[material == "right"]
            side = [
                sum(points[index][axis] for index in (a, b, c)) / 3 for axis in range(3)
            ]
            self.assertGreater(
                sum((p - q) * n for p, q, n in zip(side, center, normal)), 0
            )
            self.assertAlmostEqual(math.hypot(*normal), 1)

    def test_open_faces_follow_first_face_winding(self):
        points = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
        result = triangulate(points, [(0, 1, 2), (0, 3, 2)], ["one", "two"])
        self.assertEqual(
            result, [(0, 1, 2, "one", (0, 0, 1)), (0, 2, 3, "two", (0, 0, 1))]
        )

    def test_empty_and_invalid_polygons(self):
        self.assertEqual(triangulate([], [], []), [])
        points = [(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 2, 0), (3, 2, 0)]
        for face, message in [
            ((0, 1, 1), "invalid vertex indices"),
            ((0, 1, 5), "invalid vertex indices"),
            ((0, 1, 2), "degenerate triangle"),
            ((0, 4, 3, 2), "intersecting edges"),
        ]:
            with self.subTest(face=face), self.assertRaisesRegex(ValueError, message):
                triangulate(points, [face], ["stone"])
        with self.assertRaisesRegex(ValueError, "one material per face"):
            triangulate(points, [(0, 1, 3)], [])
        with self.assertRaisesRegex(ValueError, "finite XYZ"):
            triangulate([(0, 0, math.nan)], [], [])
