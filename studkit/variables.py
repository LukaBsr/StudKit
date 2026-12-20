"""Typed scalar references in scene recipes. No expressions or evaluation."""

import math
import re

IDENT = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")


def resolve(spec):
    values = spec.get("let", {})
    if not isinstance(values, dict):
        raise ValueError("let must be an object")
    for key, value in values.items():
        if (
            not IDENT.fullmatch(key)
            or type(value) not in (str, int, float, bool)
            or (isinstance(value, float) and not math.isfinite(value))
            or (isinstance(value, str) and value.startswith("$"))
        ):
            raise ValueError(f"invalid binding {key}")

    def visit(value):
        if isinstance(value, str) and value.startswith("$"):
            name = value[1:]
            if name not in values:
                raise ValueError(f"undefined variable {value}")
            return values[name]
        if isinstance(value, list):
            return [visit(v) for v in value]
        if isinstance(value, dict):
            return {k: visit(v) for k, v in value.items()}
        return value

    return visit({k: v for k, v in spec.items() if k != "let"})
