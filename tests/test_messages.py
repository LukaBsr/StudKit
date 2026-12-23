import json
import tempfile
import unittest
from pathlib import Path

from studkit.families import select
from studkit.pipeline import build, load_recipe
from studkit.studscript import parse


def scene(*parts, **fields):
    return {"name": "Test", "parts": list(parts), **fields}


class RecipeMessages(unittest.TestCase):
    def check(self, cases, action=build):
        for source, message in cases:
            with self.subTest(source=source):
                with self.assertRaises(ValueError) as caught:
                    action(source)
                self.assertIn(message, str(caught.exception))
                self.assertTrue(str(caught.exception).startswith(message[:6]))

    def test_single_models(self):
        self.check(
            [
                ([], "expected a recipe object, got []"),
                (None, "expected a recipe object, got None"),
                ({}, "expected a model or parts"),
                ({"model": 3}, "model must be a string, got 3"),
                ({"model": "archs"}, "Unknown model 'archs'; did you mean 'arch'?"),
                ({"model": "xyz"}, "Unknown model 'xyz'; expected adobe, arcade, "),
                ({"modle": "arch"}, "Unknown recipe field 'modle'; did you mean 'mo"),
                ({"name": "A", "part": []}, "Unknown recipe field 'part'; did you"),
                ({"model": "arch", "detail": "ultra"}, "Unknown detail 'ultra'; exp"),
                ({"model": "arch", "detail": ["low"]}, "Unknown detail ['low']; exp"),
                ({"model": "arch", "name": 5}, "Invalid model name 5"),
                ({"model": "arch", "params": [1]}, "params must be an object, got [1]"),
                ({"model": "arch", "params": None}, "params must be an object, got No"),
                ({"model": "arch", "palette": []}, "palette must be an object"),
                (
                    {"model": "arch", "palette": {"slate": 5}},
                    "Expected RGB hex for 'slate', got 5",
                ),
                (
                    {"model": "shop", "params": {"interior": "retail"}},
                    "shop takes an interior only as part of a scene",
                ),
            ]
        )

    def test_parameters(self):
        self.check(
            [
                (
                    {"model": "arcade", "params": {"bay": 3}},
                    "arcade has no parameter 'bay'; did you mean 'bays'?",
                ),
                (
                    {"model": "road", "params": {"color": 3}},
                    "road has no parameter 'color'; expected width, length",
                ),
                ({"model": "arch", "params": {"b": 1}}, "arch takes no parameters"),
                (
                    {"model": "solid", "params": {"tool_width": 1}},
                    "solid has no parameter 'tool_width'; did you mean 'tool_w'?",
                ),
                (
                    {"model": "bed", "params": {"accent": []}},
                    "expected a palette key, got []",
                ),
                ({"model": "hall", "params": {"pane": []}}, "pane must be a luminous"),
            ]
        )

    def test_scenes(self):
        self.check(
            [
                ({"parts": [{"model": "arch"}]}, "a scene needs a name"),
                (scene({}), "part 1: expected a model or parts"),
                (
                    scene({"model": "arch"}, {"model": "arcde"}),
                    "part 2: Unknown model 'arcde'; did you mean 'arcade'?",
                ),
                (
                    scene({"parts": [{"model": "arcde"}]}),
                    "part 1: part 1: Unknown model 'arcde'",
                ),
                (
                    scene({"model": "arch", "scal": 2}),
                    "part 1: Unknown part field 'scal'; did you mean 'scale'?",
                ),
                (
                    scene({"model": "arch", "detail": "ultra"}),
                    "part 1: Unknown detail 'ultra'",
                ),
                (
                    scene({"model": "arch", "params": 3}),
                    "part 1: params must be an object, got 3",
                ),
                (
                    scene({"model": "arcade", "params": {"bay": 3}}),
                    "part 1: arcade has no parameter 'bay'; did you mean 'bays'?",
                ),
                (
                    scene({"model": "market", "params": {"shops": 1}}),
                    "part 1: market has no parameter 'shops'; did you mean 'shop'?",
                ),
                (
                    scene({"model": "inn", "params": {"interior": "tavern", "sed": 1}}),
                    "part 1: inn has no parameter 'sed'; did you mean 'seed'?",
                ),
                (
                    scene({"model": "shop", "params": {"interior": "tavern"}}),
                    "part 1: interior of shop must be retail",
                ),
                (
                    scene({"model": "arch"}, require={"triangle": 5}),
                    "Unknown mesh constraint 'triangle'; did you mean 'triangles'?",
                ),
                (scene({"model": "arch"}, budget=5), "Unknown recipe field 'budget'"),
            ]
        )

    def test_families(self):
        base = scene({"model": "arch"})
        self.check(
            [
                ([], "expected a building object, got []"),
                ({**base, "plaette": {}}, "Unknown building field 'plaette'; did you"),
                ({**base, "name": 5}, "invalid building name 5"),
            ],
            lambda base: select({"base": base, "variants": []}),
        )

    def test_studscript(self):
        self.check(
            [
                ("arch hgh", "line 1: invalid argument 'hgh'; did you mean 'high'?"),
                ("arch 3", "line 1: expected key=value, got '3'"),
                ("arch a=1 a=2", "line 1: duplicate parameter 'a'"),
                ("arch\nbudgt 5", "line 2: invalid directive 'budgt'; did you mean"),
                ("arch\nbudget 0", "line 2: invalid value for budget"),
                (
                    "district A {\n shp 2\n}",
                    "line 2: invalid district directive 'shp'; did you mean 'shop'?",
                ),
                (
                    "scene A {\n detail ultra\n}",
                    "line 2: invalid scene detail 'ultra'; expected low, high, max",
                ),
                ("scene A {\n arch", "line 2: missing closing brace"),
            ],
            parse,
        )

    def test_same_message_from_both_formats(self):
        messages = set()
        with tempfile.TemporaryDirectory() as folder:
            for name, source in (
                ("a.stud", "arcade bay=3"),
                ("a.json", json.dumps({"model": "arcade", "params": {"bay": 3}})),
            ):
                path = Path(folder) / name
                path.write_text(source, encoding="utf-8")
                with self.assertRaises(ValueError) as caught:
                    build(load_recipe(path))
                messages.add(str(caught.exception))
        self.assertEqual(len(messages), 1)

    def test_generator_faults_are_not_blamed_on_the_recipe(self):
        with tempfile.TemporaryDirectory() as folder:
            pack = Path(folder) / "pack.py"
            pack.write_text(
                "def broken(b, detail, size=1):\n    return None + size\n"
                "def picky(b, detail, size):\n    b.box('slate', (0, 0, 0), size)\n"
                "MODELS = {'broken': broken, 'picky': picky}\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "^broken failed with TypeError"):
                build({"model": "broken"}, pack)
            with self.assertRaisesRegex(
                ValueError, "^part 1: broken failed with TypeError"
            ):
                build(scene({"model": "broken"}), pack)
            with self.assertRaisesRegex(ValueError, "^picky needs size$"):
                build({"model": "picky"}, pack)
            with self.assertRaisesRegex(ValueError, "'sise'; did you mean 'size'"):
                build({"model": "picky", "params": {"sise": 2}}, pack)


if __name__ == "__main__":
    unittest.main()
