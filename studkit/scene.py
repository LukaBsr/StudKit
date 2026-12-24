"""Compose independent model layers in Y-up stud coordinates."""

import math

from .collisions import copy_boxes, copy_ladders, ladders, proxies
from .geometry import Build
from .instances import ORIGIN, moved
from .interior import INTERIORS, furnish, furnished
from .parameters import call, check_fields, detail_index, given_params
from .registry import built_in, expansion, named_model

MAX_INSTANCES = 256


def number(value):
    if type(value) not in (int, float) or abs(value) > 1e9 or not math.isfinite(value):
        raise ValueError("expected finite number within +/- 1e9")
    return value


def vector(value):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("expected three coordinates")
    return tuple(map(number, value))


PLACEMENT = {"at", "rotate", "scale", "repeat", "step", "radial", "mirror"}


def placements(part):
    if len({"repeat", "mirror", "radial"} & part.keys()) > 1:
        raise ValueError("use one pattern per part")
    axis = part.get("mirror")
    if "mirror" in part and axis not in ("x", "z"):
        raise ValueError("mirror expects x or z")
    count = 2 if axis else part.get("radial", part.get("repeat", 1))
    if type(count) is not int or not 1 <= count <= MAX_INSTANCES:
        raise ValueError("expected 1..256 copies")
    at = vector(part.get("at", (0, 0, 0)))
    step = vector(part.get("step", (0, 0, 0)))
    if ("repeat" in part and count > 1 and not any(step)) or (
        "step" in part and "repeat" not in part
    ):
        raise ValueError("repetition needs a count and nonzero step")
    scale = number(part.get("scale", 1))
    if scale <= 0:
        raise ValueError("scale must be positive")
    angle = math.radians(number(part.get("rotate", 0)) % 360)
    c, s = math.cos(angle) * scale, math.sin(angle) * scale
    for i in range(count):
        dx, dy, dz = (a + i * d for a, d in zip(at, step, strict=True))
        turn = math.tau * i / count if "radial" in part else 0
        yield (
            dx,
            dy,
            dz,
            c,
            s,
            scale,
            math.cos(turn),
            math.sin(turn),
            axis if i else None,
        )


def append_copy(target, child, transform):
    copy_boxes(target.collisions, child.collisions, transform)
    copy_ladders(target.ladders, child.ladders, transform)
    target.instances.extend(
        (model, groups, moved(placement, transform))
        for model, groups, placement in child.instances
    )
    dx, dy, dz, c, s, scale, cosine, sine, axis = transform
    for (points, faces, paint), (out, polys, materials) in zip(
        child.groups, target.groups, strict=True
    ):
        offset = len(out)
        for x, y, z in points:
            u = dx + c * x + s * z
            v = dz - s * x + c * z
            if axis == "x":
                u = -u
            if axis == "z":
                v = -v
            out.append((cosine * u + sine * v, dy + scale * y, cosine * v - sine * u))
        polys.extend(
            tuple(offset + j for j in (reversed(face) if axis else face))
            for face in faces
        )
        materials.extend(paint)


def compose(
    target,
    parts,
    registry,
    colors,
    budget=5000,
    default="high",
    *,
    collisions=False,
    _depth=0,
    _limit=MAX_INSTANCES,
):
    if _depth > 8:
        raise ValueError("group nesting exceeds 8")
    if not isinstance(parts, list) or not parts:
        raise ValueError("scene needs a nonempty parts list")
    total = triangles = 0
    for index, part in enumerate(parts, 1):
        try:
            if not isinstance(part, dict):
                raise ValueError("expected part object")
            group = "parts" in part
            allowed = PLACEMENT | (
                {"parts"} if group else {"model", "detail", "params"}
            )
            check_fields("Unknown part field", part, allowed)
            model = "group" if group else named_model(part, registry)
            params = given_params(part)
            transforms = list(placements(part))
            count = len(transforms)
            if total + count > _limit:
                raise ValueError("scene exceeds 256 instances")
            child = Build(model, target.glow)
            if not group and model in INTERIORS and "interior" in params:
                accepts = furnished(model, registry[model])
                parts_to_build = call(model, furnish, params, model, accepts=accepts)
                group = True
            elif not group and (expand := expansion(model)):
                parts_to_build = call(model, expand, params)
                group = True
            elif group:
                parts_to_build = part["parts"]
            if group:
                instances = compose(
                    child,
                    parts_to_build,
                    registry,
                    colors,
                    budget,
                    part.get("detail", default),
                    collisions=collisions,
                    _depth=_depth + 1,
                    _limit=(_limit - total) // count,
                )
            else:
                detail = detail_index(part.get("detail", default))
                call(model, registry[model], params, child, detail)
                child.validate(colors, budget)
                child.instances = [(model, child.groups, ORIGIN)]
                if collisions:
                    if not built_in(model, registry):
                        raise ValueError(
                            f"automatic collisions unavailable for {model} from a pack"
                        )
                    child.collisions.extend(proxies(model, params, child))
                    child.ladders.extend(ladders(model, params))
                instances = 1
            triangles += child.triangles() * count
            if triangles > budget:
                raise ValueError(f"{triangles} triangles exceed scene budget {budget}")
            for transform in transforms:
                append_copy(target, child, transform)
            total += count * instances
        except (ValueError, TypeError, KeyError) as error:
            raise ValueError(f"part {index}: {error}") from None
    target.validate(colors, budget)
    return total
