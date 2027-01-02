"""The public Python API and the pack contract of docs/python.md."""

import contextlib
import inspect
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import studkit
from studkit import geometry, native, pipeline, solids, studio
from studkit.registry import COLORS, GLOW
from studkit.triangulation import triangulate

GUIDE = Path("docs/python.md").read_text(encoding="utf-8")
POLICY = Path("docs/compatibility.md").read_text(encoding="utf-8")
# What every 1.x version keeps. Add new names and arguments, never remove one.
FUNCTIONS = {
    "load_recipe": (pipeline, ["path"]),
    "build": (pipeline, ["spec", "pack", "*variant"]),
    "artifacts": (native, ["data", "*trim_hidden"]),
    "model_glb": (native, ["data", "*trim_hidden"]),
    "studio_script": (studio, ["data"]),
}
DRAWING = {
    "box": ["center", "size"],
    "poly": ["outline", "z", "depth"],
    "rod": ["start", "end", "width", "depth"],
    "beam": ["start", "end", "width", "depth"],
    "arc": ["center", "radius", "width", "depth", "a=0", "b=tau", "n=32"],
    "lathe": ["base", "rings", "n=8", "depth=1", "angle=0"],
    "spire": ["base", "radius", "height"],
    "gem": ["center", "radius", "height"],
    "add": ["points", "faces"],
}
CUBE = "def cube(b, detail):\n    b.box('slate', (0, 1, 0), (2, 2, 2))\n"
SCENE = {"name": "Room", "parts": [{"model": "table"}], "collisions": "automatic"}


def code_blocks(language):
    return re.findall(rf"```{language}\n(.*?)```", GUIDE, re.S)


@contextlib.contextmanager
def folder():
    """Work in an empty folder, as a reader of the guide would."""
    before = Path.cwd()
    with tempfile.TemporaryDirectory() as path:
        os.chdir(path)
        try:
            yield Path(path)
        finally:
            os.chdir(before)


class ImportTests(unittest.TestCase):
    def test_public_names(self):
        self.assertEqual(set(studkit.__all__), {*FUNCTIONS, "Build"})
        for name, (module, _) in FUNCTIONS.items():
            self.assertIs(getattr(studkit, name), getattr(module, name))
            self.assertIn(name, dir(studkit))
        self.assertIs(studkit.Build, geometry.Build)
        with self.assertRaises(AttributeError):
            studkit.missing
        for name in ("box", "boolean", "emit"):
            self.assertTrue(callable(getattr(solids, name)))
            self.assertIn(f"`{name}`", GUIDE)

    def test_arguments(self):
        for name, (_, expected) in FUNCTIONS.items():
            found = inspect.signature(getattr(studkit, name)).parameters.values()
            shown = [
                "*" * (item.kind is inspect.Parameter.KEYWORD_ONLY) + item.name
                for item in found
            ]
            self.assertEqual(shown[: len(expected) - 1], expected[:-1])
            self.assertIn(expected[-1], shown)
            for item in found:
                if item.name not in [text.strip("*") for text in expected[:1]]:
                    self.assertIsNot(item.default, item.empty, (name, item.name))

    def test_guide_and_policy_list_the_same_names(self):
        table = set(re.findall(r"^\| `(\w+)\(", GUIDE, re.M))
        self.assertEqual(table, set(FUNCTIONS))
        start = POLICY.index("These names can be imported")
        listed = set(re.findall(r"^\| `(\w+)` \|", POLICY[start:], re.M))
        self.assertEqual(listed, set(studkit.__all__))

    def test_import_stays_small(self):
        code = (
            "import sys, studkit\n"
            "print(sorted(m for m in sys.modules if m.startswith('studkit')))\n"
            "from studkit import build, load_recipe\n"
            "print('studkit.server' in sys.modules, 'numpy' in sys.modules)"
        )
        done = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=True
        )
        self.assertEqual(
            done.stdout.splitlines(),
            ["['studkit', 'studkit.geometry']", "False False"],
        )


class UseTests(unittest.TestCase):
    def test_guide_examples_run(self):
        export, in_python, pack = code_blocks("python")
        with folder() as root:
            Path("yard.stud").write_text("building Yard {\n bench\n}\n", "utf-8")
            exec(export, {})
            files = {p.name for p in (root / "build/Yard").iterdir()}
            self.assertEqual(files, {"Yard.glb", "Shapes.json", "Palette.png"})
            names = {}
            exec(in_python, names)
            self.assertEqual(names["glb"][:4], b"glTF")
            Path("pack.py").write_text(pack, "utf-8")
            for detail, count in (("low", 12), ("high", 36)):
                part = {"model": "crate", "params": {"color": "rope"}}
                spec = {"name": "Crates", "detail": detail, "parts": [part]}
                result = studkit.build(spec, "pack.py")
                shapes = json.loads(studkit.artifacts(result)["Shapes.json"])
                layers = shapes["models"]["Crates"]
                self.assertEqual(sum(len(t) for _, t in layers), count)

    def test_paths_and_results(self):
        source = Path("tests/reference/family.stud")
        for path in (source, str(source), str(source.with_suffix(".json"))):
            recipe = studkit.load_recipe(path)
            self.assertIsInstance(recipe, dict)
            result = studkit.build(recipe, variant="Copper")
            self.assertEqual(studkit.load_recipe(path), recipe, "recipe was changed")
            files = studkit.artifacts(result)
            self.assertEqual(files["Copper.glb"], studkit.model_glb(result))
            self.assertTrue(all(type(data) is bytes for data in files.values()))

    def test_results_can_be_used_again(self):
        result = studkit.build(SCENE)
        first = studkit.artifacts(result)
        script = studkit.studio_script(result)
        self.assertEqual(script.encode("utf-8"), first["Room.studio.luau"])
        trimmed = studkit.artifacts(result, trim_hidden=True)
        self.assertEqual(
            trimmed["Room.glb"], studkit.model_glb(result, trim_hidden=True)
        )
        self.assertNotEqual(trimmed["Room.glb"], first["Room.glb"])
        self.assertEqual(studkit.artifacts(result), first)

    def test_refused_recipes_raise_value_error(self):
        wrong = (None, 5, [], "x", True, float("nan"), {"a": 1}, [1])
        part = {"model": "chair", "at": [0, 0, 0], "rotate": 0, "scale": 1}
        scene = {"name": "Room", "parts": [part], "let": {}, "require": {}}
        single = {"model": "hall", "params": {"bays": 3}, "palette": {}, "budget": 5000}
        recipes = [*wrong, {"model": "hal"}, {"model": "hall", "params": {"bays": 4}}]
        for base in (scene, single):
            recipes += [{**base, key: value} for key in base for value in wrong]
        recipes += [
            {**scene, "parts": [{**part, key: value}]}
            for key in part
            for value in wrong
        ]
        refused = 0
        for recipe in recipes:
            try:
                studkit.build(recipe)
            except ValueError as error:
                self.assertTrue(str(error))
                refused += 1
        self.assertGreater(refused, 80)
        with self.assertRaises(ValueError):
            studkit.studio_script(studkit.build({"model": "bench"}))
        with self.assertRaises(OSError):
            studkit.load_recipe("missing.stud")


class PackTests(unittest.TestCase):
    def build(self, pack, recipe):
        with tempfile.TemporaryDirectory() as path:
            file = Path(path) / "pack.py"
            file.write_text(textwrap.dedent(pack), encoding="utf-8")
            return studkit.build(recipe, file)

    def triangles(self, pack, recipe):
        files = studkit.artifacts(self.build(pack, recipe))
        ((_, layers),) = json.loads(files["Shapes.json"])["models"].items()
        return sum(len(triangles) for _, triangles in layers)

    def test_arguments(self):
        pack = (
            "def cube(b, detail, count, *, size=2):\n"
            "    assert type(detail) is int\n"
            "    for i in range(count + detail):\n"
            "        b.box('slate', (i * 9, size / 2, 0), (size, size, size))\n"
            "    return 'ignored'\n"
            "MODELS = {'cube': cube}\n"
        )
        for index, detail in enumerate(("low", "high", "max")):
            spec = dict(model="cube", detail=detail, params=dict(count=2, size=1))
            self.assertEqual(self.triangles(pack, spec), 12 * (2 + index))
        for params in ({}, {"count": 2, "sise": 1}):
            with self.assertRaisesRegex(ValueError, "count|sise"):
                self.build(pack, dict(model="cube", params=params))

    def test_replaced_model_and_colors(self):
        pack = CUBE.replace("slate", "rope") + (
            "MODELS = {'hall': cube}\nCOLORS = {'rope': 'b89b6a', 'slate': '010203'}\n"
        )
        result = self.build(pack, {"model": "hall"})
        colors = json.loads(studkit.artifacts(result)["Shapes.json"])["colors"]
        self.assertIn([0xB8, 0x9B, 0x6A], colors)
        self.assertIn([1, 2, 3], colors)
        self.assertEqual(len(COLORS), 15)
        two = pack.replace("'slate': '010203'", "'straw': '010203'")
        with self.assertRaisesRegex(ValueError, "16 palette entries"):
            self.build(two, {"model": "hall"})

    def test_models_are_required(self):
        with self.assertRaisesRegex(ValueError, "no MODELS"):
            self.build(CUBE, {"model": "cube"})

    def test_errors_of_the_pack(self):
        for fault, error in (
            ("1 / 0", ZeroDivisionError),
            ("raise RuntimeError('mine')", RuntimeError),
            ("{}['key']", ValueError),
            ("len(5)", ValueError),
        ):
            pack = f"def cube(b, detail):\n    {fault}\nMODELS = {{'cube': cube}}\n"
            with self.subTest(fault), self.assertRaises(error):
                self.build(pack, {"model": "cube"})


class DrawingTests(unittest.TestCase):
    def draw(self, method, *arguments, material="slate", **options):
        """Return the triangles of one piece after checking that it is closed."""
        b = studkit.Build("piece", GLOW)
        self.assertIsNone(getattr(b, method)(material, *arguments, **options))
        glows = material in GLOW
        self.assertEqual([bool(faces) for _, faces, _ in b.groups], [not glows, glows])
        points, faces, paint = b.groups[glows]
        # The export turns closed pieces outward in this step.
        return points, [t[:3] for t in triangulate(points, faces, paint)]

    def volume(self, points, faces):
        total = 0
        for face in faces:
            a, b, c = (points[i] for i in face)
            total += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                + a[1] * (b[2] * c[0] - b[0] * c[2])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            ) / 6
        return total

    def extent(self, points):
        return [
            [round(fn(p[axis] for p in points), 3) for axis in range(3)]
            for fn in (min, max)
        ]

    def test_methods(self):
        root = math.sqrt(0.5)
        square = [(0, 0), (4, 0), (4, 2), (0, 2)]
        corners = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
        faces = [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)]
        for method, arguments, options, low, high, volume in (
            ("box", ((1, 2, 3), (2, 4, 6)), {}, (0, 0, 0), (2, 4, 6), 48),
            ("poly", (square, 5, 2), {}, (0, 0, 4), (4, 2, 6), 16),
            ("rod", ((0, 0, 3), (10, 0, 3), 2, 4), {}, (0, -1, 1), (10, 1, 5), 80),
            ("beam", ((0, 0, 3), (10, 0, 3), 2, 4), {}, (0, -1, 1), (10, 1, 5), 80),
            (
                *("arc", ((0, 5, 0), 2, 1, 1), dict(n=4)),
                *((-2, 3, -0.5), (2, 7, 0.5), 6),
            ),
            (
                *("lathe", ((0, 1, 0), [(0, 1), (3, 1)]), dict(n=4, angle=math.pi / 4)),
                *((-root, 1, -root), (root, 4, root), 6),
            ),
            (
                *("lathe", ((0, 0, 0), [(0, 1), (1, 1)]), dict(n=4, depth=2)),
                *((-1, 0, -2), (1, 1, 2), 4),
            ),
            ("add", (corners, faces), {}, (0, 0, 0), (1, 1, 1), 1 / 6),
        ):
            with self.subTest(method=method, options=options):
                points, polygons = self.draw(method, *arguments, **options)
                for found, expected in zip(self.extent(points), (low, high)):
                    self.assertEqual(found, [round(v, 3) for v in expected])
                # A positive volume means that every face looks outward.
                self.assertAlmostEqual(self.volume(points, polygons), volume)

    def test_points_and_gems(self):
        points, faces = self.draw("spire", (0, 2, 0), 1, 5)
        self.assertEqual([v[1] for v in self.extent(points)], [2, 7])
        self.assertGreater(self.volume(points, faces), 0)
        points, faces = self.draw("gem", (0, 2, 0), 1, 1.5, material="amber")
        self.assertEqual([v[1] for v in self.extent(points)], [0.5, 3.5])
        self.assertGreater(self.volume(points, faces), 0)

    def test_guide_lists_every_method(self):
        found = dict(re.findall(r"^\| `b\.(\w+)\(material, (.*?)\)` \|", GUIDE, re.M))
        self.assertEqual({k: v.split(", ") for k, v in found.items()}, DRAWING)
        for name, arguments in DRAWING.items():
            _, _, *given = inspect.signature(
                getattr(studkit.Build, name)
            ).parameters.values()
            self.assertEqual(len(given), len(arguments), name)
            for item, text in zip(given, arguments):
                key, _, default = text.partition("=")
                if default:
                    value = math.tau if default == "tau" else int(default)
                    self.assertEqual((item.name, item.default), (key, value))
                else:
                    self.assertIs(item.default, item.empty)


if __name__ == "__main__":
    unittest.main()
