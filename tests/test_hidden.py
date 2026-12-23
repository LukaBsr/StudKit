import importlib.util
import io
import json
import math
import random
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from studkit.__main__ import main
from studkit.geometry import Build
from studkit.glb import mesh_summary
from studkit.hidden import trim
from studkit.native import artifacts, model_glb, prepare
from studkit.pipeline import build, load_recipe

ARCH = [(0, 0), (6, 0), (6, 5), (4, 5), (4, 2), (2, 2), (2, 5), (0, 5)]


def meshes_of(b):
    palette = dict(stone="777777", other="999999", lamp="ffcc44")
    groups = [(points, faces, paint) for points, faces, paint in b.groups]
    return prepare(dict(name="Test", palette=palette, groups=groups))[1]


def cut(b):
    """Return the kept and dropped triangles of each layer."""
    before = meshes_of(b)
    result = []
    for (points, triangles), (same, kept) in zip(before[0], trim(before)[0]):
        assert same is points
        assert kept == [t for t in triangles if t in kept]
        result.append((kept, [t for t in triangles if t not in kept]))
    return result


def scene():
    return Build("Test", ["lamp"])


def bounds(points, triangles):
    used = [points[i] for t in triangles for i in t[:3]]
    return [(min(axis), max(axis)) for axis in zip(*used)]


def subtract(a, b):
    return [x - y for x, y in zip(a, b)]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def hits(corners, origin, ray):
    """Yield the index, distance and side of every triangle that a ray crosses."""
    for index, (a, first, second) in enumerate(corners):
        p = cross(ray, second)
        size = dot(first, p)
        if abs(size) < 1e-12:
            continue
        away = subtract(origin, a)
        u = dot(away, p) / size
        if not 0 <= u <= 1:
            continue
        q = cross(away, first)
        v = dot(ray, q) / size
        distance = dot(second, q) / size
        if v >= 0 and u + v <= 1 and distance > 0:
            yield index, distance, 1 if size > 0 else -1


class RayTests(unittest.TestCase):
    """Compare with ray casting, which shares no code with the trimmer."""

    def check(self, layers, kept, rng, rays):
        corners, dropped = [], []
        for (points, triangles), (_, left) in zip(layers, kept):
            left = set(map(id, left))
            for triangle in triangles:
                a, b, c = (points[i] for i in triangle[:3])
                corners.append((a, subtract(b, a), subtract(c, a)))
                dropped.append(id(triangle) not in left)
        targets = [i for i, drop in enumerate(dropped) if drop]
        self.assertTrue(targets)
        box = [bounds(points, triangles) for points, triangles in layers if triangles]
        low, high = (
            [f(b[k][f is max] for b in box) for k in range(3)] for f in (min, max)
        )
        size = math.dist(low, high)
        used = 0
        for number in range(rays):
            a, first, second = corners[rng.choice(targets)]
            u, v = sorted((rng.random(), rng.random()))
            target = [p + u * q + (1 - v) * r for p, q, r in zip(a, first, second)]
            reach = size * 10 ** rng.uniform(-2.5, 0.5)
            if number % 2:
                view = [x + rng.gauss(0, reach) for x in target]
            else:
                view = [rng.uniform(x, y) for x, y in zip(low, high)]
            # The view must be outside every solid. Crossings cancel out then.
            probe = [rng.gauss(0, 1) for _ in range(3)]
            if sum(side for _, _, side in hits(corners, view, probe)):
                continue
            used += 1
            nearest = {True: math.inf, False: math.inf}
            for index, distance, _ in hits(corners, view, subtract(target, view)):
                key = dropped[index]
                nearest[key] = min(nearest[key], distance)
            self.assertGreaterEqual(nearest[True], nearest[False] - 1e-7, view)
        self.assertGreater(used, rays / 5)

    def test_models(self):
        rng = random.Random(122)
        for spec, rays in (
            ({"model": "column", "detail": "max"}, 150),
            ({"model": "table"}, 100),
            ({"model": "streetlamp"}, 100),
            ({"model": "windtower", "detail": "low"}, 60),
            ({"model": "arcade", "detail": "low"}, 60),
        ):
            with self.subTest(spec):
                _, (layers,) = prepare(build(spec))
                self.check(layers, trim([layers])[0], rng, rays)

    def test_random_solids(self):
        """Overlapping, touching and tilted solids, some of them not convex."""
        rng = random.Random(7)
        for seed in range(12):
            b = scene()
            for _ in range(10):
                at = [rng.randint(-2, 2) for _ in range(3)]
                size = [rng.randint(1, 4) for _ in range(3)]
                b.box(rng.choice(("stone", "lamp")), at, size)
            b.rod("stone", (-3, -3, 0), (3, rng.randint(-2, 3), 0), 1.5, 2)
            b.lathe("stone", (rng.randint(-2, 2), -1, 0), [(0, 1), (2, 2), (3, 1)])
            b.poly("stone", [(x - 3, y - 2) for x, y in ARCH], 1, 2)
            (layers,) = meshes_of(b)
            with self.subTest(seed):
                self.check(layers, trim([layers])[0], rng, 80)


class TrimTests(unittest.TestCase):
    def test_enclosed_part(self):
        b = scene()
        b.box("stone", (0, 0, 0), (4, 4, 4))
        b.box("other", (0, 0, 0), (2, 2, 2))
        (kept, dropped), _ = cut(b)
        self.assertEqual({t[3] for t in kept}, {0})
        self.assertEqual((len(kept), len(dropped)), (12, 12))

    def test_touching_faces(self):
        b = scene()
        b.box("stone", (0, 0, 0), (4, 2, 4))
        b.box("other", (0, 2, 0), (2, 2, 2))
        (kept, dropped), _ = cut(b)
        # The upper box loses its base. The larger face below stays visible.
        self.assertEqual({(t[3], t[4][1]) for t in dropped}, {(1, -1)})
        self.assertEqual(len(dropped), 2)

    def test_equal_touching_faces_are_both_hidden(self):
        b = scene()
        b.box("stone", (0, 0, 0), (2, 2, 2))
        b.box("other", (0, 2, 0), (2, 2, 2))
        (kept, dropped), _ = cut(b)
        self.assertEqual(Counter(t[3] for t in dropped), {0: 2, 1: 2})

    def test_visible_coplanar_faces_stay(self):
        b = scene()
        b.box("stone", (0, 0, 0), (4, 4, 4))
        b.box("other", (0, 1, 0), (2, 2, 2))
        (kept, dropped), _ = cut(b)
        self.assertEqual({t[4] for t in kept if t[3] == 1}, {(0, 1, 0)})
        self.assertEqual(len(dropped), 10)

    def test_equal_parts_do_not_remove_each_other(self):
        b = scene()
        for material in ("stone", "other", "stone"):
            b.box(material, (1, 2, 3), (2, 3, 4))
        ((_, dropped), _) = cut(b)
        self.assertEqual(dropped, [])

    def test_small_gaps_stay_visible(self):
        for gap, count in ((1e-6, 0), (-1e-6, 2), (0, 2)):
            b = scene()
            b.box("stone", (0, 0, 0), (4, 2, 4))
            b.box("other", (0, 2 + gap, 0), (2, 2, 2))
            ((_, dropped), _) = cut(b)
            self.assertEqual(len(dropped), count, gap)

    def test_partly_hidden_faces_stay_whole(self):
        b = scene()
        b.box("stone", (0, 0, 0), (4, 4, 4))
        b.box("other", (0, 0, 0), (6, 1, 1))
        ((_, dropped), _) = cut(b)
        self.assertEqual(dropped, [])

    def test_several_solids_hide_a_face_together(self):
        for gap, count in ((0, 12), (0.001, 4)):
            b = scene()
            b.box("other", (0, 0, 0), (6, 1, 1))
            for x in (-1, 1):
                b.box("stone", (x * (2 + gap), 0, 0), (4, 2, 2))
            ((_, dropped), _) = cut(b)
            hidden = [t for t in dropped if t[3] == 1]
            self.assertEqual(len(hidden), count)

    def test_solids_with_openings_hide_nothing(self):
        b = scene()
        b.poly("stone", ARCH, 0, 2)
        b.box("other", (3, 4, 0), (1, 1, 1))
        b.box("other", (1, 3, 0), (1, 1, 1))
        ((_, dropped), _) = cut(b)
        self.assertEqual(dropped, [])

    def test_open_surfaces(self):
        b = scene()
        b.box("stone", (0, 0, 0), (4, 4, 4))
        points, faces, _ = b.groups[0]
        faces.pop()
        b.groups[0][2].pop()
        b.box("other", (0, 0, 0), (2, 2, 2))
        ((_, dropped), _) = cut(b)
        self.assertEqual(dropped, [])
        # The back of a single face is visible too, unless a solid surrounds it.
        for y, count in ((2, 0), (0, 2)):
            b = scene()
            b.box("stone", (0, 0, 0), (4, 4, 4))
            square = [(-1, y, -1), (1, y, -1), (1, y, 1), (-1, y, 1)]
            b.add("other", square, [(0, 1, 2, 3)])
            ((_, dropped), _) = cut(b)
            self.assertEqual(len(dropped), count)

    def test_glow_hides_nothing_and_keeps_its_bounds(self):
        b = scene()
        b.box("lamp", (0, 0, 0), (4, 4, 4))
        b.box("stone", (0, 0, 0), (2, 2, 2))
        self.assertEqual([len(dropped) for _, dropped in cut(b)], [0, 0])
        b = scene()
        b.box("stone", (0, 0, 0), (4, 4, 4))
        b.lathe("lamp", (0, 0, 0), [(-1, 0.5), (1, 1)], 16)
        (_, stone), (kept, dropped) = cut(b)
        self.assertEqual(stone, [])
        self.assertTrue(dropped)
        self.assertLessEqual(len(kept), 6)
        points = b.groups[1][0]
        self.assertEqual(bounds(points, kept), bounds(points, kept + dropped))


class ExportTests(unittest.TestCase):
    def test_only_the_glb_changes(self):
        data = build(load_recipe(Path("examples/inns/wayfarer.stud")))
        plain, trimmed = artifacts(data), artifacts(data, trim_hidden=True)
        self.assertEqual(plain.keys(), trimmed.keys())
        for name in plain:
            self.assertEqual(plain[name] == trimmed[name], name != "Wayfarer.glb")
        self.assertEqual(trimmed["Wayfarer.glb"], model_glb(data, trim_hidden=True))
        self.assertEqual(plain["Wayfarer.glb"], model_glb(data))
        before, after = (mesh_summary(f["Wayfarer.glb"]) for f in (plain, trimmed))
        self.assertEqual(before["triangles"], data["triangles"])
        self.assertLess(after["triangles"], 0.8 * data["triangles"])
        self.assertLess(after["largest"], before["largest"])
        for key in ("meshes", "placed"):
            self.assertEqual(before[key], after[key])

    def test_layer_bounds_do_not_change(self):
        for recipe in ("hall.stud", "desert/bazaar.stud", "markets/port.stud"):
            data = build(load_recipe(Path("examples") / recipe))
            _, meshes = prepare(data)
            for before, after in zip(meshes, trim(meshes)):
                for (points, triangles), (_, kept) in zip(before, after):
                    self.assertEqual(bounds(points, triangles), bounds(points, kept))

    def test_meshes_are_split_after_trimming(self):
        b = scene()
        b.box("stone", (0, 0, 0), (40, 4, 40))
        for x in range(-9, 9):
            rings = [(-1 + i / 50, 0.2 + i % 2 / 10) for i in range(100)]
            b.lathe("other", (x, 0, 0), rings, 6)
        data = dict(name="Big", palette=dict(stone="777777", other="999999"))
        data.update(groups=b.groups, triangles=b.triangles())
        self.assertEqual(mesh_summary(model_glb(data))["meshes"], 2)
        summary = mesh_summary(model_glb(data, trim_hidden=True))
        self.assertEqual((summary["meshes"], summary["triangles"]), (1, 12))

    @unittest.skipUnless(importlib.util.find_spec("manifold3d"), "optional solids")
    def test_boolean_results(self):
        data = build({"model": "solid", "params": {"op": "difference"}})
        self.assertEqual(model_glb(data), model_glb(data, trim_hidden=True))

    def run_main(self, *arguments):
        with (
            patch("sys.argv", ["studkit", *arguments]),
            redirect_stdout(io.StringIO()) as output,
            redirect_stderr(io.StringIO()) as error,
        ):
            try:
                main()
            except SystemExit:
                return error.getvalue()
        return output.getvalue().splitlines()

    def test_command(self):
        with tempfile.TemporaryDirectory() as out:
            args = ["examples/inns/wayfarer.stud", "--out", out, "--mode"]
            plain = self.run_main(*args, "native")
            trimmed = self.run_main(*args, "native", "--trim-hidden")
            glb = (Path(out) / "Wayfarer" / "Wayfarer.glb").read_bytes()
            self.assertEqual(trimmed[:2], plain[:2])
            self.assertEqual(len(trimmed), len(plain) + 1)
            left = mesh_summary(glb)["triangles"]
            line = f"hidden faces removed, {left} of 10748 triangles left"
            self.assertEqual(trimmed[-1], line)
            shapes = json.loads((Path(out) / "Wayfarer" / "Shapes.json").read_bytes())
            layers = shapes["models"]["Wayfarer"]
            self.assertEqual(sum(len(layer[1]) for layer in layers), 10748)

            preview = self.run_main(*args, "preview", "--no-open", "--trim-hidden")
            self.assertEqual(preview[0], line)
            self.assertEqual(Path(preview[1]).name, "Wayfarer.html")

            message = "--trim-hidden requires a recipe"
            self.assertIn(message, self.run_main(args[0], "--trim-hidden"))
            path = str(Path(out) / "Wayfarer" / "Wayfarer.glb")
            error = self.run_main(path, "--mode", "preview", "--trim-hidden")
            self.assertIn(message, error)


if __name__ == "__main__":
    unittest.main()
