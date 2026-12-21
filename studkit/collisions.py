"""Axis-aligned collision proxies in local stud coordinates."""

from .furniture import SIZES
from .interior import structure


def proxies(model, params):
    if model in SIZES:
        size = SIZES[model]
        yield model, (0, size[1] / 2, 0), size
        return
    if model != "lodge":
        raise ValueError(f"automatic collisions unavailable for {model}")
    for name, _, center, size in structure(params.get("bedrooms", 3)):
        yield name, center, size
    for side in (-1, 1):
        yield "wall", (14.75 * side, 12, 0), (0.5, 24, 25)
        yield "facade", (8.75 * side, 12, 12.75), (12.5, 24, 0.5)
    yield "rear", (0, 12, -12.75), (30, 24, 0.5)
    yield "lintel", (0, 15.875, 12.75), (5, 16.25, 0.5)


def copy_boxes(target, boxes, transform):
    if not boxes:
        return
    dx, dy, dz, c, s, scale, co, si, axis = transform
    sx = -1 if axis == "x" else 1
    sz = -1 if axis == "z" else 1
    a, b = co * sx * c - si * sz * s, co * sx * s + si * sz * c
    if min(abs(a), abs(b)) > scale * 1e-10:
        raise ValueError("collision boxes require quarter turns")
    for name, (x, y, z), (w, h, d) in boxes:
        center = (
            co * sx * dx + si * sz * dz + a * x + b * z,
            dy + scale * y,
            co * sz * dz - si * sx * dx + sx * sz * (a * z - b * x),
        )
        size = (
            (w * scale, h * scale, d * scale)
            if abs(a) > abs(b)
            else (d * scale, h * scale, w * scale)
        )
        target.append((name, center, size))
