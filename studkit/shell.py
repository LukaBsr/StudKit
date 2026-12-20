"""A modular hall in studs. The floor is centered on the origin, front at +Z."""

import math
from dataclasses import dataclass

from .geometry import Build

FLOOR = 0.25
DOOR_WIDTH = 5
DOOR_HEIGHT = 7.5
SILL = 2.4


@dataclass(frozen=True)
class Plan:
    bays: int = 3
    depth: float = 16
    eaves: float = 12
    pitch: float = 1

    def __post_init__(self):
        if type(self.bays) is not int or self.bays not in (3, 5, 7):
            raise ValueError("bays must be 3, 5 or 7")
        for key, lo, hi in (("depth", 12, 32), ("eaves", 10, 18), ("pitch", 0.6, 1.5)):
            value = getattr(self, key)
            if type(value) not in (int, float) or not lo <= value <= hi:
                raise ValueError(f"{key} must be in {lo}..{hi}")

    @property
    def width(self):
        return 6 * self.bays

    def walls(self):
        # Quarter turns, clear facade width, outer plane, number of bays.
        for side in range(4):
            if side % 2:
                yield (
                    side,
                    self.depth - 1,
                    self.width / 2,
                    max(2, math.floor((self.depth - 1) / 5)),
                )
            else:
                yield side, self.width, self.depth / 2, self.bays


def mount(target, wall, side, plane):
    """Orient an outward-facing wall with exact quarter turns."""
    for (points, faces, paint), (out, polys, materials) in zip(
        wall.groups, target.groups, strict=True
    ):
        offset = len(out)
        for x, y, z in points:
            z += plane
            for _ in range(side):
                x, z = z, -x
            out.append((x, y, z))
        polys.extend(tuple(offset + i for i in face) for face in faces)
        materials.extend(paint)


def wall_bays(span, count):
    stride = span / count
    for i in range(count):
        yield (i - (count - 1) / 2) * stride, stride


def shell(b, plan):
    w, d, h = plan.width, plan.depth, plan.eaves
    b.box("iron", (0, FLOOR / 2, 0), (w + 0.6, FLOOR, d + 0.6))
    for side, span, plane, count in plan.walls():
        wall = Build("wall")
        for x, stride in wall_bays(span, count):
            door = side == 0 and x == 0
            bottom = FLOOR if door else SILL
            top = FLOOR + DOOR_HEIGHT if door else h - 1.6
            opening = DOOR_WIDTH if door else min(3, stride - 1.5)
            if not door:
                wall.box(
                    "slate", (x, (SILL + FLOOR) / 2, -0.25), (stride, SILL - FLOOR, 0.5)
                )
            wall.box("slate", (x, (top + h) / 2, -0.25), (stride, h - top, 0.5))
            jamb = (stride - opening) / 2
            for sign in (-1, 1):
                wall.box(
                    "slate",
                    (x + sign * (opening + jamb) / 2, (bottom + top) / 2, -0.25),
                    (jamb, top - bottom, 0.5),
                )
        mount(b, wall, side, plane)
