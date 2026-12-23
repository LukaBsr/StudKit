"""Modular carved stonework. All pieces sit at ground level in stud units."""

from math import cos, hypot, pi, sin

BAY_WIDTH = 4.6
SPRING = 3.45
RADIUS = BAY_WIDTH / 2
CROWN = SPRING + RADIUS
THICKNESS = 0.45
_SEGMENTS = (7, 11, 15)


def _trim(b, material, x, y, width, height, depth):
    b.box(material, (x, y + height / 2, 0), (width, height, depth))


def _pier(b, detail, x, height):
    _trim(b, "iron", x, 0, 1.28, 0.18, 1.3)
    _trim(b, "slate", x, 0.18, 1.14, 0.25, 1.16)
    _trim(b, "edge", x, 0.43, 1.0, 0.12, 1.03)
    b.lathe(
        "slate",
        (x, 0, 0),
        [(0.55, 0.53), (0.73, 0.45), (height - 0.63, 0.40), (height - 0.49, 0.50)],
        n=(6, 8, 10)[detail],
        angle=pi / 4,
    )
    _trim(b, "iron", x, height - 0.50, 0.99, 0.13, 1.01)
    _trim(b, "slate", x, height - 0.37, 1.12, 0.24, 1.16)
    _trim(b, "edge", x, height - 0.13, 1.25, 0.13, 1.27)
    if detail:
        for z in (-0.46, 0.46):
            mid = height * 0.5
            b.poly(
                "iron",
                [(x, mid - 0.48), (x + 0.15, mid), (x, mid + 0.48), (x - 0.15, mid)],
                z,
                0.16,
            )
            if detail == 2:
                b.poly(
                    "brass",
                    [
                        (x, mid - 0.34),
                        (x + 0.07, mid),
                        (x, mid + 0.34),
                        (x - 0.07, mid),
                    ],
                    z * 1.17,
                    0.04,
                )


def column(b, detail):
    """Freestanding faceted pier with a square base and capital."""
    _pier(b, detail, 0, SPRING)


def _sector(b, material, x, y, inner, outer, depth, start, end):
    b.poly(
        material,
        [
            (x + radius * cos(angle), y + radius * sin(angle))
            for radius, angle in (
                (outer, start),
                (outer, end),
                (inner, end),
                (inner, start),
            )
        ],
        0,
        depth,
    )


def _arch_ring(b, detail, x, y, radius, thickness, depth, *, spandrel=False):
    count = _SEGMENTS[detail]
    for index in range(count):
        start = pi * index / count
        end = pi * (index + 1) / count
        inner = radius - thickness
        _sector(b, "iron", x, y, inner, radius, depth * 0.82, start, end)
        key = index == count // 2
        _sector(
            b,
            "edge" if key else "slate",
            x,
            y,
            inner - (0.09 if key else 0),
            radius + (0.07 if key else 0),
            depth * (1.16 if key else 1),
            start + 0.008,
            end - 0.008,
        )
        if detail:
            _sector(
                b, "edge", x, y, inner - 0.015, inner + 0.055, depth * 1.02, start, end
            )
        if spandrel:
            left = x + radius * cos(end)
            right = x + radius * cos(start)
            top = y + radius + 0.16
            b.poly(
                "iron",
                [
                    (left, y + radius * sin(end)),
                    (right, y + radius * sin(start)),
                    (right, top),
                    (left, top),
                ],
                0,
                depth * 0.76,
            )


def arch(b, detail):
    """Individual arch module on two carved piers."""
    for x in (-RADIUS, RADIUS):
        _pier(b, detail, x, SPRING)
    _arch_ring(b, detail, 0, SPRING, RADIUS, THICKNESS, 0.94)


def _bar(b, material, a, end, width, depth):
    x, y = a
    u, v = end
    half_width = width / (2 * hypot(u - x, v - y))
    dx, dy = (y - v) * half_width, (u - x) * half_width
    b.poly(
        material,
        [(x - dx, y - dy), (u - dx, v - dy), (u + dx, v + dy), (x + dx, y + dy)],
        0,
        depth,
    )


def window(b, detail):
    """Rounded window with open geometric tracery in a deep frame."""
    sill = 0.32
    spring = 2.98
    radius = 1.38
    thickness = 0.28
    _trim(b, "iron", 0, 0, 3.21, 0.18, 0.94)
    _trim(b, "edge", 0, 0.18, 3.05, sill - 0.18, 0.86)
    for side in (-1, 1):
        x = side * (radius - thickness / 2)
        _trim(b, "slate", x, sill, thickness, spring - sill, 0.72)
        _trim(b, "edge", x, spring - 0.13, 0.39, 0.13, 0.80)
        if detail:
            _trim(
                b,
                "edge",
                side * (radius - thickness + 0.04),
                sill,
                0.08,
                spring - sill,
                0.76,
            )
    _arch_ring(b, detail, 0, spring, radius, thickness, 0.72)

    center = (0, 3.14)
    b.arc("brass", (*center, 0), 0.54, 0.10, 0.22, n=(8, 12, 16)[detail])
    for start, end in (
        ((0, sill), (0, center[1] - 0.5)),
        ((0, center[1] + 0.5), (0, spring + radius - thickness)),
        ((-1.10, 2.08), (-0.40, 2.83)),
        ((1.10, 2.08), (0.40, 2.83)),
        ((-1.10, 2.66), (-0.52, center[1])),
        ((1.10, 2.66), (0.52, center[1])),
    ):
        _bar(b, "iron", start, end, 0.11, 0.26)
    if detail:
        for dx, dy in ((0.49, 0), (-0.49, 0), (0, 0.49), (0, -0.49)):
            _bar(b, "brass", (0, center[1]), (dx, center[1] + dy), 0.055, 0.18)
    if detail == 2:
        b.box("gold", (0, center[1], 0), (0.15, 0.15, 0.28))


def arcade(b, detail, bays=2):
    """Row of arch modules on shared piers, capped with a continuous cornice."""
    if type(bays) is not int or not 1 <= bays <= 5:
        raise ValueError("Arcade bays must be an integer from 1 to 5")

    width = BAY_WIDTH * bays
    start = -width / 2
    for index in range(bays + 1):
        _pier(b, detail, start + index * BAY_WIDTH, SPRING)
    for index in range(bays):
        x = start + (index + 0.5) * BAY_WIDTH
        _arch_ring(b, detail, x, SPRING, RADIUS, THICKNESS, 0.94, spandrel=True)
    if detail:
        decorations = [start + 0.38, -start - 0.38]
        decorations.extend(start + index * BAY_WIDTH for index in range(1, bays))
        y = CROWN - 0.58
        for x in decorations:
            for z in (-0.38, 0.38):
                b.poly(
                    "brass",
                    [(x, y - 0.17), (x + 0.14, y), (x, y + 0.17), (x - 0.14, y)],
                    z,
                    0.09,
                )
    _trim(b, "slate", 0, CROWN + 0.13, width + 0.23, 0.20, 1.08)
    _trim(b, "edge", 0, CROWN + 0.33, width + 0.44, 0.13, 1.23)
    if detail == 2:
        _trim(b, "iron", 0, CROWN + 0.46, width + 0.27, 0.10, 1.12)


MODELS = {"column": column, "arch": arch, "window": window, "arcade": arcade}
