"""Expand a furnished lodge into ordinary scene components."""

import inspect
from random import Random

from .hall import facades
from .parameters import (
    LUMINOUS,
    SEEDS,
    accepted,
    is_open,
    limits,
    luminous,
    signature,
    within,
)
from .roof import roof
from .shell import Plan, story_walls

# Interior name of each trade, with the furniture that the compact ones add.
INTERIORS = {
    "inn": ("tavern", ()),
    "shop": ("retail", ("barrel", "shelf")),
    "forge": ("workshop", ("barrel", "barrel")),
    "tower": ("guard", ("chair", "shelf")),
}


@limits(bedrooms=range(1, 4), pane=LUMINOUS, pitch=Plan.limits["pitch"])
def lodge(b, detail, bedrooms=3, pane="amber", pitch=0.8):
    """A large two-story inn shell with stairs and upstairs bedrooms."""
    within(lodge, bedrooms=bedrooms)
    luminous(b, pane)
    plan = Plan(bays=5, depth=26, floors=2, pitch=pitch)
    for level in range(2):
        story_walls(b, plan, level, level * 12)
        facades(b, detail, plan, pane, level)
    roof(b, detail, 30, 26, 24, pitch, True)
    for name, material, center, size in structure(bedrooms):
        b.box(material, center, size)
    # A runner leading to the bar and brass border strips.
    b.box("red", (0, 0.27, 4), (5, 0.04, 17))
    for side in (-1, 1):
        b.box("gold", (side * 2.35, 0.3, 4), (0.1, 0.025, 17))
    for x in (-7, 0, 7):
        b.box("iron", (x, 11.6, 0), (0.38, 0.6, 25))
        if x != 7:
            b.box("brass", (x, 10.6, 2), (0.16, 1.5, 0.16))
            b.lathe("amber", (x, 9.3, 2), [(0, 0.36), (0.55, 0.65), (1, 0.36)], 8)
            b.box("iron", (x, 9.3, 2), (1, 0.14, 1))


def structure(bedrooms):
    yield "floor", "iron", (0, 0.125, 0), (30.6, 0.25, 26.6)
    # The 5 x 12 opening is exactly the footprint of the stair flight.
    yield "gallery", "tile", (-3.25, 12.125, 0), (22.5, 0.25, 25)
    yield "gallery", "tile", (13.75, 12.125, 0), (1.5, 0.25, 25)
    yield "gallery", "tile", (10.5, 12.125, -8.75), (5, 0.25, 7.5)
    yield "landing", "tile", (10.5, 12.125, 9.75), (5, 0.25, 5.5)
    for i in range(16):
        h = 0.75 * (i + 1)
        yield "step", "slate", (10.5, 0.25 + h / 2, -4.625 + i * 0.75), (5, h, 0.75)
    for x in (7.9, 13.1):
        yield "balustrade", "tile", (x, 13.6, 1), (0.2, 2.7, 12)
        yield "rail", "brass", (x, 15, 1), (0.26, 0.12, 12)
    yield "balustrade", "tile", (10.5, 13.6, -5.1), (5, 2.7, 0.2)
    yield "rail", "brass", (10.5, 15, -5.1), (5, 0.12, 0.26)
    width = 21 / bedrooms
    for i in range(bedrooms):
        left = -14.5 + i * width
        if i:
            yield "partition", "slate", (left, 18, -7.5), (0.25, 12, 10)
        wing = (width - 4) / 2
        for sign in (-1, 1):
            x = left + width / 2 + sign * (2 + wing / 2)
            yield "jamb", "tile", (x, 18, -2.5), (wing, 12, 0.3)
        yield "lintel", "tile", (left + width / 2, 22, -2.5), (4, 4, 0.3)
    yield "partition", "slate", (6.5, 18, -7.5), (0.3, 12, 10)


@limits(
    floors=[2],
    stairs=["automatic"],
    seed=SEEDS,
    interior=["tavern"],
    furniture=["medieval"],
    **lodge.limits,
)
def tavern(
    *,
    floors=2,
    stairs="automatic",
    bedrooms=3,
    seed=0,
    interior="tavern",
    furniture="medieval",
    pane="amber",
    pitch=0.8,
):
    within(
        tavern,
        stairs=stairs,
        floors=floors,
        interior=interior,
        furniture=furniture,
        seed=seed,
        bedrooms=bedrooms,
    )
    rng = Random(seed)
    parts = [
        dict(model="lodge", params=dict(bedrooms=bedrooms, pane=pane, pitch=pitch))
    ]

    def add(model, x, z, turn=0, y=0.25):
        accent = ("red", "purple", "tile", "slate")[int(rng.random() * 4)]
        parts.append(
            dict(
                model=model,
                at=[round(x, 6), y, round(z, 6)],
                rotate=turn,
                params={"accent": accent},
            )
        )

    add("counter", 0, -6)
    for x in (-3, 3):
        add("shelf", x, -11.5)
    for z in (-10, -7):
        add("barrel", -12, z)
    for x, z in [(-8, -2), (-8, 6), (5, 6)]:
        add("table", x, z)
        for side in (-1, 1):
            add("chair", x, z + side * 2.4, 180 if side == 1 else 0)
    width = 21 / bedrooms
    for i in range(bedrooms):
        x = -14.5 + width * (i + 0.5)
        side = 1 if rng.random() < 0.5 else -1
        add("bed", x + side * (width / 2 - 1.85), -9, y=12.25)
        add("chair", x - side * (width / 2 - 1.25), -10, y=12.25)
    return parts


@limits(seed=SEEDS)
def furnish(model, interior, seed=0, **params):
    """Expand trade scenes without changing the existing bare building API."""
    if model == "inn":
        return tavern(interior=interior, seed=seed, **params)
    name, furniture = INTERIORS.get(model, (None, ()))
    if name is None or name != interior:
        raise ValueError(
            f"interior of {model} must be {name}" if name else "expected a trade"
        )
    within(furnish, seed=seed)
    parts = [dict(model=model, params=params)]
    side = 1 if Random(seed).random() < 0.5 else -1
    for item, x in zip(furniture, (-6, 6), strict=True):
        parts.append(
            dict(
                model=item,
                at=[side * x, 0.25, 3],
                rotate=-90 * side if x > 0 else 90 * side,
            )
        )
    return parts


def furnished(model, generator):
    """Return the signature of furnish for one trade, or None if it is unknown."""
    if model == "inn":
        options = signature(tavern)
        names = accepted(options)
    else:
        options = signature(generator)
        if options is None:
            return None
        names = accepted(options, 2)
        names.update(accepted(signature(furnish), 1))
        names["interior"] = names["interior"].replace(default=INTERIORS[model][0])
    keyword = inspect.Parameter.KEYWORD_ONLY
    result = [inspect.Parameter("model", inspect.Parameter.POSITIONAL_ONLY)]
    result += [p.replace(kind=keyword) for p in names.values()]
    if is_open(options):
        result.append(inspect.Parameter("others", inspect.Parameter.VAR_KEYWORD))
    return inspect.Signature(result)
