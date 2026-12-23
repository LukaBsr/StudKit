import json
import math
import unittest
from collections import Counter
from pathlib import Path

from studkit.constraints import inspect_mesh
from studkit.desert import DESERT, adobe, dome, stall, windtower
from studkit.geometry import Build
from studkit.native import artifacts
from studkit.pipeline import build, load_recipe
from studkit.registry import COLORS, DEFAULT_BUDGET, GLOW
from studkit.shell import DOOR_HEIGHT, DOOR_WIDTH, FLOOR
from studkit.trades import TRADES

EXTREMES = (
    (adobe, {}),
    (adobe, {"storeys": 2, "shade": True}),
    (adobe, {"storeys": 3, "width": 26, "shade": True, "stairs": False}),
    (adobe, {"storeys": 3, "width": 20.5, "shade": True}),
    (dome, {}),
    (dome, {"rise": 0.6}),
    (dome, {"width": 28, "rise": 1.4}),
    (windtower, {}),
    (windtower, {"height": 24}),
    (windtower, {"height": 44}),
    (stall, {}),
    (stall, {"width": 6}),
    (stall, {"width": 14}),
)


def construct(model, detail=1, **params):
    mesh = Build(model.__name__, GLOW)
    model(mesh, detail, **params)
    mesh.validate(COLORS, DEFAULT_BUDGET)
    return mesh, inspect_mesh(mesh, {"no_degenerate_faces": True})


def ceiling(mesh, x, y, z):
    """Return the height of the first face straight above a point."""
    heights = []
    for points, faces, _ in mesh.groups:
        for face in faces:
            a = points[face[0]]
            for i in range(1, len(face) - 1):
                b, c = points[face[i]], points[face[i + 1]]
                area = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
                if abs(area) < 1e-9:
                    continue
                v = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / area
                w = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / area
                if min(v, w, 1 - v - w) >= 0:
                    height = a[1] + v * (b[1] - a[1]) + w * (c[1] - a[1])
                    if height > y:
                        heights.append(height)
    return min(heights)


def crossing(mesh, lower, upper):
    """List faces whose bounding box enters the interior of a clear volume."""
    found = []
    for points, faces, _ in mesh.groups:
        for face in faces:
            axes = list(zip(*(points[index] for index in face)))
            if all(
                min(axis) < high - 1e-6 and max(axis) > low + 1e-6
                for axis, low, high in zip(axes, lower, upper)
            ):
                found.append(axes)
    return found


def shell_volumes(points, faces):
    """Return the signed volume of every connected component."""
    parent = list(range(len(points)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for face in faces:
        for i in face[1:]:
            parent[root(i)] = root(face[0])
    volumes = Counter()
    for face in faces:
        key = root(face[0])
        origin = points[key]
        a, *rest = (
            [value - base for value, base in zip(points[i], origin)] for i in face
        )
        for b, c in zip(rest, rest[1:]):
            volumes[key] += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                + a[1] * (b[2] * c[0] - b[0] * c[2])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            )
    return volumes.values()


class DesertBuildings(unittest.TestCase):
    def test_detail_adds_triangles_within_budget(self):
        for model, params in EXTREMES:
            previous = 0
            for detail in range(3):
                with self.subTest(model=model.__name__, params=params, detail=detail):
                    mesh, report = construct(model, detail, pane="frost", **params)
                    self.assertGreater(report["triangles"], previous * 1.1)
                    previous = report["triangles"]
                    self.assertEqual(report["bounds"][0][1], 0)
                    self.assertIn("frost", mesh.groups[1][2])

    def test_components_are_closed_and_face_outward(self):
        for model, params in EXTREMES:
            for detail in range(3):
                mesh, _ = construct(model, detail, **params)
                for points, faces, _ in mesh.groups:
                    with self.subTest(model=model.__name__, params=params):
                        edges = Counter(
                            edge
                            for face in faces
                            for edge in zip(face, face[1:] + face[:1])
                        )
                        self.assertEqual(set(edges.values()), {1})
                        self.assertTrue(all((b, a) in edges for a, b in edges))
                        self.assertGreater(min(shell_volumes(points, faces)), 0)

    def test_default_buildings_fit_the_trade_lot(self):
        for model in (adobe, dome, windtower):
            for detail in range(3):
                _, report = construct(model, detail)
                (left, _, rear), (right, _, front) = report["bounds"]
                self.assertGreaterEqual(min(left, rear), -10)
                self.assertLessEqual(max(right, front), 10)

    def test_entrances_are_clear(self):
        half = DOOR_WIDTH / 2
        for model, params in EXTREMES:
            if model is stall:
                continue
            face = 5.5 if model is windtower else 8
            for detail in range(3):
                with self.subTest(model=model.__name__, params=params, detail=detail):
                    mesh, _ = construct(model, detail, **params)
                    blocked = crossing(
                        mesh,
                        (-half, FLOOR, face - 2),
                        (half, FLOOR + DOOR_HEIGHT, face + 2),
                    )
                    self.assertEqual(blocked, [])

    def test_dome_is_open_to_its_vault(self):
        spring = 11.5 + 2.9  # Roof and drum. The vault starts here.
        for detail in range(3):
            for params in ({}, {"rise": 0.6}, {"width": 28, "rise": 1.4}):
                mesh, _ = construct(dome, detail, **params)
                crown = 4.75 * params.get("rise", 1) * 0.9
                with self.subTest(detail=detail, params=params):
                    self.assertGreater(ceiling(mesh, 2.2, 6, 0.3), spring + 0.5)
                    self.assertGreater(ceiling(mesh, 0.01, 6, 0.02), spring + crown)
                    for step in range(40):
                        angle = step * math.tau / 40 + 0.01
                        x, z = 4.4 * math.cos(angle), 4.4 * math.sin(angle)
                        self.assertGreater(ceiling(mesh, x, 6, z), spring)

    def test_stairs_reach_the_terrace(self):
        for storeys in (1, 2, 3):
            for width in (20, 26) if storeys == 3 else (18, 26):
                mesh, _ = construct(adobe, 2, storeys=storeys, width=width)
                # Walk from the rear landing across the wall onto the roof.
                clear = crossing(
                    mesh,
                    (width / 2 - 6.5, 10.5, -6.2),
                    (width / 2 - 0.8, 10.5 + DOOR_HEIGHT, -4),
                )
                self.assertEqual(clear, [])
                treads = {
                    round(y, 6)
                    for x, y, z in mesh.groups[0][0]
                    if math.isclose(x, width / 2 - 0.6)
                }
                self.assertLessEqual({0.75 * step for step in range(1, 15)}, treads)
        mesh, _ = construct(adobe, 1, stairs=False)
        self.assertTrue(crossing(mesh, (7, 10.5, -6.5), (8.9, 12, -4)))

    def test_upper_doors_open_onto_terraces(self):
        mesh, _ = construct(adobe, 2, storeys=3, width=20, shade=True)
        # Each door is centered on its block: 9.6 wide at Z=3.9, then 7.8 at Z=-0.7.
        for x, floor, front in ((-4.3, 10.5, 3.9), (-4.3, 20, -0.7)):
            blocked = crossing(
                mesh,
                (x - DOOR_WIDTH / 2, floor, front - 3),
                (x + DOOR_WIDTH / 2, floor + DOOR_HEIGHT, front + 1.5),
            )
            self.assertEqual(blocked, [])

    def test_silhouettes_differ_from_the_gabled_trades(self):
        def crown(mesh):
            top = max(y for points, _, _ in mesh.groups for _, y, _ in points)
            points = [p for group in mesh.groups for p in group[0] if p[1] > top - 3]
            return max(x for x, _, _ in points) - min(x for x, _, _ in points)

        inn = Build("inn", GLOW)
        TRADES["inn"](inn, 0)
        self.assertLess(crown(inn), 7)
        self.assertGreater(crown(construct(adobe, 0, storeys=1, stairs=False)[0]), 16)

    def test_parameters_change_the_mesh(self):
        for low, high, axis in (
            (construct(windtower, height=24), construct(windtower, height=44), 1),
            (construct(dome, rise=0.6), construct(dome, rise=1.4), 1),
            (construct(dome, width=18), construct(dome, width=28), 0),
            (construct(adobe, storeys=1), construct(adobe, storeys=2), 1),
            (construct(stall, width=6), construct(stall, width=14), 0),
        ):
            self.assertGreater(high[1]["bounds"][1][axis], low[1]["bounds"][1][axis])
        for height in (24, 32.5, 44):
            _, report = construct(windtower, height=height)
            self.assertAlmostEqual(report["bounds"][1][1], height)
        for wall in ("gold", "light", "brass"):
            mesh, _ = construct(adobe, wall=wall, accent="red")
            self.assertIn("red", mesh.groups[0][2])

    def test_rejects_invalid_parameters(self):
        for model, params, message in (
            (adobe, {"storeys": 4}, "storeys must be an integer in 1..3"),
            (adobe, {"storeys": True}, "storeys must be an integer in 1..3"),
            (adobe, {"width": 17}, "width must be in 18..26"),
            (adobe, {"storeys": 3}, "need a width of at least 20"),
            (adobe, {"stairs": 1}, "stairs must be a boolean"),
            (adobe, {"shade": "yes"}, "shade must be a boolean"),
            (adobe, {"wall": "slate"}, "wall must be one of"),
            (adobe, {"wall": []}, "wall must be one of"),
            (dome, {"rise": 2}, "rise must be in 0.6..1.4"),
            (dome, {"width": float("nan")}, "width must be in 18..28"),
            (dome, {"pane": "slate"}, "pane must be a luminous palette key"),
            (dome, {"pane": []}, "pane must be a luminous palette key"),
            (windtower, {"height": 50}, "height must be in 24..44"),
            (windtower, {"accent": "amber"}, "accent must be one of"),
            (stall, {"width": "wide"}, "width must be in 6..14"),
        ):
            with (
                self.subTest(model=model.__name__, params=params),
                self.assertRaisesRegex(ValueError, message),
            ):
                construct(model, **params)


class DesertExamples(unittest.TestCase):
    def test_formats_match_and_export(self):
        paths = sorted(Path("examples/desert").glob("*.stud"))
        self.assertEqual(len(paths), 5)
        for path in paths:
            with self.subTest(path=path):
                data = build(load_recipe(path))
                twin = path.with_suffix(".json")
                self.assertEqual(data, build(json.loads(twin.read_text("utf-8"))))
                self.assertLessEqual(len(data["palette"]), 16)
                files = artifacts(data)
                self.assertTrue(files[data["name"] + ".glb"].startswith(b"glTF"))

    def test_registered_models_use_the_default_budget(self):
        for name in DESERT:
            for detail in ("low", "high", "max"):
                self.assertGreater(
                    build({"model": name, "detail": detail})["triangles"], 0
                )
