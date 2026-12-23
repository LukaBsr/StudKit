"""Resolve one named member without changing the source document."""

import re
from copy import deepcopy

from .parameters import check_fields, shown

NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,47}")
ALLOWED = {"parts", "name", "let", "require", "palette", "detail"}


def select(document, variant=None):
    if "variants" not in document:
        if variant is not None and variant != document.get("name"):
            raise ValueError(f"unknown variant {variant}")
        return document
    if set(document) != {"base", "variants"} or not isinstance(
        document["variants"], list
    ):
        raise ValueError("expected base and variants")
    base = document["base"]

    def check(spec, extra):
        if not isinstance(spec, dict):
            raise ValueError(f"expected a building object, got {shown(spec)}")
        check_fields("Unknown building field", spec, ALLOWED | extra)
        name = spec.get("name", "")
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError(f"invalid building name {shown(name)}")
        if not isinstance(spec.get("parts", []), list):
            raise ValueError("expected parts array")
        for field in ("let", "palette", "require"):
            if field in spec and not isinstance(spec[field], dict):
                raise ValueError(f"expected {field} object")

    check(base, set())
    if not base.get("parts"):
        raise ValueError("empty base")
    root = base["name"]
    nodes = {root: base}
    for child in document["variants"]:
        check(child, {"extends"})
        key = child["name"]
        if key in nodes or not isinstance(child.get("extends"), str):
            raise ValueError(f"duplicate or invalid variant {key}")
        nodes[key] = child

    # Validate the entire graph even when only building the base.
    known = {root}
    for key in nodes:
        path = set()
        while key not in known:
            if key not in nodes:
                raise ValueError(f"unknown parent {key}")
            if key in path:
                raise ValueError(f"inheritance cycle at {key}")
            path.add(key)
            key = nodes[key]["extends"]
        known.update(path)
    chosen = root if variant is None else variant
    if chosen not in nodes:
        raise ValueError(f"unknown variant {chosen}")
    chain = []
    key = chosen
    while key != root:
        chain.append(nodes[key])
        key = nodes[key]["extends"]
    result = deepcopy(base)
    result["name"] = chosen
    for layer in reversed(chain):
        for field in ("let", "palette", "require"):
            if field in layer:
                result.setdefault(field, {}).update(deepcopy(layer[field]))
        if "detail" in layer:
            result["detail"] = layer["detail"]
        result["parts"].extend(deepcopy(layer.get("parts", [])))
    return result
