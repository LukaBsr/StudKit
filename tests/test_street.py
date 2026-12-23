import unittest

from studkit.constraints import inspect_mesh
from studkit.geometry import Build
from studkit.pipeline import build
from studkit.registry import COLORS, GLOW
from studkit.street import bench, plaza, road, stairs, streetlamp
from studkit.studscript import parse


def build_module(model, detail=1, **params):
    mesh = Build(model.__name__, GLOW)
    model(mesh, detail, **params)
    mesh.validate(COLORS, 2000)
    return mesh, inspect_mesh(mesh, {"no_degenerate_faces": True})


class StreetModules(unittest.TestCase):
    def test_paving_has_centered_bounds_and_shared_walking_level(self):
        for detail in range(3):
            for model, params in (
                (road, {"width": 10.5, "length": 19.25}),
                (plaza, {"width": 10.5, "depth": 19.25}),
            ):
                with self.subTest(model=model.__name__, detail=detail):
                    _, report = build_module(model, detail, **params)
                    self.assertEqual(
                        report["bounds"], [[-5.25, -0.5, -9.625], [5.25, 0, 9.625]]
                    )

    def test_stair_treads_ascend_toward_positive_z(self):
        for detail in range(3):
            mesh, report = build_module(
                stairs, detail, width=6, steps=3, rise=0.75, tread=2
            )
            self.assertEqual(report["bounds"], [[-3, 0, -3], [3, 2.25, 3]])
            vertices, faces, colors = mesh.groups[0]
            tops = [
                [vertices[index] for index in face]
                for face, color in zip(faces, colors, strict=True)
                if color == "slate"
            ]
            self.assertEqual(
                [[p[0][1], max(v[2] for v in p)] for p in tops],
                [[0.75, -1], [1.5, 1], [2.25, 3]],
            )
        build_module(stairs, 2, steps=1, rise=0.125, tread=0.5)
        build_module(stairs, 2, steps=24, rise=1, tread=4)

    def test_furniture_on_grade_and_glow_palette(self):
        for detail in range(3):
            _, seat = build_module(bench, detail, width=5.5)
            self.assertEqual(seat["bounds"][0][:2], [-2.75, 0])
            self.assertEqual(seat["bounds"][1][0], 2.75)
            for height in (4, 8, 16):
                mesh, lamp = build_module(
                    streetlamp, detail, height=height, pane="frost"
                )
                self.assertEqual(lamp["bounds"][0][1], 0)
                self.assertAlmostEqual(lamp["bounds"][1][1], height)
                self.assertEqual(set(mesh.groups[1][2]), {"frost"})

    def test_rejects_invalid_parameters(self):
        for model, params in (
            (road, {"length": float("inf")}),
            (plaza, {"width": True}),
            (stairs, {"steps": 4.5}),
            (stairs, {"rise": 0}),
            (streetlamp, {"pane": "slate"}),
            (streetlamp, {"pane": []}),
            (bench, {"width": "wide"}),
        ):
            with (
                self.subTest(model=model.__name__, params=params),
                self.assertRaises(ValueError),
            ):
                build_module(model, **params)

    def test_public_models_compose_and_join(self):
        for model in (road, plaza, stairs, streetlamp, bench):
            self.assertGreater(build({"model": model.__name__})["triangles"], 0)
        data = build(
            parse("""scene Street {
  road width=8 length=12
  road width=8 length=12 at 0 0 12
  plaza width=8 depth=8 at 0 0 22
  streetlamp at -3 0 20
  bench at 1 0 22
  require no_degenerate_faces
}""")
        )
        self.assertEqual(data["report"]["instances"], 5)
        self.assertEqual(data["report"]["bounds"], [[-4, -0.5, -6], [4, 8, 26]])
