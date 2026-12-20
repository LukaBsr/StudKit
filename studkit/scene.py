"""Compose independent model layers in Y-up stud coordinates."""

import math

from .geometry import Build

MAX_INSTANCES = 256
FIELDS = {"model", "params", "detail", "at", "rotate", "scale", "repeat", "step"}


def number(value):
    if type(value) not in (int, float) or abs(value) > 1e9 or not math.isfinite(value):
        raise ValueError("expected finite number within +/- 1e9")
    return value


def vector(value):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("expected three coordinates")
    return tuple(map(number, value))


def compose(target, parts, registry, colors, budget=5000, default="high"):
    if not isinstance(parts, list) or not parts:
        raise ValueError("scene needs a nonempty parts list")
    total = triangles = 0
    for index, part in enumerate(parts, 1):
        try:
            if not isinstance(part, dict) or set(part) - FIELDS:
                raise ValueError("invalid instance fields")
            count = part.get("repeat", 1)
            if type(count) is not int or count < 1 or total + count > MAX_INSTANCES:
                raise ValueError("expected 1..256 total instances")
            total += count
            at = vector(part.get("at", (0, 0, 0)))
            step = vector(part.get("step", (0, 0, 0)))
            if (count > 1 and not any(step)) or (
                "step" in part and "repeat" not in part
            ):
                raise ValueError("repetition needs a count and nonzero step")
            scale = number(part.get("scale", 1))
            if scale <= 0:
                raise ValueError("scale must be positive")
            angle = math.radians(number(part.get("rotate", 0)) % 360)
            c, s = math.cos(angle) * scale, math.sin(angle) * scale
            key = part["model"]
            detail = ["low", "high", "max"].index(part.get("detail", default))
            child = Build(key, target.glow)
            registry[key](child, detail, **part.get("params", {}))
            child.validate(colors, budget)
            triangles += child.triangles() * count
            if triangles > budget:
                raise ValueError(f"{triangles} triangles exceed scene budget {budget}")
            for i in range(count):
                dx, dy, dz = (a + i * d for a, d in zip(at, step, strict=True))
                for (points, faces, paint), (out, polys, materials) in zip(
                    child.groups, target.groups, strict=True
                ):
                    offset = len(out)
                    out.extend(
                        (dx + c * x + s * z, dy + scale * y, dz - s * x + c * z)
                        for x, y, z in points
                    )
                    polys.extend(tuple(offset + j for j in f) for f in faces)
                    materials.extend(paint)
        except (ValueError, TypeError, KeyError) as error:
            raise ValueError(f"part {index}: {error}") from None
    target.validate(colors, budget)
    return total
