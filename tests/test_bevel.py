import math
import unittest
from collections import Counter

from studkit.bevel import beveled_box
from studkit.geometry import Build
from studkit.triangulation import triangulate


class BeveledBoxTests(unittest.TestCase):
    def test_zero_radius_matches_the_existing_box(self):
        center, size = (5, -2, 1), (10, 4, 8)
        build = Build("Plain")
        build.box("stone", center, size)
        points, faces, _ = build.groups[0]
        self.assertEqual(beveled_box(center, size), (points, faces))

    def test_indexed_mesh_is_closed_with_outward_winding(self):
        center, size = (10, -5, 2), (6, 4, 10)
        for segments in range(1, 9):
            with self.subTest(segments=segments):
                points, faces = beveled_box(center, size, 1, segments)
                self.assertEqual(len(points), 4 * (segments + 1) * (segments + 2))
                self.assertEqual(len(set(points)), len(points))
                self.assertEqual(len(faces), 6 + 12 * segments + 8 * segments**2)
                for axis, coordinates in enumerate(zip(*points)):
                    self.assertEqual(min(coordinates), center[axis] - size[axis] / 2)
                    self.assertEqual(max(coordinates), center[axis] + size[axis] / 2)

                edges = Counter(
                    (a, b) for face in faces for a, b in zip(face, face[1:] + face[:1])
                )
                self.assertTrue(
                    all(
                        count == 1 and edges[b, a] == 1
                        for (a, b), count in edges.items()
                    )
                )
                self.assertEqual(len(points) - len(edges) // 2 + len(faces), 2)

                triangles = triangulate(points, faces, ["stone"] * len(faces))
                self.assertEqual(len(triangles), 12 + 24 * segments + 8 * segments**2)
                signed_volume = 0
                for a, b, c in (face[:3] for face in faces):
                    u, v, w = [
                        tuple(x - o for x, o in zip(points[i], center))
                        for i in (a, b, c)
                    ]
                    signed_volume += sum(
                        u[i]
                        * (
                            v[(i + 1) % 3] * w[(i + 2) % 3]
                            - v[(i + 2) % 3] * w[(i + 1) % 3]
                        )
                        for i in range(3)
                    )
                self.assertGreater(signed_volume, 0)

    def test_segment_count_controls_the_round_profile(self):
        center, size = (0, 0, 0), (6, 6, 6)
        chamfer, _ = beveled_box(center, size, 1)
        self.assertIn((2, 3, 2), chamfer)
        self.assertIn((2, 2, 3), chamfer)
        diagonal = 2 + math.sqrt(0.5)
        rounded, _ = beveled_box(center, size, 1, 2)
        seam = [
            point
            for point in rounded
            if point[0] == 2 and point[1:] == (diagonal, diagonal)
        ]
        self.assertEqual(len(seam), 1)

    def test_rejects_invalid_dimensions_radius_and_segments(self):
        origin, size = (0, 0, 0), (6, 4, 2)
        for center, dimensions, radius, segments in [
            ((0, 0), size, 0, 1),
            ((0, 0, math.nan), size, 0, 1),
            ((0, 0, 10**400), size, 0, 1),
            (origin, (6, 0, 2), 0, 1),
            (origin, (6, -4, 2), 0, 1),
            (origin, (6, math.inf, 2), 0, 1),
            (origin, (6, "4", 2), 0, 1),
            (origin, size, -0.5, 1),
            (origin, size, 1, 1),
            (origin, size, math.inf, 1),
            (origin, size, math.nan, 1),
            (origin, size, 0.5, 0),
            (origin, size, 0.5, 9),
            (origin, size, 0.5, 2.5),
            (origin, size, 0.5, True),
            ((1e30, 0, 0), size, 0.5, 1),
            ((1.7e308, 0, 0), (1e308, 4, 2), 0.5, 1),
        ]:
            with self.subTest(
                center=center, size=dimensions, radius=radius, segments=segments
            ):
                with self.assertRaises(ValueError):
                    beveled_box(center, dimensions, radius, segments)
