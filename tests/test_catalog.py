import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studkit.__main__ import main
from studkit.catalog import catalog
from studkit.interior import INTERIORS, tavern
from studkit.parameters import DETAILS, accepted, signature, within
from studkit.pipeline import build, sources
from studkit.registry import EXPANSIONS, generators

PACK = '''
def plate(b, detail, size, paint="teal", **more):
    """A flat plate.

    Hidden notes."""
    b.box(paint, (0, 0, 0), (size, 1, 1))

MODELS = {"plate": plate, "plain": lambda b, d: b.box("gold", (0, 0, 0), (1, 1, 1))}
COLORS = {"teal": "008080"}
'''


def text(model=None, pack=None):
    return catalog(*sources(pack), model)


class CatalogTests(unittest.TestCase):
    def test_lists_every_model_once_with_a_description(self):
        lines = text().splitlines()
        names = [line.split(":")[0] for line in lines]
        self.assertEqual(names, sorted({**generators(), **EXPANSIONS}))
        self.assertTrue(all(": " in line for line in lines))
        self.assertEqual(text(), text())

    def test_parameters_follow_the_signatures(self):
        for model, fn in {**generators(), **EXPANSIONS}.items():
            with self.subTest(model=model):
                body = text(model).split("\nWith interior")[0]
                shown = [
                    line.strip().split("=")[0]
                    for line in body.splitlines()
                    if line.startswith("  ") and line != "  no parameters"
                ]
                lead = 0 if model in EXPANSIONS else 2
                self.assertEqual(shown, list(accepted(signature(fn), lead)))
                self.assertLessEqual(getattr(fn, "limits", {}).keys(), set(shown))

    def test_shows_defaults_limits_and_interiors(self):
        hall = text("hall")
        self.assertIn("  depth=16 (in 12..32)\n", hall)
        self.assertIn("  floors=1 (an integer in 1..3)\n", hall)
        self.assertIn("  spire=false\n", hall)
        self.assertIn("Luminous palette keys: amber, ember, frost", hall)
        self.assertIn("  tool_d=3\n", text("solid"))
        self.assertIn("inn: Two stories", text("inn"))
        self.assertIn("With interior=tavern in a scene, instead:\n", text("inn"))
        self.assertIn("  bedrooms=3 (an integer in 1..3)\n", text("inn"))
        shop = text("shop").split("With interior=retail in a scene, also:\n")[1]
        self.assertEqual(shop.count("="), 1)
        self.assertIn("seed=0", shop)
        self.assertEqual(text("block").splitlines()[1:], ["  no parameters"])

    def test_declared_limits_are_the_enforced_ones(self):
        def attempt(model, name, value):
            params = {name: value}
            if model == "market":
                params["shop"] = 1
            if name == "storeys":
                params["width"] = 20
            if model == "tavern":
                part = dict(model="inn", params={"interior": "tavern", **params})
            else:
                part = dict(model=model, params=params)
            scene = {"name": "Test", "detail": "low", "parts": [part]}
            build({**scene, "require": {"triangles": 10**6}})

        models = {**generators(), **EXPANSIONS, "tavern": tavern}
        for model, fn in models.items():
            for name, allowed in getattr(fn, "limits", {}).items():
                if isinstance(allowed, str):
                    good, bad = ["amber"], ["missing"]
                elif isinstance(allowed, range):
                    good = [allowed.start, allowed.stop - 1]
                    bad = [allowed.start - 1, allowed.stop, float(allowed.start)]
                elif isinstance(allowed, tuple):
                    good = list(allowed)
                    bad = [allowed[0] - 0.01, allowed[1] + 0.01, "4", True]
                else:
                    good, bad = list(allowed), ["missing", 4, []]
                if name in ("op", "tool_material", "interior"):
                    # These need a second parameter or the solids extra.
                    good = []
                for value in good:
                    with self.subTest(model=model, name=name, good=value):
                        attempt(model, name, value)
                for value in bad:
                    with (
                        self.subTest(model=model, name=name, bad=value),
                        self.assertRaises(ValueError),
                    ):
                        attempt(model, name, value)

    def test_limits_name_the_range(self):
        with self.assertRaisesRegex(ValueError, r"^bedrooms must be an integer in 1"):
            within(tavern, bedrooms=9)

    def test_interiors_build_from_the_listed_names(self):
        for model, (style, _) in INTERIORS.items():
            self.assertIn(f"interior={style}", text(model))
            part = dict(model=model, params=dict(interior=style, seed=3))
            limit = {"triangles": 40000}
            build({"name": "Test", "parts": [part], "require": limit})

    def test_trusted_pack(self):
        with tempfile.TemporaryDirectory() as folder:
            pack = Path(folder) / "pack.py"
            pack.write_text(PACK, encoding="utf-8")
            self.assertIn("\nplain\nplate: A flat plate.\n", text(None, pack))
            self.assertEqual(
                text("plate", pack).splitlines()[1:],
                ["  size (required)", "  paint=teal", "  other named arguments"],
            )
            self.assertTrue(text("bed", pack).endswith(", teal"))
            pack.write_text("OTHER = 1", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "MODELS"):
                sources(pack)

    def test_pack_model_keeps_its_own_interior(self):
        body = (
            "    size = {'small': 2, 'large': 4}[interior]\n"
            "    b.box('slate', (0, size / 2, 0), (size, size, size))\n"
        )
        named = "def room(b, detail, interior='small'):\n" + body
        loose = (
            "def room(b, detail, **options):\n"
            "    interior = options.get('interior', 'small')\n" + body
        )
        with tempfile.TemporaryDirectory() as folder:
            pack = Path(folder) / "pack.py"
            for source, line in (
                (named, "  interior=small"),
                (loose, "  other named arguments"),
            ):
                pack.write_text(
                    source + "MODELS = {'shop': room, 'room': room}", encoding="utf-8"
                )
                for model in ("shop", "room"):
                    with self.subTest(model=model, line=line):
                        listed = text(model, pack).splitlines()
                        self.assertEqual(listed[1], line)
                        # A scene still furnishes the trade around the pack model.
                        self.assertEqual(
                            "With interior=retail in a scene, " in "\n".join(listed),
                            model == "shop",
                        )
                        spec = {"model": model, "params": {"interior": "large"}}
                        points = build(spec, pack)["groups"][0][0]
                        self.assertEqual(max(y for _, y, _ in points), 4)
                part = {"model": "shop", "params": {"interior": "retail"}}
                if source == loose:
                    data = build({"name": "Test", "parts": [part]}, pack)
                    self.assertEqual(data["report"]["instances"], 3)

    def test_details_are_shared(self):
        self.assertEqual(DETAILS, ["low", "high", "max"])


class CommandTests(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with (
            patch.object(sys, "argv", ["studkit", *args]),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            try:
                main()
            except SystemExit as exit:
                code = exit.code
        return code, out.getvalue(), err.getvalue()

    def test_models_flag(self):
        self.assertEqual(self.run_main("--models"), (0, text() + "\n", ""))
        self.assertEqual(
            self.run_main("--models", "hall"), (0, text("hall") + "\n", "")
        )
        code, out, err = self.run_main("--models", "hal")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("did you mean 'hall'?", err)

    def test_recipe_stays_required(self):
        for args, message in (
            ((), "the following arguments are required: recipe"),
            (("--mode", "native"), "the following arguments are required: recipe"),
            (("examples/block.json", "--models"), "does not take a recipe"),
        ):
            with self.subTest(args=args):
                code, out, err = self.run_main(*args)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(message, err)


if __name__ == "__main__":
    unittest.main()
