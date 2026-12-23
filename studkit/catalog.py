"""Describe the available models from their signatures, docstrings and limits."""

import json
import re

from .interior import INTERIORS, furnish, furnished, tavern
from .parameters import LUMINOUS, MATERIAL, accepted, describe, is_open, signature
from .registry import EXPANSIONS, GLOW, expansion, named_model


def catalog(registry, colors, model=None):
    """List every model, or the parameters of one, as deterministic text."""
    if model is None:
        names = sorted({**registry, **EXPANSIONS})
        return "\n".join(_title(name, _find(registry, name)[0]) for name in names)
    fn, lead = _find(registry, named_model({"model": model}, registry))
    lines = [_title(model, fn), *_parameters(signature(fn), lead, _limits(fn))]
    if len(lines) == 1:
        lines.append("  no parameters")
    if model in INTERIORS and (scene := furnished(model, fn)):
        style = INTERIORS[model][0]
        limits, skip = _limits(tavern), ()
        if model != "inn":
            limits, skip = _limits(furnish), accepted(signature(fn), lead)
        lines.append(
            f"With interior={style} in a scene, {'also' if skip else 'instead'}:"
        )
        lines += _parameters(scene, 1, limits, skip)
    for limit, keys in ((LUMINOUS, sorted(GLOW)), (MATERIAL, colors)):
        if any(limit in line for line in lines):
            lines.append(f"{limit.removeprefix('a ').capitalize()}s: {', '.join(keys)}")
    return "\n".join(lines)


def _find(registry, name):
    """Return the function behind a model and how many drawing arguments it takes."""
    expand = expansion(name)
    return (expand, 0) if expand else (registry[name], 2)


def _title(name, fn):
    lines = (getattr(fn, "__doc__", None) or "").strip().splitlines()
    return f"{name}: {lines[0].strip()}" if lines else name


def _limits(fn):
    return getattr(fn, "limits", {})


def _parameters(signature, lead, limits, skip=()):
    if signature is None:
        return ["  unknown parameters"]
    lines = []
    for name, parameter in accepted(signature, lead).items():
        if name in skip or name == "interior":
            continue
        required = parameter.default is parameter.empty
        line = f"  {name}" if required else f"  {name}={_value(parameter.default)}"
        notes = ["required"] if required else []
        if name in limits:
            notes.append(_allowed(limits[name]))
        lines.append(f"{line} ({', '.join(notes)})" if notes else line)
    if is_open(signature):
        lines.append("  other named arguments")
    return lines


def _allowed(limit):
    fixed = isinstance(limit, list) and len(limit) == 1
    return "fixed" if fixed else describe(limit)


def _value(value):
    """Write a default as StudScript would."""
    if isinstance(value, str) and re.fullmatch(r"[a-zA-Z_][\w-]*", value):
        return value
    try:
        return json.dumps(value)
    except (TypeError, ValueError):
        return repr(value)
