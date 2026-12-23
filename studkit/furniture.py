"""Grounded medieval furnishings in studs, with the fronts along +Z."""

from .parameters import MATERIAL, limits

SIZES = {
    "table": (4, 2.6, 2.5),
    "chair": (1.6, 3, 1.6),
    "shelf": (4, 5, 1.2),
    "bed": (3, 2.5, 6),
    "barrel": (1.8, 2.3, 1.8),
    "counter": (7, 3.5, 1.8),
}


@limits(accent=MATERIAL)
def table(b, detail, accent="red"):
    """A refectory table with a braced underframe and central runner."""
    for x in (-1.6, 1.6):
        for z in (-0.84, 0.84):
            b.lathe(
                "tile",
                (x, 0, z),
                [(0, 0.19), (0.17, 0.21), (0.34, 0.15), (1.99, 0.18), (2.31, 0.21)],
                n=8,
            )
        b.box("tile", (x, 0.63, 0), (0.25, 0.2, 1.87))
    b.box("tile", (0, 0.63, 0), (3.45, 0.24, 0.22))
    for z in (-0.92, 0.92):
        b.box("tile", (0, 2.14, z), (3.56, 0.32, 0.2))
    b.box("tile", (0, 2.37, 0), (3.92, 0.2, 2.43))
    for z in (-0.996, -0.498, 0, 0.498, 0.996):
        b.box("brass", (0, 2.515, z), (4, 0.15, 0.488 if abs(z) < 0.9 else 0.508))
    b.box(accent, (0, 2.59, 0), (0.73, 0.02, 2.48))
    if detail:
        for z in (-1.24, 1.24):
            b.box("gold", (0, 2.587, z), (0.72, 0.018, 0.018))
    if detail > 1:
        for x in (-1.59, 1.59):
            for z in (-1.03, -0.53, 0.53, 1.03):
                b.lathe("iron", (x, 2.589, z), [(0, 0.037), (0.01, 0.029)], n=6)


@limits(accent=MATERIAL)
def chair(b, detail, accent="red"):
    """A tall-backed chair with an upholstered seat and inset back."""
    for x in (-0.61, 0.61):
        b.box("tile", (x, 0.6, 0.55), (0.24, 1.2, 0.24))
        b.box("tile", (x, 1.42, -0.61), (0.26, 2.84, 0.26))
        b.box("tile", (x, 0.47, 0), (0.17, 0.15, 1.25))
        b.box("brass", (x, 2.89, -0.61), (0.29, 0.22, 0.29))
    b.box("brass", (0, 1.16, 0), (1.6, 0.24, 1.6))
    b.box(accent, (0, 1.34, 0.035), (1.34, 0.16, 1.36))
    b.box("tile", (0, 2.1, -0.62), (1.15, 0.95, 0.2))
    b.box(accent, (0, 2.11, -0.495), (0.94, 0.7, 0.1))
    b.box("brass", (0, 2.7, -0.61), (1.35, 0.26, 0.3))
    if detail:
        b.box("brass", (0, 0.43, 0.52), (1.19, 0.14, 0.16))
        b.box("gold", (0, 2.41, -0.439), (0.82, 0.045, 0.018))
    if detail > 1:
        for x in (-0.49, 0.49):
            b.box("gold", (x, 2.7, -0.445), (0.08, 0.075, 0.04))


@limits(accent=MATERIAL)
def shelf(b, detail, accent="red"):
    """A cabinetmaker's open shelving with a framed back and stepped cornice."""
    b.box("tile", (0, 2.52, -0.49), (3.65, 4.68, 0.18))
    for x in (-1.81, 1.81):
        b.box("tile", (x, 2.46, 0), (0.24, 4.92, 1.1))
        b.box("brass", (x, 0.2, 0), (0.36, 0.4, 1.18))
    for y in (0.43, 1.65, 2.87, 4.09):
        b.box("brass", (0, y, -0.015), (3.52, 0.19, 1.11))
    b.box("tile", (0, 4.7, 0), (3.88, 0.27, 1.13))
    b.box("brass", (0, 4.91, 0), (4, 0.18, 1.2))
    b.box(accent, (0, 4.704, 0.573), (3.32, 0.1, 0.034))
    if detail:
        for y in (0.43, 1.65, 2.87, 4.09):
            b.box("tile", (0, y - 0.01, 0.552), (3.39, 0.07, 0.064))
    if detail > 1:
        for x in (-1.81, 1.81):
            for y in (0.43, 1.65, 2.87, 4.09):
                b.box("gold", (x, y, 0.561), (0.076, 0.076, 0.04))


@limits(accent=MATERIAL)
def bed(b, detail, accent="red"):
    """A timber bed with a tall headboard and a tucked blanket."""
    for x in (-1.31, 1.31):
        b.box("tile", (x, 0.75, 0), (0.27, 0.42, 5.57))
        for z, height in ((-2.79, 2.29), (2.79, 1.25)):
            b.box("tile", (x, height / 2, z), (0.32, height, 0.34))
            b.box("brass", (x, height + 0.105, z), (0.38, 0.21, 0.42))
    b.box("tile", (0, 1.31, -2.78), (2.6, 1.73, 0.26))
    b.box("brass", (0, 2.23, -2.78), (2.74, 0.21, 0.31))
    b.box("tile", (0, 0.77, 2.78), (2.72, 0.83, 0.28))
    b.box("brass", (0, 1.23, 2.78), (2.73, 0.17, 0.31))
    b.box("light", (0, 1.05, 0), (2.47, 0.37, 5.34))
    b.box("light", (0, 1.335, -1.99), (1.66, 0.21, 0.82))
    b.box(accent, (0, 1.235, 0.64), (2.54, 0.21, 3.96))
    if detail:
        for z in (-1.15, 2.42):
            b.box("gold", (0, 1.34, z), (2.54, 0.035, 0.065))
        b.box("brass", (0, 1.85, -2.632), (2.12, 0.15, 0.07))
    if detail > 1:
        for x in (-0.77, 0, 0.77):
            b.box("gold", (x, 1.85, -2.592), (0.088, 0.074, 0.033))
        for x in (-1.12, 1.12):
            b.box("tile", (x, 1.34, 0.64), (0.045, 0.023, 3.52))


@limits(accent=MATERIAL)
def barrel(b, detail, accent="red"):
    """A bulged cask with iron hoops and a sealed lid."""
    sides = (8, 12, 16)[detail]
    center = (0, 0, 0)
    b.lathe(
        "brass",
        center,
        [
            (0, 0.66),
            (0.23, 0.73),
            (0.68, 0.82),
            (1.15, 0.9),
            (1.62, 0.82),
            (2.07, 0.73),
            (2.26, 0.67),
        ],
        n=sides,
    )
    for y, radius in ((0.32, 0.776), (1.98, 0.776)):
        b.lathe("iron", (0, y, 0), [(-0.078, radius), (0.078, radius)], n=sides)
    b.lathe("tile", (0, 2.23, 0), [(0, 0.692), (0.044, 0.678)], n=sides)
    b.box("brass", (0, 2.275, 0), (1.02, 0.016, 0.26))
    b.lathe(accent, (0, 2.281, 0), [(0, 0.147), (0.019, 0.127)], n=8)
    if detail:
        for y, radius in ((0.76, 0.861), (1.54, 0.861)):
            b.lathe("iron", (0, y, 0), [(-0.051, radius), (0.051, radius)], n=sides)
    if detail > 1:
        for y in (0.32, 0.76, 1.54, 1.98):
            z = 0.85 if 0.5 < y < 1.8 else 0.76
            for x in (-0.13, 0.13):
                b.box("gold", (x, y, z), (0.064, 0.063, 0.054))


@limits(accent=MATERIAL)
def counter(b, detail, accent="red"):
    """A paneled trade counter with a deep top and visible customer-facing trim."""
    b.box("tile", (0, 1.69, 0.21), (6.63, 2.97, 0.64))
    for x in (-3.19, 3.19):
        b.box("tile", (x, 1.68, -0.13), (0.41, 3.36, 1.37))
    b.box("tile", (0, 0.16, 0), (6.9, 0.32, 1.68))
    b.box("brass", (0, 3.36, 0), (7, 0.28, 1.8))
    for x in (-2.22, 0, 2.22):
        b.box("iron", (x, 1.66, 0.577), (2.04, 2.06, 0.19))
        b.box(accent, (x, 1.66, 0.677), (1.67, 1.6, 0.08))
    for y in (0.37, 2.87):
        b.box("brass", (0, y, 0.603), (6.66, 0.2, 0.28))
    if detail:
        for x in (-2.22, 0, 2.22):
            b.box("brass", (x, 1.66, 0.727), (1.22, 0.095, 0.045))
    if detail > 1:
        for x in (-3.13, 3.13):
            for y in (0.75, 2.57):
                b.box("gold", (x, y, 0.681), (0.13, 0.13, 0.036))


FURNITURE = {
    "table": table,
    "chair": chair,
    "shelf": shelf,
    "bed": bed,
    "barrel": barrel,
    "counter": counter,
}
