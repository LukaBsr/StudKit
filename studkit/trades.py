"""Street-scale buildings sharing the hall's ground plan and entrance."""

from .geometry import Build
from .hall import facades
from .roof import roof
from .shell import FLOOR, Plan, mount, shell, story_walls

EAVES = 12
ROOF_WIDTH = 17.75
HIP = (9.45, EAVES, 8.45)
TOWER_RING = (4.75, 15.2, 4.75)


def _plan(b, pane, pitch):
    if pane not in b.glow:
        raise ValueError("pane must be a luminous palette key")
    return Plan(eaves=EAVES, pitch=pitch)


def _ground(b, detail, plan, pane):
    shell(b, plan)
    facades(b, detail, plan, pane)


def _hip(b, material, lower, upper):
    """Connect two rectangular horizontal rings with outward-facing panels."""
    points = [
        (sx * x, y, sz * z)
        for x, y, z in (lower, upper)
        for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]
    b.add(
        material,
        points,
        [(0, 1, 2, 3), (7, 6, 5, 4)]
        + [(j, i, i + 4, j + 4) for i in range(4) for j in [(i + 1) % 4]],
    )


def _counter(b, width, z, trim):
    b.box("tile", (0, 1.925, z), (width, 3.35, 1.45))
    b.box("edge", (0, 3.65, z), (width + 0.3, 0.3, 1.85))
    b.box("iron", (0, 0.52, z), (width + 0.12, 0.45, 1.52))
    b.box(trim, (0, 2.67, z + 0.75), (width - 0.35, 0.15, 0.12))


# The upper deck leaves a longitudinal stairwell along the right wall.
INN_GALLERY = (
    ((-2.25, 12.125, 0), (12.5, 0.25, 15)),
    ((8.125, 12.125, 0), (0.75, 0.25, 15)),
    ((5.875, 12.125, -6.625), (3.75, 0.25, 1.75)),
    ((5.875, 12.125, 6.875), (3.75, 0.25, 1.25)),
)
INN_RAILS = (
    ((3.9, 15.05, 0.375), (0.24, 0.22, 11.75)),
    ((5.875, 15.05, 6.32), (3.75, 0.22, 0.24)),
)
INN_BALCONY = (0, 12.02, 8.67), (7.4, 0.46, 2.36)
INN_BALCONY_RAILS = (
    ((-3.54, 15.05, 8.82), (0.24, 0.24, 1.7)),
    ((3.54, 15.05, 8.82), (0.24, 0.24, 1.7)),
    ((0, 15.05, 9.65), (7.32, 0.24, 0.24)),
)


def inn_steps():
    for step in range(16):
        height = (step + 1) * 0.75
        z = 5.875 - step * 0.75
        yield (5.875, FLOOR + height / 2, z), (3.75, height, 0.75)


def _inn_stairs(b, detail):
    for deck in INN_GALLERY:
        b.box("tile", *deck)
    for (x, y, z), size in inn_steps():
        b.box("slate", (x, y, z), size)
        if detail:
            top = FLOOR + size[1]
            b.box("edge", (x, top - 0.08, z + 0.37), (3.64, 0.16, 0.1))
    for rail in INN_RAILS:
        b.box("iron", *rail)
    for x in (4.38, 5.38, 6.38, 7.38):
        b.box("iron", (x, 13.65, 6.32), (0.19, 2.8, 0.19))
    for z in (-5.35, -3.1, -0.85, 1.4, 3.65, 6.1):
        b.box("iron", (3.9, 13.65, z), (0.19, 2.8, 0.19))


def _inn_balcony(b, detail):
    b.box("tile", *INN_BALCONY)
    *sides, front = INN_BALCONY_RAILS
    for rail, size in sides:
        x = rail[0]
        b.box("iron", rail, size)
        for z in (8, 8.85, 9.65):
            b.box("iron", (x, 13.65, z), (0.2, 2.8, 0.2))
        b.box("slate", (x, 11.55, 8.2), (0.52, 0.55, 1.25))
    b.box("iron", *front)
    for x in (-2.65, -1.77, -0.88, 0, 0.88, 1.77, 2.65):
        b.box("iron", (x, 13.65, 9.65), (0.19, 2.8, 0.19))
    if detail:
        b.box("gold", (0, 15.19, 9.65), (7.32, 0.08, 0.25))


INN_TABLES = ((-5.8, 0.5), (-5.3, -3.55))


def inn_table(b, x, z):
    b.lathe("iron", (x, FLOOR, z), [(0, 0.72), (2.1, 0.31)], 6)
    b.lathe("tile", (x, 2.35, z), [(0, 1.14), (0.26, 1.14)], 8)
    for dz in (-1.5, 1.5):
        b.lathe("iron", (x, FLOOR, z + dz), [(0, 0.42), (1.1, 0.36)], 6)
        b.lathe("brass", (x, 1.35, z + dz), [(0, 0.53), (0.16, 0.53)], 6)


def inn_counter(b):
    _counter(b, 7, -4.7, "gold")


def inn_plan(pitch=1):
    return Plan(eaves=EAVES, pitch=pitch, floors=2, balcony=True)


def inn(b, detail, pane="amber", pitch=1):
    """Two stories, a guest gallery, public seating, and a rear service bar."""
    plan = _plan(b, pane, pitch)
    _ground(b, detail, plan, pane)
    story_walls(b, inn_plan(pitch), 1, EAVES)
    facade = Build("upper", b.glow)
    facades(facade, detail, plan, pane)
    mount(b, facade, 0, 0, EAVES)
    _inn_stairs(b, detail)
    _inn_balcony(b, detail)
    roof(b, detail, ROOF_WIDTH, plan.depth, EAVES * 2, pitch)
    inn_counter(b)
    for x, z in INN_TABLES:
        inn_table(b, x, z)


def anvil(b, detail):
    x, z = -4.8, -2.5
    b.lathe("tile", (x, FLOOR, z), [(0, 0.94), (1.95, 0.79)], 8)
    b.box("iron", (x, 2.3, z), (1.68, 0.24, 1.12))
    b.box("iron", (x, 2.61, z), (0.82, 0.42, 0.77))
    b.poly(
        "edge",
        [
            (x - 1.65, 3.01),
            (x - 0.86, 2.74),
            (x + 0.95, 2.74),
            (x + 0.95, 3.19),
            (x - 1.62, 3.19),
        ],
        z,
        0.91,
    )
    if detail:
        b.box("brass", (x, 1.87, z), (1.65, 0.14, 1.69))


def hearth(b, detail):
    x, z = 4.8, -5.6
    b.box("slate", (x, 0.68, z), (4.4, 0.86, 3.15))
    b.box("iron", (x, 2.07, z - 1.29), (4, 2, 0.5))
    for dx in (-1.6, 1.6):
        b.box("slate", (x + dx, 2.12, z), (0.78, 2.08, 2.7))
    b.box("slate", (x, 3.55, z), (4.15, 0.86, 2.87))
    b.box("ember", (x, 1.2, z - 0.22), (2.3, 0.24, 1.85))
    if detail:
        for dx in (-0.74, 0, 0.74):
            b.box("iron", (x + dx, 1.51, z + 0.63), (0.15, 0.72, 0.15))
        b.box("brass", (x, 3.92, z + 1.48), (3.76, 0.14, 0.19))


def forge_ridge(pitch):
    return 3.8, EAVES + 2.6 * pitch, 0.42


def forge(b, detail, pane="amber", pitch=1):
    """A low hipped roof shelters an anvil and recessed glowing hearth."""
    plan = _plan(b, pane, pitch)
    _ground(b, detail, plan, pane)
    _hip(b, "tile", HIP, forge_ridge(pitch))
    b.box("iron", (0, EAVES + 2.6 * pitch, 0), (7.8, 0.34, 1.02))
    for z in (-8.42, 8.42):
        b.box("iron", (0, EAVES, z), (19.16, 0.4, 0.34))
    anvil(b, detail)
    hearth(b, detail)


def shop_counter(b):
    _counter(b, 7.3, -3.9, "purple")


STOCK_X = (-5.9, 5.9)


def stock(b, x):
    b.box("iron", (x, 2.8, -6.4), (4.5, 5.1, 0.42))
    for shelf in (0.65, 2.4, 4.15):
        b.box("tile", (x, shelf, -5.79), (4.45, 0.24, 1.35))
        for dx, width, height in ((-1.05, 0.79, 0.53), (0.67, 1.31, 0.62)):
            b.box(
                "brass",
                (x + dx, shelf + 0.12 + height / 2, -5.79),
                (width, height, 0.9),
            )


def shop(b, detail, pane="amber", pitch=1):
    """A raised display front, customer counter, and rear stock shelves."""
    plan = _plan(b, pane, pitch)
    _ground(b, detail, plan, pane)
    roof(b, detail, ROOF_WIDTH, plan.depth, EAVES, pitch)
    shop_counter(b)
    for x in STOCK_X:
        b.box("iron", (x, 2.07, 8.17), (4.6, 0.39, 0.78))
        b.box("purple", (x, 2.07, 8.58), (4.4, 0.16, 0.1))
        stock(b, x)
    if detail:
        for x in (-2.75, 2.75):
            b.gem("violet", (x, 4.12, -3.9), 0.23, 0.31)


def tower_shaft(b, detail=0, pane="amber"):
    b.box("edge", (0, TOWER_RING[1], 0), (9.6, 0.43, 9.6))
    for side in range(4):
        wall = Build("shaft", b.glow)
        wall.box("slate", (0, 17.1, -0.24), (8.3, 3.65, 0.55))
        wall.box("slate", (0, 22.54, -0.24), (8.3, 1.34, 0.55))
        for x in (-2.35, 2.35):
            wall.box("slate", (x, 20.48, -0.24), (3.6, 3.35, 0.55))
        wall.box(pane, (0, 20.5, -0.3), (1.1, 3.22, 0.12))
        wall.box("iron", (0, 19.05, 0.11), (1.44, 0.28, 0.53))
        if detail:
            wall.box("gold", (0, 20.58, 0.03), (1.1, 0.12, 0.3))
        mount(b, wall, side, 4.15)


def tower_crown(b, detail=0):
    b.box("iron", (0, 23.45, 0), (9.25, 0.82, 9.25))
    b.box("brass", (0, 23.87, 0), (9.82, 0.27, 9.82))
    for side in range(4):
        parapet = Build("parapet")
        parapet.box("slate", (0, 24.36, 0), (9.46, 0.72, 0.5))
        for x in (-3.7, -1.25, 1.25, 3.7):
            parapet.box("slate", (x, 25.14, 0), (1.06, 0.9, 0.68))
            if detail:
                parapet.box("edge", (x, 25.65, 0), (1.19, 0.17, 0.8))
        mount(b, parapet, side, 4.49)


def tower_lantern(b, pitch):
    for x in (-2.32, 2.32):
        for z in (-2.32, 2.32):
            b.box("iron", (x, 25.13, z), (0.34, 2.45, 0.34))
    rise = 3.3 * pitch
    _hip(b, "tile", (2.76, 26.25, 2.76), (0.12, 26.25 + rise, 0.12))
    b.gem("gold", (0, 26.65 + rise, 0), 0.27, 0.42)


def brazier(b, pane="amber"):
    b.box("tile", (0, 0.46, -4.35), (5.8, 0.42, 4))
    b.lathe("slate", (0, 0.67, -4.35), [(0, 1.23), (0.5, 0.97), (2.65, 0.75)], 8)
    b.lathe("brass", (0, 3.3, -4.35), [(0, 0.88), (0.21, 1.15)], 8)
    b.gem(pane, (0, 4.15, -4.35), 0.62, 0.64)


def tower(b, detail, pane="amber", pitch=1):
    """A gatekeeper room below a recessed lantern shaft and crenellated crown."""
    plan = _plan(b, pane, pitch)
    _ground(b, detail, plan, pane)
    _hip(b, "tile", HIP, TOWER_RING)
    tower_shaft(b, detail, pane)
    tower_crown(b, detail)
    tower_lantern(b, pitch)
    brazier(b, pane)


TRADES = {"inn": inn, "forge": forge, "shop": shop, "tower": tower}
