import math
import unittest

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
