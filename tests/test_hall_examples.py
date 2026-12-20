import unittest
from pathlib import Path

from benchmarks.halls import compare
from studkit.__main__ import build, load_recipe


class HallExamples(unittest.TestCase):
    def test_components(self):
        count, _ = compare()
        self.assertTrue(0 < count <= 8000)

    def test_family(self):
        path = Path("examples/halls/market.stud")
        for name in ("Market", "Library"):
            self.assertEqual(
                build(load_recipe(path), variant=name),
                build(load_recipe(path.with_suffix(".json")), variant=name),
            )
