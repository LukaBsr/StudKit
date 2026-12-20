import unittest

from studkit.__main__ import COLORS
from studkit.constraints import inspect_mesh
from studkit.geometry import Build
from studkit.shell import DOOR_HEIGHT, DOOR_WIDTH, FLOOR, Plan, shell


class ShellTests(unittest.TestCase):
    def test_sizes_and_clearance(self):
        for plan in (
            Plan(),
            Plan(3, 12, 10, 0.6),
            Plan(7, 32, 18, 1.5),
            Plan(5, 19.5, 13, 1.1),
        ):
            b = Build("shell")
            shell(b, plan)
            b.validate(COLORS, 10000)
            report = inspect_mesh(b, {"no_degenerate_faces": True})
            self.assertEqual(
                report["bounds"][1],
                [plan.width / 2 + 0.3, plan.eaves, plan.depth / 2 + 0.3],
            )
            # Check every polygon's bounds, including faces that span the whole opening.
            for points, faces, _ in b.groups:
                for face in faces:
                    x, y, z = zip(*(points[i] for i in face))
                    self.assertFalse(
                        max(z) > 0
                        and min(x) < DOOR_WIDTH / 2
                        and max(x) > -DOOR_WIDTH / 2
                        and max(y) > FLOOR
                        and min(y) < FLOOR + DOOR_HEIGHT
                    )

    def test_invalid_dimensions(self):
        for args in (
            {"bays": 4},
            {"bays": True},
            {"pitch": float("inf")},
            {"depth": 11},
            {"eaves": 19},
            {"pitch": 0},
        ):
            with self.assertRaises(ValueError):
                Plan(**args)
