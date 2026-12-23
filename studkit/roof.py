"""Gable roofs with exposed trusses and an optional ridge lantern."""

from math import cos, sin, tau

LANTERN = -0.22  # Position along the ridge as a fraction of the depth.


def rosette(b, detail, y, z, radius):
    sectors = (8, 12, 16)[detail]

    def disk(key, r, offset):
        b.poly(
            key,
            [
                (r * cos(tau * i / sectors), y + r * sin(tau * i / sectors))
                for i in range(sectors)
            ],
            z + offset,
            0.12,
        )

    disk("gold", radius, 0)
    disk("iron", radius * 0.91, 0.065)
    disk("violet", radius * 0.78, 0.13)
    for i in range((2, 4, 6)[detail]):
        a = tau * i / (2 * (2, 4, 6)[detail])
        dx = radius * 0.85 * cos(a)
        dy = radius * 0.85 * sin(a)
        b.rod("iron", (-dx, y - dy, z + 0.21), (dx, y + dy, z + 0.21), 0.105, 0.1)
    disk("gold", radius * 0.21, 0.27)


def lantern(b, detail, peak, z):
    n = (6, 8, 10)[detail]

    def ring(key, y, r, h, top=None):
        b.lathe(key, (0, peak + y, z), [(0, r), (h, top if top is not None else r)], n)

    ring("iron", -1.7, 1.22, 2.4)
    ring("brass", 0.48, 1.46, 0.4, 1.25)
    ring("amber", 0.88, 1.08, 1.95)
    for i in range(n):
        angle = i * tau / n
        b.box(
            "iron",
            (1.06 * cos(angle), peak + 1.86, z + 1.06 * sin(angle)),
            (0.19, 2.02, 0.19),
        )
    ring("brass", 2.79, 1.34, 0.25, 1.56)
    ring("tile", 3, 1.68, 1.22, 0.85)
    ring("iron", 4.22, 0.85, 3.2, 0.055)
    if detail:
        ring("gold", 4.22, 0.89, 0.18)
        b.gem("gold", (0, peak + 7.58, z), 0.22, 0.51)


def roof(b, detail, width, depth, eaves, pitch, spire=False):
    half = width / 2
    rise = half * pitch
    peak = eaves + rise
    b.box("iron", (0, peak + 0.24, 0), (0.66, 0.7, depth + 2.25))
    for sign in (-1, 1):
        # Extend each slope past the wall without changing its pitch.
        end = sign * (half + 0.82)
        y = eaves - 0.82 * pitch
        b.rod("tile", (0, peak, 0), (end, y, 0), 0.55, depth + 1.84)
        b.box("iron", (end, y, 0), (0.46, 0.6, depth + 2.04))
        if detail:
            b.box("brass", (end, y - 0.17, 0), (0.52, 0.12, depth + 2.1))
            for i in range(1, detail * 3 + 1):
                f = i / (detail * 3 + 1)
                b.box(
                    "iron",
                    (end * f + 0.22 * sign, peak + (y - peak) * f + 0.2, 0),
                    (0.18, 0.14, depth + 1.85),
                )
        z = sign * (depth / 2 - 0.18)
        b.poly("slate", [(-half, eaves), (half, eaves), (0, peak)], z, 0.36)
        for side in (-1, 1):
            x = side * (half + 0.82)
            b.rod(
                "iron", (0, peak, z + sign * 1.12), (x, y, z + sign * 1.12), 0.66, 0.36
            )
            b.rod(
                "gold", (0, peak, z + sign * 1.32), (x, y, z + sign * 1.32), 0.105, 0.08
            )
            if detail:
                b.rod(
                    "iron",
                    (side * half * 0.92, eaves, z + sign * 0.23),
                    (side * half * 0.36, eaves + rise * 0.56, z + sign * 0.23),
                    0.34,
                    0.3,
                )
                for f in (0.44, 0.7):
                    height = rise * (1 - f)
                    b.box(
                        "iron",
                        (side * half * f, eaves + height / 2, z + sign * 0.26),
                        (0.26, height, 0.3),
                    )
        b.box("iron", (0, eaves, z + sign * 0.28), (width, 0.42, 0.48))
        if sign > 0:
            rosette(
                b,
                detail,
                eaves + rise * 0.38,
                depth / 2 + 0.12,
                min(half * 0.26, rise * 0.29),
            )
        else:
            b.box("iron", (0, eaves + rise / 2, z - 0.24), (0.36, rise, 0.28))
    if detail:
        for i in range(1, 4):
            z = depth * (i / 4 - 0.5)
            b.box("iron", (0, eaves, z), (width, 0.45, 0.34))
            for side in (-1, 1):
                b.rod(
                    "iron",
                    (0, peak - 0.25, z),
                    (side * half, eaves - 0.25, z),
                    0.66,
                    0.44,
                )
                b.rod(
                    "brass",
                    (side * half * 0.54, eaves, z),
                    (side * half, eaves - 1.6, z),
                    0.27,
                    0.29,
                )
    if spire:
        lantern(b, detail, peak, depth * LANTERN)
