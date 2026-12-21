import unittest

from studkit.__main__ import COLORS, GLOW
from studkit.constraints import inspect_mesh
from studkit.furniture import FURNITURE, SIZES
from studkit.geometry import Build


class FurnitureTest(unittest.TestCase):
    def test_grounded_centered_meshes_fit_their_envelopes_at_all_details(self):
        sizes = {
            "table": (4, 2.6, 2.5),
            "chair": (1.6, 3, 1.6),
            "shelf": (4, 5, 1.2),
            "bed": (3, 2.5, 6),
            "barrel": (1.8, 2.3, 1.8),
            "counter": (7, 3.5, 1.8),
        }
        self.assertEqual(SIZES, sizes)
        self.assertEqual(FURNITURE.keys(), SIZES.keys())
        for name, generator in FURNITURE.items():
            width, height, depth = SIZES[name]
            previous_triangles = 0
            for detail in range(3):
                with self.subTest(model=name, detail=detail):
                    mesh = Build(name, GLOW)
                    generator(mesh, detail)
                    mesh.validate(COLORS, 700)
                    report = inspect_mesh(mesh, {"no_degenerate_faces": True})
                    lower, upper = report["bounds"]
                    for actual, expected in zip(lower, (-width / 2, 0, -depth / 2)):
                        self.assertAlmostEqual(actual, expected)
                    for actual, expected in zip(upper, (width / 2, height, depth / 2)):
                        self.assertAlmostEqual(actual, expected)
                    self.assertGreater(report["triangles"], previous_triangles)
                    previous_triangles = report["triangles"]
                    self.assertIn("red", mesh.groups[0][2])

    def test_accent_replaces_default_material_without_changing_geometry(self):
        for name, generator in FURNITURE.items():
            with self.subTest(model=name):
                base, accented = Build(name, GLOW), Build(name, GLOW)
                generator(base, 2)
                generator(accented, 2, accent="purple")
                vertices, faces, materials = accented.groups[0]
                self.assertEqual((vertices, faces), base.groups[0][:2])
                self.assertEqual(
                    materials,
                    [
                        "purple" if color == "red" else color
                        for color in base.groups[0][2]
                    ],
                )
