"""Optional storefront and roof details for the 18 by 16 stud trade halls."""

from math import pi

from .parameters import LUMINOUS, limits, within
from .shell import Plan

_FRONT = Plan().depth / 2
_ACCENTS = ["red", "purple", "slate", "tile", "iron", "brass", "gold", "edge", "ink"]


def _sign(b, detail, model, accent):
    y = 10.48
    z = _FRONT + 1.53

    def plaque(material, width, height, bevel, depth, offset):
        x, h = width / 2, height / 2
        outline = [
            (-x + bevel, -h),
            (x - bevel, -h),
            (x, -h + bevel),
            (x, h - bevel),
            (x - bevel, h),
            (-x + bevel, h),
            (-x, h - bevel),
            (-x, -h + bevel),
        ]
        b.poly(material, [(x, y + dy) for x, dy in outline], z + offset, depth)

    for x in (-1.24, 1.24):
        b.box("iron", (x, y + 0.19, _FRONT + 0.7), (0.25, 0.29, 1.61))
    plaque("iron", 3.65, 1.93, 0.24, 0.3, 0)
    plaque(accent, 3.42, 1.71, 0.2, 0.15, 0.16)
    plaque("ink", 2.98, 1.33, 0.15, 0.09, 0.25)
    icon_z = z + 0.31

    def icon(points):
        b.poly("gold", [(x, y + dy) for x, dy in points], icon_z, 0.08)

    if model == "inn":
        icon([(-0.54, -0.42), (0.27, -0.42), (0.38, 0.33), (-0.63, 0.33)])
        b.arc("gold", (0.28, y, icon_z - 0.01), 0.36, 0.13, 0.08, -pi / 2, pi / 2, 5)
        b.box("light", (-0.13, y + 0.35, icon_z + 0.02), (1.05, 0.14, 0.08))
    elif model == "forge":
        icon([(-0.41, -0.12), (0.49, -0.12), (0.75, 0.18), (0.62, 0.28), (-0.75, 0.28)])
        b.box("gold", (0, y - 0.25, icon_z - 0.01), (0.43, 0.27, 0.08))
        b.box("gold", (0, y - 0.39, icon_z + 0.01), (0.91, 0.13, 0.08))
    elif model == "shop":
        icon([(-0.55, -0.46), (0.55, -0.46), (0.42, 0.17), (-0.42, 0.17)])
        b.arc("gold", (0, y + 0.1, icon_z - 0.01), 0.31, 0.1, 0.08, 0, pi, 6)
        b.poly(
            "brass",
            [(0, y - 0.31), (0.15, y - 0.15), (0, y + 0.01), (-0.15, y - 0.15)],
            icon_z + 0.05,
            0.06,
        )
    elif model == "tower":
        icon([(0, -0.53), (0.21, 0), (0, 0.53), (-0.21, 0)])
        b.poly(
            "gold",
            [(-0.76, y), (0, y - 0.17), (0.76, y), (0, y + 0.17)],
            icon_z + 0.032,
            0.07,
        )
        b.poly(
            "light",
            [(0, y - 0.17), (0.16, y), (0, y + 0.17), (-0.16, y)],
            icon_z + 0.072,
            0.04,
        )

    if detail:
        for x in (-1.56, 1.56):
            b.box("brass", (x, y, z + 0.25), (0.13, 0.13, 0.08))


def _cross_section(b, material, left, right, outline, caps):
    """Extrude a YZ outline along X, with optional caps at the two ends."""
    n = len(outline)
    points = [(x, y, z) for x in (left, right) for y, z in outline]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    if caps[0]:
        faces.append(tuple(reversed(range(n))))
    if caps[1]:
        faces.append(tuple(range(n, 2 * n)))
    b.add(material, points, faces)


def awning_canopy(b, detail, accent):
    half = 3.65
    back = _FRONT - 0.035
    front = _FRONT + 3.1
    profile = [
        (9.4, back),
        (8.72, front),
        (8.25, front),
        (8.25, front - 0.085),
        (8.65, front - 0.085),
        (9.33, back),
    ]
    stripes = (7, 9, 11)[detail]
    for i in range(stripes):
        _cross_section(
            b,
            accent if i % 2 == 0 else "light",
            half * (2 * i / stripes - 1),
            half * (2 * (i + 1) / stripes - 1),
            profile,
            (i == 0, i == stripes - 1),
        )
    b.box("iron", (0, 8.58, front - 0.14), (2 * half, 0.1, 0.12))
    for x in (-3.38, 3.38):
        b.box("iron", (x, 8.3, _FRONT + 0.19), (0.31, 0.7, 0.44))
        _cross_section(
            b,
            "iron",
            x - 0.08,
            x + 0.08,
            [
                (8.06, _FRONT + 0.3),
                (8.2, _FRONT + 0.3),
                (8.59, front - 0.18),
                (8.49, front - 0.18),
            ],
            (True, True),
        )
        if detail:
            b.box("brass", (x, 8.17, _FRONT + 0.43), (0.13, 0.13, 0.08))


def chimney_stack(b, detail, model, pitch):
    x, z = 6.25, -4.4
    # Bury the base through the downhill roof edge and clear its uphill edge.
    low, high = {
        "inn": (24 + 1.5 * pitch, 24 + 3.8 * pitch),
        "forge": (12 + pitch * 0.95, 12 + pitch * 1.67),
        "shop": (12 + 1.5 * pitch, 12 + 3.8 * pitch),
        "tower": (13.35, 15),
    }[model]
    top = high + 2.25
    b.box("slate", (x, (low + top) / 2, z), (1.85, top - low, 1.78))
    b.box("iron", (x, high + 1.52, z), (2, 0.25, 1.93))
    b.box("ink", (x, top + 0.025, z), (1.56, 0.075, 1.48))
    for sign in (-1, 1):
        b.box("edge", (x + sign * 0.92, top + 0.15, z), (0.4, 0.42, 2.12))
        b.box("edge", (x, top + 0.15, z + sign * 0.87), (1.44, 0.42, 0.38))
    if detail:
        for dx, y, width in (
            (-0.31, 0.79, 0.86),
            (0.29, 0.54, 0.73),
            (-0.15, 0.29, 0.72),
        ):
            b.box("edge", (x + dx, high + y, z + 0.89), (width, 0.095, 0.06))


def _timber(b, detail):
    z = _FRONT + 0.12
    for side in (-1, 1):
        inner, outer = 4.12 * side, 8.16 * side
        for x in (inner, outer):
            b.box("tile", (x, 5.94, z), (0.42, 10.15, 0.38))
        for y in (1.12, 10.97):
            b.box("tile", (6.14 * side, y, z), (4.15, 0.44, 0.39))
        b.rod(
            "brass", (inner, 1.23, z + 0.08), (4.89 * side, 2.13, z + 0.08), 0.29, 0.24
        )
        b.rod(
            "brass", (outer, 9.63, z + 0.08), (7.02 * side, 10.94, z + 0.08), 0.32, 0.24
        )
        if detail:
            for x in (inner, outer):
                for y in (1.18, 10.87):
                    b.box("iron", (x, y, z + 0.235), (0.15, 0.15, 0.11))


def decorated(model, generator):
    """Add the optional facade parameters to a trade hall generator."""

    @limits(pane=LUMINOUS, pitch=Plan.limits["pitch"], accent=_ACCENTS)
    def trade(
        b,
        detail,
        pane="amber",
        pitch=1,
        sign=True,
        awning=False,
        chimney=False,
        timber=False,
        accent="red",
    ):
        for name, enabled in (
            ("sign", sign),
            ("awning", awning),
            ("chimney", chimney),
            ("timber", timber),
        ):
            if type(enabled) is not bool:
                raise ValueError(f"{name} must be a boolean")
        within(trade, accent=accent)
        generator(b, detail, pane=pane, pitch=pitch)
        if sign:
            _sign(b, detail, model, accent)
        if awning:
            awning_canopy(b, detail, accent)
        if chimney:
            chimney_stack(b, detail, model, pitch)
        if timber:
            _timber(b, detail)

    trade.__name__ = model
    trade.__doc__ = generator.__doc__
    return trade
