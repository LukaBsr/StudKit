import json
import unittest

from studkit.constraints import inspect_mesh
from studkit.geometry import Build


class ConstraintTests(unittest.TestCase):
    def test_measurements_count_distinct_used_materials_across_groups(self):
        build = Build("sample", glow=("glow", "unused"))
        build.box("base", (-1, 0, 0), (2, 4, 6))
        build.box("base", (1, 0, 0), (2, 4, 6))
        build.box("glow", (0, 0, 0), (1, 1, 1))

        report = inspect_mesh(
            build,
            {
                "triangles": 36,
                "materials": 2,
                "symmetry": "x",
                "no_degenerate_faces": True,
            },
        )
        self.assertEqual(
            json.loads(json.dumps(report)),
            {"triangles": 36, "materials": 2, "bounds": [[-2, -2, -3], [2, 2, 3]]},
        )

    def test_limits_report_measured_and_allowed_counts(self):
        build = Build("sample", glow=("glow",))
        build.box("base", (0, 0, 0), (2, 4, 6))
        build.box("glow", (0, 0, 0), (1, 1, 1))
        with self.assertRaisesRegex(ValueError, "24 triangles.*23"):
            inspect_mesh(build, {"triangles": 23})
        with self.assertRaisesRegex(ValueError, "2 materials.*1"):
            inspect_mesh(build, {"materials": 1})

    def test_degenerate_fan_triangle_in_otherwise_valid_quad(self):
        build = Build("sample")
        build.add("base", [(0, 0, 0), (1, 0, 0), (2, 0, 0), (2, 1, 0)], [(0, 1, 2, 3)])
        self.assertEqual(inspect_mesh(build, {})["triangles"], 2)
        with self.assertRaisesRegex(ValueError, "fan triangle 1: area 0"):
            inspect_mesh(build, {"no_degenerate_faces": True})

    def test_vertical_face_has_area(self):
        build = Build("sample")
        build.add("base", [(0, 0, 0), (0, 1, 0), (0, 1, 1)], [(0, 1, 2)])
        self.assertEqual(
            inspect_mesh(build, {"no_degenerate_faces": True})["triangles"], 1
        )

    def test_symmetry_preserves_multiplicity_and_accepts_rounding(self):
        build = Build("sample")
        build.add("base", [(0, 1, 0), (0, -1.0000001, 0), (1, 0, 0)], [(0, 1, 2)])
        inspect_mesh(build, {"symmetry": "y"})
        with self.assertRaisesRegex(ValueError, "x=0.*1 unmatched"):
            inspect_mesh(build, {"symmetry": "x"})
        build.add("base", [(0, 1, 0), (1, 0, 0), (2, 0, 0)], [(0, 1, 2)])
        with self.assertRaisesRegex(ValueError, "y=0.*1 unmatched"):
            inspect_mesh(build, {"symmetry": "y"})
        inspect_mesh(build, {"symmetry": "z"})

    def test_invalid_requirements(self):
        build = Build("sample")
        invalid = (
            (None, "object"),
            ({"faces": 10}, "Unknown mesh constraint 'faces'"),
            ({"triangles": True}, "triangles.*positive integer"),
            ({"triangles": 2.0}, "triangles.*positive integer"),
            ({"materials": 0}, "materials.*positive integer"),
            ({"symmetry": "xy"}, "symmetry.*x, y, or z"),
            ({"no_degenerate_faces": False}, "no_degenerate_faces.*true"),
            ({"no_degenerate_faces": 1}, "no_degenerate_faces.*true"),
        )
        for requirements, error in invalid:
            with self.subTest(requirements=requirements):
                with self.assertRaisesRegex(ValueError, error):
                    inspect_mesh(build, requirements)
