"""Turn a recipe into painted geometry, independent of the command line."""

import json
import re
import runpy
from pathlib import Path

from .constraints import inspect_mesh
from .families import select
from .geometry import Build
from .instances import share
from .interior import INTERIORS
from .parameters import DETAILS as DETAILS
from .parameters import (
    call,
    check_fields,
    detail_index,
    given_params,
    shown,
)
from .registry import (
    BUDGETS,
    COLORS,
    DEFAULT_BUDGET,
    GLOW,
    built_in,
    expansion,
    generators,
    named_model,
)
from .scene import compose
from .studscript import parse
from .variables import resolve


def load_recipe(path: Path | str):
    """Preserve v0.1 JSON handling for every suffix except .stud."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".stud":
        return parse(text)
    try:
        return json.loads(text)
    except RecursionError:
        raise ValueError("the JSON is nested too deeply") from None


def build(spec, pack=None, *, variant=None):
    """Return the named palette, geometry groups and report of one recipe."""
    spec = _resolve(spec, variant)
    registry, colors = sources(pack)
    if "parts" not in spec:
        named_model(spec, registry)
    name = _name(spec)
    _apply_palette(colors, spec)
    detail = detail_index(spec.get("detail", "high"))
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
    if not isinstance(spec, dict):
        raise ValueError(f"expected a recipe object, got {shown(spec)}")
    spec = select(spec, variant)
    scene = "parts" in spec
    if scene:
        spec = resolve(spec)
    # Include let and parts for the hint, although neither can be unknown here.
    allowed = {"name", "detail", "palette", "parts"} | (
        {"let", "require", "collisions"} if scene else {"model", "params", "budget"}
    )
    check_fields("Unknown recipe field", spec, allowed)
    return spec


def _name(spec):
    if "parts" in spec and "name" not in spec:
        raise ValueError("a scene needs a name")
    name = spec.get("name", spec.get("model"))
    if not isinstance(name, str) or not re.fullmatch(
        "[a-zA-Z][a-zA-Z0-9_]{0,47}", name
    ):
        raise ValueError(
            f"Invalid model name {shown(name)}; use a letter, then up to 47 "
            "letters, digits or underscores"
        )
    return name


def sources(pack=None):
    """Return generators and colors, extended by an optional trusted pack."""
    registry, colors = generators(), COLORS.copy()
    if pack:
        plugin = runpy.run_path(str(pack))
        if "MODELS" not in plugin:
            raise ValueError("the pack defines no MODELS mapping")
        registry.update(plugin["MODELS"])
        colors.update(plugin.get("COLORS", {}))
    return registry, colors


def _apply_palette(colors, spec):
    palette = spec.get("palette", {})
    if not isinstance(palette, dict):
        raise ValueError(f"palette must be an object, got {shown(palette)}")
    colors.update(palette)
    for key, color in colors.items():
        if not isinstance(color, str) or not re.fullmatch("[0-9a-fA-F]{6}", color):
            raise ValueError(
                f"Expected RGB hex for {shown(key)}, got {shown(color)}; "
                "use six digits without #"
            )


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
    if b.ladders:
        report["ladders"] = [
            dict(foot=foot, head=head, depth=depth) for foot, head, depth in b.ladders
        ]
    return report


def _build_model(b, spec, registry, colors, detail):
    model, params = spec["model"], given_params(spec)
    expands = expansion(model) is not None
    budget = spec.get("budget", BUDGETS.get(model, DEFAULT_BUDGET))
    if type(budget) is not int:
        raise ValueError("Budget must be an integer")
    if expands:
        part = dict(model=model, params=params)
        compose(b, [part], registry, colors, budget, spec.get("detail", "high"))
    else:
        generator = registry[model]
        # A pack may give its own meaning to interior in a model it replaces.
        if built_in(model, registry) and model in INTERIORS and "interior" in params:
            raise ValueError(f"{model} takes an interior only as part of a scene")
        call(model, generator, params, b, detail)
    b.validate(colors, budget)
