"""Recipes that every 1.x version must accept with the same names.

The policy is in docs/compatibility.md. Run `python -m tests.test_reference --record`
to add what is missing. It never changes an entry that exists. Before version 1.0.0,
`--reset` writes all of them again.
"""

import argparse
import hashlib
import importlib.util
import itertools
import json
import re
import struct
import unittest
from pathlib import Path

from studkit import blocks
from studkit.constraints import _LIMITS as REQUIRED_LIMITS
from studkit.families import select
from studkit.glb import glow_label
from studkit.interior import INTERIORS
from studkit.native import model_glb
from studkit.parameters import DETAILS, LUMINOUS, accepted, signature
from studkit.pipeline import build, load_recipe
from studkit.registry import (
    BUDGETS,
    COLORS,
    DEFAULT_BUDGET,
    EXPANSIONS,
    GLOW,
    generators,
)

FOLDER = Path(__file__).with_name("reference")
RECIPES = FOLDER / "recipes.json"
MODELS = FOLDER / "models.json"
HAS_SOLIDS = importlib.util.find_spec("manifold3d") is not None
NO_BUDGET = {"triangles": 10**6}
SEEDS = (0, 1, 7, 2**32 - 1)
# Values for parameters without declared limits, and parameters that need another one.
EXTRA = {
    "arcade": [{"bays": n} for n in range(1, 6)],
    "market": [
        *({trade: n} for trade in ("inn", "forge", "shop", "tower") for n in (1, 8)),
        *(dict(inn=2, forge=1, shop=3, tower=2, seed=seed) for seed in SEEDS),
    ],
    "solid": [{"w": 5}, {"h": 0.5}, {"d": 9}, {"x": 1, "y": 2, "z": -3}]
    + [{"bevel": 0.3, "segments": n} for n in (1, 2, 4)],
    "inn": [
        dict(interior="tavern", bedrooms=n, seed=seed)
        for n in (1, 2, 3)
        for seed in SEEDS
    ],
    **{
        trade: [dict(interior=INTERIORS[trade][0], seed=seed) for seed in SEEDS]
        for trade in ("shop", "forge", "tower")
    },
}
CONTEXT = {"adobe": {"storeys": 3, "width": 26}, "market": {"shop": 1}}


def allowance(count):
    """Return the highest triangle count that version 1 may reach."""
    return count + count // 10


def regression(before, after):
    """Explain how a result breaks the policy, or return None."""
    if before["names"] != after["names"]:
        return f"names changed from {before['names']} to {after['names']}"
    if after["triangles"] > allowance(before["triangles"]):
        return f"{before['triangles']} triangles grew to {after['triangles']}"
    return None


def glb_names(data):
    """Read the sorted node and mesh names from the exported file."""
    glb = model_glb(data)
    length = struct.unpack_from("<I", glb, 12)[0]
    asset = json.loads(glb[20 : 20 + length])
    return {
        kind: sorted(item["name"] for item in asset[kind])
        for kind in ("nodes", "meshes")
    }


def scene_names(data):
    """Work out the same names without writing a file, for many small cases."""
    suffixes = []
    for mesh in data["scene"]["meshes"]:
        (_, stone, _), (_, _, glow) = mesh["groups"]
        colors = sorted(set(glow))
        labels = [glow_label(key) if len(colors) > 1 else "" for key in colors]
        suffixes.append(["Stone"] * bool(stone) + [label + "Glow" for label in labels])
    nodes = []
    for item in data["scene"]["instances"]:
        nodes += [item["name"]]
        nodes += [item["name"] + suffix for suffix in suffixes[item["mesh"]]]
    meshes = [
        mesh["name"] + suffix
        for mesh, ends in zip(data["scene"]["meshes"], suffixes)
        for suffix in ends
    ]
    return dict(nodes=sorted(nodes), meshes=sorted(meshes))


def digest(names):
    return hashlib.sha256(json.dumps(names, sort_keys=True).encode()).hexdigest()[:12]


def parameters(model):
    """Return the public parameters of a model, with their values to try."""
    fn = {**generators(), **EXPANSIONS}[model]
    limits = getattr(fn, "limits", {})
    result = {}
    for name, item in accepted(signature(fn), 0 if model in EXPANSIONS else 2).items():
        allowed = limits.get(name)
        if isinstance(allowed, range):
            ends = [allowed.start, allowed.stop - 1]
            values = ends if len(allowed) > 12 else list(allowed)
        elif isinstance(allowed, (tuple, list)):
            values = list(allowed)
        elif isinstance(allowed, str):
            values = sorted(GLOW) if allowed == LUMINOUS else list(COLORS)
        else:
            values = [False, True] if isinstance(item.default, bool) else []
        result[name] = (item.default, values, isinstance(allowed, str))
    return result


def cases(model):
    """Yield one case for each accepted value, next to the defaults."""
    found = parameters(model)
    context = CONTEXT.get(model, {})
    changes = [{}, *({n: v} for n, (_, values, _) in found.items() for v in values)]
    for change in changes:
        if model == "solid" and any(name.startswith("tool") for name in change):
            continue  # These need an operation, which a recipe covers.
        if model == "solid" and change.get("op"):
            continue
        needed = model == "market" or change.get("storeys") == context.get("storeys", 0)
        yield {**(context if needed else {}), **change}
    yield from EXTRA.get(model, ())


def measure(model, params, detail):
    part = dict(model=model, params=params)
    spec = dict(name="Case", detail=detail, parts=[part], require=NO_BUDGET)
    data = build(spec)
    return data["triangles"], digest(scene_names(data))


def measured(model, params):
    """Return the triangle counts and name digests of the three detail levels."""
    counts, names = zip(*(measure(model, params, detail) for detail in DETAILS))
    return dict(
        params=params,
        triangles=list(counts),
        names=[names[0]] if len(set(names)) == 1 else list(names),
    )


def heaviest(model):
    """Find the three largest combinations that still fit the default budget."""
    found = {
        name: values if len(values) < 4 else [values[0], values[-1]]
        for name, (_, values, color) in parameters(model).items()
        if values
        and not color
        and name not in ("accent", "wall", "theme", "seed", "op")
    }
    budget = BUDGETS.get(model, DEFAULT_BUDGET)
    result = []
    for combination in itertools.product(*found.values()):
        params = dict(zip(found, combination))
        for detail in DETAILS:
            try:
                count, _ = measure(model, params, detail)
            except ValueError:
                continue
            if count <= budget:
                result.append((count, detail, params))
    result.sort(key=lambda item: (-item[0], item[1], str(item[2])))
    return [dict(params=p, detail=d, triangles=n) for n, d, p in result[:3]]


def supports_collisions(model):
    params = {"shop": 1} if model == "market" else {}
    part = dict(model=model, params=params)
    spec = dict(name="Case", detail="low", parts=[part], require=NO_BUDGET)
    try:
        return bool(build({**spec, "collisions": "automatic"}).get("collisions"))
    except ValueError:
        return False


def read_models():
    return json.loads(MODELS.read_text(encoding="utf-8"))


def read_recipes():
    return json.loads(RECIPES.read_text(encoding="utf-8"))


def members():
    """Yield each reference recipe, once per member of a family."""
    for path in sorted(FOLDER.glob("*.stud")):
        spec = load_recipe(path)
        names = [None]
        if "variants" in spec:
            names += [child["name"] for child in spec["variants"]]
        for variant in names:
            yield path, variant, path.stem + (f":{variant}" if variant else "")


def needs_solids(path):
    return " op=" in path.read_text(encoding="utf-8")


class RecipeTests(unittest.TestCase):
    def test_recipes(self):
        expected = read_recipes()
        seen = set()
        for path, variant, key in members():
            seen.add(key)
            if needs_solids(path) and not HAS_SOLIDS:
                continue
            for source in (path, path.with_suffix(".json")):
                with self.subTest(key=key, source=source.suffix):
                    data = build(load_recipe(source), variant=variant)
                    after = dict(names=glb_names(data), triangles=data["triangles"])
                    self.assertIsNone(regression(expected[key], after))
        self.assertEqual(seen, set(expected), "record the new recipes")

    def test_both_formats_say_the_same(self):
        for path in FOLDER.glob("*.stud"):
            twin = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
            with self.subTest(path.name):
                self.assertEqual(load_recipe(path), twin)

    def test_every_directive_has_a_recipe(self):
        text = "\n".join(p.read_text(encoding="utf-8") for p in FOLDER.glob("*.stud"))
        inn = ("interior", "bedrooms", "furniture", "seed", "stairs")
        lines = {*blocks.SHARED, *blocks.DISTRICT, *inn, "name", "budget", "variant"}
        for word in lines | {"building", "scene", "district"}:
            self.assertRegex(text, rf"(?m)^\s*{word}\b", word)
        words = {*blocks.WIDTH, "repeat", "radial", "mirror", "group", "step", *DETAILS}
        for word in words | {"extends"}:
            self.assertRegex(text, rf"\b{word}\b", word)
        for limit in (*REQUIRED_LIMITS, "symmetry", "no_degenerate_faces"):
            self.assertIn(f"require {limit}", text)
        for key in COLORS:
            self.assertRegex(text, rf"palette .*\b{key}=[0-9a-f]{{6}}", key)

    def test_names_match_the_file(self):
        """The fast names used for the models equal those of the GLB."""
        for path, variant, key in members():
            spec = select(load_recipe(path), variant)
            if "parts" in spec and (HAS_SOLIDS or not needs_solids(path)):
                data = build(spec)
                self.assertEqual(scene_names(data), glb_names(data), key)


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expected = read_models()

    def test_accepted_values(self):
        for model, entry in self.expected["models"].items():
            budget = BUDGETS.get(model, DEFAULT_BUDGET)
            for case in entry["cases"]:
                params, old, names = case["params"], case["triangles"], case["names"]
                for i, detail in enumerate(DETAILS):
                    with self.subTest(model=model, params=params, detail=detail):
                        count, found = measure(model, params, detail)
                        before = dict(triangles=old[i], names=names[i % len(names)])
                        after = dict(triangles=count, names=found)
                        self.assertIsNone(regression(before, after))
                        if old[i] <= entry["budget"]:
                            self.assertLessEqual(count, budget, "default budget")

    def test_heaviest_combinations_fit_the_default_budget(self):
        for model, entry in self.expected["models"].items():
            budget = BUDGETS.get(model, DEFAULT_BUDGET)
            for case in entry["heaviest"]:
                with self.subTest(model=model, case=case):
                    count, _ = measure(model, case["params"], case["detail"])
                    self.assertLessEqual(count, budget)

    def test_defaults(self):
        for model, entry in self.expected["models"].items():
            found = {name: item[0] for name, item in parameters(model).items()}
            for name, value in entry["defaults"].items():
                self.assertIn(name, found, model)
                self.assertEqual((type(found[name]), found[name]), (type(value), value))

    def test_collisions_stay_available(self):
        for model, entry in self.expected["models"].items():
            if entry["collisions"]:
                self.assertTrue(supports_collisions(model), model)

    def test_shared_names(self):
        self.assertEqual(self.expected["details"], DETAILS)
        self.assertLessEqual(set(self.expected["palette"]), set(COLORS))
        self.assertLessEqual(set(self.expected["glow"]), GLOW)

    def test_new_features_are_recorded(self):
        """A new model, parameter or value needs an entry before its release."""
        self.assertEqual(set(self.expected["palette"]), set(COLORS))
        self.assertEqual(set(self.expected["glow"]), GLOW)
        models = {**generators(), **EXPANSIONS}
        self.assertEqual(set(self.expected["models"]), set(models))
        for model in models:
            entry = self.expected["models"][model]
            self.assertEqual(set(entry["defaults"]), set(parameters(model)), model)
            known = [case["params"] for case in entry["cases"]]
            for params in cases(model):
                self.assertIn(params, known, model)


class RuleTests(unittest.TestCase):
    def test_growth(self):
        before = dict(names=["Hall_1"], triangles=1000)
        for count, allowed in ((900, True), (1000, True), (1100, True), (1101, False)):
            after = dict(before, triangles=count)
            self.assertEqual(regression(before, after) is None, allowed, count)
        self.assertEqual(allowance(12), 13)

    def test_names(self):
        before = dict(names=dict(nodes=["Hall_1Glow"]), triangles=1)
        for nodes in (["Hall_1AmberGlow"], [], ["Hall_1Glow", "Hall_1Stone"]):
            after = dict(before, names=dict(nodes=nodes))
            self.assertIn("names changed", regression(before, after))


def line(value):
    return json.dumps(value, separators=(", ", ": "))


def write_models(data):
    """Write one case per line, so that a change is easy to read."""
    rows = []
    for model, entry in sorted(data["models"].items()):
        parts = [f"   {line(k)}: {line(entry[k])}" for k in ("budget", "collisions")]
        parts.append(f"   {line('defaults')}: {line(entry['defaults'])}")
        for key in ("cases", "heaviest"):
            items = ",\n".join(f"    {line(item)}" for item in entry[key])
            parts.append(
                f"   {line(key)}: [\n{items}\n   ]" if items else f'   "{key}": []'
            )
        rows.append(f"  {line(model)}: {{\n" + ",\n".join(parts) + "\n  }")
    head = "".join(
        f" {line(k)}: {line(data[k])},\n" for k in ("details", "palette", "glow")
    )
    text = "{\n" + head + ' "models": {\n' + ",\n".join(rows) + "\n }\n}\n"
    assert json.loads(text) == data
    MODELS.write_text(text, encoding="utf-8", newline="\n")


def record(reset=False):
    version = re.search(
        r'^version = "(\d+)', Path("pyproject.toml").read_text("utf-8"), re.M
    )[1]
    if reset and int(version):
        raise SystemExit("References are frozen in version 1. Add new ones instead.")
    recipes = read_recipes() if RECIPES.exists() and not reset else {}
    for path, variant, key in members():
        if key not in recipes:
            text = line(load_recipe(path)) + "\n"
            path.with_suffix(".json").write_text(text, encoding="utf-8", newline="\n")
            data = build(load_recipe(path), variant=variant)
            recipes[key] = dict(triangles=data["triangles"], names=glb_names(data))
            print("added recipe", key)
    text = ",\n".join(f" {line(k)}: {line(recipes[k])}" for k in sorted(recipes))
    RECIPES.write_text("{\n" + text + "\n}\n", encoding="utf-8", newline="\n")

    data = read_models() if MODELS.exists() and not reset else dict(models={})
    for key, now in (("details", DETAILS), ("palette", [*COLORS]), ("glow", GLOW)):
        known = data.get(key, [])
        data[key] = known + [item for item in sorted(now, key=str) if item not in known]
    data["details"] = DETAILS
    for model in sorted({**generators(), **EXPANSIONS}):
        new = model not in data["models"]
        entry = data["models"].setdefault(
            model,
            dict(budget=BUDGETS.get(model, DEFAULT_BUDGET), defaults={}, cases=[]),
        )
        for name, item in parameters(model).items():
            entry["defaults"].setdefault(name, item[0])
        known = [case["params"] for case in entry["cases"]]
        for params in cases(model):
            if params not in known:
                known.append(params)
                entry["cases"].append(measured(model, params))
                print("added", model, params)
        if new:
            entry["collisions"] = supports_collisions(model)
            entry["heaviest"] = heaviest(model)
    write_models(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="add missing entries")
    parser.add_argument("--reset", action="store_true", help="write every entry again")
    options = parser.parse_args()
    if not options.record and not options.reset:
        parser.error("choose --record or --reset")
    record(options.reset)
