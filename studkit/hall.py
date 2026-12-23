"""A complete, parameterized hall assembled from a single floor plan."""

from .geometry import Build
from .parameters import LUMINOUS, limits, luminous
from .roof import roof
from .shell import DOOR_HEIGHT, FLOOR, SILL, Plan, mount, shell, wall_bays


def glass(w, detail, x, width, h, pane):
    half = min(3, width - 1.5) / 2
    top = h - 1.6
    mid = (top + SILL) / 2
    # Recessed luminous glass with a solid pointed spandrel.
    w.box(pane, (x, mid, -0.23), (2 * half, top - SILL, 0.12))
    for sign in (-1, 1):
        edge = x + sign * half
        w.poly("iron", [(edge, top - 1.5), (edge, top), (x, top)], -0.1, 0.12)
        w.box("iron", (edge, mid, 0), (0.22, top - SILL, 0.46))
        if detail:
            w.rod("brass", (edge, top - 1.5, 0.12), (x, top, 0.12), 0.17, 0.2)
    # Carry the mullion and crossbars through the pane to the interior reveal.
    w.box("iron", (x, mid, -0.21), (0.16, top - SILL, 0.42))
    w.box("edge", (x, SILL, 0.06), (half * 2 + 0.54, 0.26, 0.66))
    if detail:
        w.box("iron", (x, mid + 0.45, -0.135), (half * 2, 0.17, 0.65))
    if detail == 2:
        w.box("brass", (x, SILL - 0.23, 0.02), (half * 2 + 0.25, 0.13, 0.54))
        w.box("iron", (x, mid - 1.05, -0.135), (half * 2, 0.12, 0.65))


def entrance(w, detail, h):
    lintel = FLOOR + DOOR_HEIGHT
    for side in (-1, 1):
        x = side * 2.9
        w.box("iron", (x, 4.2, 0.08), (0.68, 7.9, 1.36))
        for y in (0.7, 7.48):
            w.box("brass", (x, y, 0.08), (0.79, 0.35, 1.45))
        peak = min(h - 0.28, 10.7)
        w.rod("iron", (0, peak, 0.32), (side * 3.75, 8.17, 0.32), 0.48, 1.85)
        if detail:
            w.rod("gold", (0, peak, 1.27), (side * 3.75, 8.17, 1.27), 0.13, 0.12)
            w.box("brass", (x, 5.1, 0.85), (0.34, 1.16, 0.32))
            w.gem("amber", (x, 5.12, 1.13), 0.29, 0.63)
    w.box("iron", (0, lintel + 0.26, 0.12), (6.55, 0.52, 1.23))
    w.gem("gold", (0, lintel + 0.92, 0.83), 0.54, 0.77)


def facades(b, detail, plan, pane, level=0):
    h = plan.eaves
    elevation = level * h
    for side, span, plane, count in plan.walls():
        wall = Build("trim", b.glow)
        for x, stride in wall_bays(span, count):
            if plan.has_door(level, side, x):
                entrance(wall, detail, h)
            else:
                glass(wall, detail, x, stride, h, pane)
                wall.box("iron", (x, 0.69, 0.03), (stride, 0.88, 0.65))
            if detail and x + stride / 2 < span / 2 - 0.01:
                wall.box("iron", (x + stride / 2, h / 2, 0.02), (0.28, h - 0.5, 0.55))
        wall.box("iron", (0, h - 0.42, 0), (span, 0.8, 0.9))
        if detail:
            wall.box("brass", (0, h - 0.8, 0.02), (span, 0.12, 0.95))
        if side == 0 and level and plan.balcony:
            front_balcony(wall, detail)
        mount(b, wall, side, plane, elevation)
    for i in (-1, 1):
        for j in (-1, 1):
            x = i * (plan.width / 2 - 0.15)
            z = j * (plan.depth / 2 - 0.15)
            b.box("iron", (x, elevation + h / 2, z), (1, h, 1))
            if detail:
                for y in (0.95, h - 1.25):
                    b.box("edge", (x, elevation + y, z), (1.32, 0.5, 1.32))


def balcony_deck(wall):
    wall.box("tile", (0, FLOOR - 0.2, 1.5), (7.5, 0.4, 4))


def balcony_rails():
    """Handrails along both sides and the front, relative to the facade."""
    edge_x, front_z, rear_z = 3.5, 3.25, 0.1
    for sign in (-1, 1):
        yield (
            (sign * edge_x, FLOOR + 2.85, (rear_z + front_z) / 2),
            (0.27, 0.25, front_z - rear_z),
        )
    yield (0, FLOOR + 2.85, front_z), (2 * edge_x + 0.27, 0.25, 0.27)


def front_balcony(wall, detail):
    balcony_deck(wall)
    *sides, front = balcony_rails()
    for sign in (-1, 1):
        rail, size = sides[sign > 0]
        x = rail[0]
        # Connect the landing to the wall with a pair of tapered corbels.
        wall.box("iron", (x, -0.65, 0.35), (0.46, 1.3, 0.9))
        wall.box("iron", (x, -0.22, 1.12), (0.46, 0.55, 1.6))
        wall.box("iron", rail, size)
        for z in (0.1, 0.89, 1.68, 2.46, 3.25):
            wall.box("iron", (x, FLOOR + 1.425, z), (0.22, 2.85, 0.22))
    wall.box("iron", *front)
    for x in (-2.625, -1.75, -0.875, 0, 0.875, 1.75, 2.625):
        wall.box("iron", (x, FLOOR + 1.425, 3.25), (0.18, 2.85, 0.18))
    if detail:
        wall.box("brass", (0, -0.04, 3.44), (7.55, 0.16, 0.15))


def study_table(b, detail, plan):
    # Placed in the rear half, with a clear path from the entrance.
    z = -plan.depth / 4
    b.box("tile", (0, 3.2, z), (6, 0.38, 3.4))
    b.box("brass", (0, 2.93, z), (5.8, 0.16, 3.2))
    for x in (-2.4, 2.4):
        for dz in (-1.1, 1.1):
            b.box("iron", (x, 1.56, z + dz), (0.38, 2.62, 0.38))
    b.box("light", (0, 3.425, z), (4.5, 0.07, 2.5))
    if detail:
        for x in (-2.25, 2.25):
            b.box("gold", (x, 3.51, z), (0.2, 0.23, 2.64))
        for x, dz in ((-1, 0.25), (0, -0.43), (1.23, 0.39)):
            b.gem("violet", (x, 3.7, z + dz), 0.18, 0.25)


def side_bench(b, detail, plan, sign):
    x = sign * (plan.width / 2 - 2)
    b.box("tile", (x, 1.74, 0), (1.34, 0.24, plan.depth * 0.52))
    for shift in (-1, 1):
        b.box("iron", (x, 0.94, shift * plan.depth * 0.2), (1.1, 1.38, 0.32))
    if detail == 2:
        b.box("brass", (x + sign * 0.58, 2.45, 0), (0.18, 1.4, plan.depth * 0.52))


def furnishings(b, detail, plan):
    study_table(b, detail, plan)
    for sign in (-1, 1):
        side_bench(b, detail, plan, sign)


@limits(**Plan.limits, pane=LUMINOUS)
def hall(
    b,
    detail,
    bays=3,
    depth=16,
    eaves=12,
    pitch=1,
    spire=False,
    furnished=False,
    pane="amber",
    floors=1,
    balcony=False,
):
    """A hall with a door, windows, a pitched roof and optional furniture."""
    plan = Plan(bays, depth, eaves, pitch, floors, balcony)
    if type(spire) is not bool or type(furnished) is not bool:
        raise ValueError("spire and furnished must be booleans")
    luminous(b, pane)
    shell(b, plan)
    for level in range(plan.floors):
        facades(b, detail, plan, pane, level)
    roof(b, detail, plan.width, depth, plan.roof_base, pitch, spire)
    if furnished:
        furnishings(b, detail, plan)
