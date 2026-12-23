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
    floors: int = 1
    balcony: bool = False

    def __post_init__(self):
        if type(self.bays) is not int or self.bays not in (3, 5, 7):
            raise ValueError("bays must be 3, 5 or 7")
        if type(self.floors) is not int or not 1 <= self.floors <= 3:
            raise ValueError("floors must be in 1..3")
        if type(self.balcony) is not bool:
            raise ValueError("balcony must be a boolean")
        for key, lo, hi in (("depth", 12, 32), ("eaves", 10, 18), ("pitch", 0.6, 1.5)):
            value = getattr(self, key)
            if type(value) not in (int, float) or not lo <= value <= hi:
                raise ValueError(f"{key} must be in {lo}..{hi}")

    @property
    def width(self):
        return 6 * self.bays

    @property
    def roof_base(self):
        return self.eaves * self.floors

    def has_door(self, level, side, x):
        return side == 0 and x == 0 and (level == 0 or self.balcony)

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


def mount(target, wall, side, plane, elevation=0):
    """Orient an outward-facing wall with exact quarter turns."""
    for (points, faces, paint), (out, polys, materials) in zip(
        wall.groups, target.groups, strict=True
    ):
        offset = len(out)
        for x, y, z in points:
            z += plane
            for _ in range(side):
                x, z = z, -x
            out.append((x, y + elevation, z))
        polys.extend(tuple(offset + i for i in face) for face in faces)
        materials.extend(paint)


def wall_bays(span, count):
    stride = span / count
    for i in range(count):
        yield (i - (count - 1) / 2) * stride, stride


def slab(plan, level):
    """The foundation, or the floor plate of an upper storey."""
    trim = -0.5 if level else 0.6
    return (
        (0, level * plan.eaves + FLOOR / 2, 0),
        (plan.width + trim, FLOOR, plan.depth + trim),
    )


def shell(b, plan):
    for level in range(plan.floors):
        b.box("tile" if level else "iron", *slab(plan, level))
        story_walls(b, plan, level, level * plan.eaves)


def story_walls(b, plan, level, elevation):
    h = plan.eaves
    for side, span, plane, count in plan.walls():
        wall = Build("wall")
        for x, stride in wall_bays(span, count):
            door = plan.has_door(level, side, x)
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
        mount(b, wall, side, plane, elevation)
