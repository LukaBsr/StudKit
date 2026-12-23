import importlib.util
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from studkit.geometry import Build
from studkit.native import artifacts, model_glb
from studkit.pipeline import build, load_recipe
from studkit.scene import append_copy, placements
from studkit.triangulation import triangulate
from studkit.worker import RustWorker


@unittest.skipUnless(os.getenv("STUDKIT_TEST_WORKER"), "opt-in Rust parity suite")
class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = RustWorker(os.environ["STUDKIT_TEST_WORKER"])

    @unittest.skipUnless(importlib.util.find_spec("manifold3d"), "optional solids")
    def test_solid_artifacts(self):
        from studkit.studscript import parse

        for line in (
            "solid bevel=0.15 segments=3",
            "solid op=difference tool_material=brass",
        ):
            data = build(parse(line))
            self.assertTrue(
                artifacts(data) == artifacts(data, worker=self.worker), line
            )

    def test_artifacts(self):
        for recipe, layers in (
            ("examples/arcade.stud", 1),
            ("examples/inns/wayfarer.stud", 2),
            ("examples/markets/port.stud", 2),
        ):
            data = build(load_recipe(Path(recipe)))
            a = artifacts(data)
            with patch.object(self.worker, "_run", wraps=self.worker._run) as run:
                b = artifacts(data, worker=self.worker)
            self.assertEqual(run.call_count, layers)
            self.assertEqual(a.keys(), b.keys())
            for key in a:
                self.assertTrue(a[key] == b[key], key)
            trimmed = model_glb(data, trim_hidden=True)
            same = model_glb(data, worker=self.worker, trim_hidden=True)
            self.assertTrue(trimmed == same, recipe)

    def test_placements(self):
        source = Build("example")
        points = [(1, 2, -3), (4, 5, 6)]
        source.groups[0][0].extend(points)
        for pattern in ({"mirror": "x"}, {"mirror": "z"}, {"radial": 4}):
            for item in placements(dict(pattern, at=[1, 2, 3], rotate=25, scale=0.5)):
                target = Build("copy")
                append_copy(target, source, item)
                self.assertEqual(
                    target.groups[0][0], self.worker.transform(points, item)
                )

    def test_concave(self):
        points = [(0, 0, 0), (3, 0, 0), (3, 3, 1), (2, 1, 0), (0, 3, 0)]
        args = (points, [(0, 1, 2, 3, 4)], ["brass"])
        result = self.worker.triangulate(*args)
        expected = triangulate(*args)
        self.assertEqual(len(result), len(expected))
        for a, b in zip(result, expected):
            self.assertEqual(a[:4], b[:4])
            for x, y in zip(a[4], b[4]):
                self.assertAlmostEqual(x, y, places=14)

    def test_rejections(self):
        points = [(0, 0, 0), (1, 0, 0), (2, 0, 0)]
        for face in [(0, 1, 2), (0, 1, 1), (0, 1, 5), (0, True, 2)]:
            errors = []
            for fn in (triangulate, self.worker.triangulate):
                with self.assertRaises(ValueError) as error:
                    fn(points, [face], ["a"])
                errors.append(str(error.exception))
            self.assertEqual(*errors)
