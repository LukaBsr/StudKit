"""Turn a recipe into painted geometry, independent of the command line."""

import json
import re
import runpy
from pathlib import Path

from .constraints import inspect_mesh
from .families import select
from .geometry import Build
from .instances import share
from .registry import BUDGETS, COLORS, DEFAULT_BUDGET, GLOW, expansion, generators
from .scene import compose
from .studscript import parse
from .variables import resolve

DETAILS = ["low", "high", "max"]


def load_recipe(path: Path):
    """Preserve v0.1 JSON handling for every suffix except .stud."""
    text = path.read_text(encoding="utf-8-sig")
    return parse(text) if path.suffix.lower() == ".stud" else json.loads(text)


def build(spec, pack=None, *, variant=None):
    """Return the named palette, geometry groups and report of one recipe."""
    spec = _resolve(spec, variant)
    name = _name(spec)
    registry, colors = _sources(pack)
    _apply_palette(colors, spec)
    detail = DETAILS.index(spec.get("detail", "high"))
    b = Build(name, GLOW)
    report = {}
    if "parts" in spec:
        report = _build_scene(b, spec, registry, colors)
    else:
        _build_model(b, spec, registry, colors, detail)
    if "parts" in spec or expansion(spec["model"]):
        report["scene"] = share(b.instances)
    return dict(
        name=name,
        palette=colors,
        glow=sorted(GLOW),
        groups=b.groups,
        triangles=b.triangles(),
        **report,
    )


def _resolve(spec, variant):
    """Select a family member, substitute variables and reject unknown fields."""
    spec = select(spec, variant)
    scene = "parts" in spec
    if scene:
        spec = resolve(spec)
    allowed = {"name", "detail", "palette"} | (
        {"parts", "require", "collisions"} if scene else {"model", "params", "budget"}
    )
    if set(spec) - allowed:
        raise ValueError("Unknown recipe field")
    return spec


def _name(spec):
    name = spec["name"] if "parts" in spec else spec.get("name", spec["model"])
    if not re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,47}", name):
        raise ValueError("Invalid model name")
    return name


def _sources(pack):
    """Return generators and colors, extended by an optional trusted pack."""
    registry, colors = generators(), COLORS.copy()
    if pack:
        plugin = runpy.run_path(str(pack))
        registry.update(plugin["MODELS"])
        colors.update(plugin.get("COLORS", {}))
    return registry, colors


def _apply_palette(colors, spec):
    colors.update(spec.get("palette", {}))
    if not all(re.fullmatch("[0-9a-fA-F]{6}", s) for s in colors.values()):
        raise ValueError("Expected RGB hex")


def _build_scene(b, spec, registry, colors):
    req = spec.get("require", {})
    if not isinstance(req, dict):
        raise ValueError("expected requirements object")
    budget = req.get("triangles", DEFAULT_BUDGET)
    if type(budget) is not int or budget < 1:
        raise ValueError("invalid triangle budget")
    if "collisions" in spec and spec["collisions"] != "automatic":
        raise ValueError("expected automatic collisions")
    instances = compose(
        b,
        spec["parts"],
        registry,
        colors,
        budget,
        spec.get("detail", "high"),
        collisions="collisions" in spec,
    )
    report = {"report": {**inspect_mesh(b, req), "instances": instances}}
    if b.collisions:
        report["collisions"] = [
            dict(name=n, center=c, size=s) for n, c, s in b.collisions
        ]
        report["report"]["collision_boxes"] = len(b.collisions)
    return report


def _build_model(b, spec, registry, colors, detail):
    model, params = spec["model"], spec.get("params", {})
    expands = expansion(model) is not None
    if not expands and model not in registry:
        raise ValueError(f"Unknown model {model}")
    budget = spec.get("budget", BUDGETS.get(model, DEFAULT_BUDGET))
    if type(budget) is not int:
        raise ValueError("Budget must be an integer")
    if expands:
        part = dict(model=model, params=params)
        compose(b, [part], registry, colors, budget, spec.get("detail", "high"))
    else:
        registry[model](b, detail, **params)
    b.validate(colors, budget)
