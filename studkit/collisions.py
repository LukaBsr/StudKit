"""Axis-aligned collision proxies in local stud coordinates."""

from math import ceil, pi

from . import desert, trades
from .architecture import BAY_WIDTH, CROWN, RADIUS, SPRING, THICKNESS, column
from .facade import awning_canopy, chimney_stack
from .furniture import SIZES
from .geometry import Build
from .hall import balcony_deck, balcony_rails, side_bench, study_table
from .interior import structure
from .roof import LANTERN, lantern
from .shell import DOOR_HEIGHT, DOOR_WIDTH, FLOOR, Plan, mount, slab
from .street import flight

ROOF_STEP = 4
# Pieces without an opening. One box encloses the generated geometry.
CLOSED = ("block", "road", "plaza", "bench", "streetlamp", "column", "window")


def bounds(b):
    """Return the center and size of everything drawn so far."""
    low, high = zip(
        *((min(axis), max(axis)) for axis in zip(*(p for g in b.groups for p in g[0])))
    )
    return (
        tuple((a + z) / 2 for a, z in zip(low, high)),
        tuple(z - a for a, z in zip(low, high)),
    )


def hull(draw, *args):
    """Enclose one generated detail, without repeating its measurements."""
    b = Build("hull")
    draw(b, *args)
    return bounds(b)


def mounted(plan, side, center, size):
    """Place a box given in the coordinates of one outward-facing wall."""
    plane = next(plane for i, _, plane, _ in plan.walls() if i == side)
    return faced(side, plane, center, size)


def faced(side, plane, center, size):
    def draw(b):
        wall = Build("wall")
        wall.box("slate", center, size)
        mount(b, wall, side, plane)

    return hull(draw)


def guard(rail, floor):
    """Close the gaps between balusters, from the floor to the handrail."""
    (x, y, z), (w, h, d) = rail
    top = y + h / 2
    return (x, (floor + top) / 2, z), (w, top - floor, d)


def walls(plan):
    """Keep windows solid and leave the door of each storey open."""
    top = plan.roof_base
    for side, span, _, _ in plan.walls():
        doors = [i for i in range(plan.floors) if plan.has_door(i, side, 0)]
        if not doors:
            yield (
                "wall" if side % 2 else "rear",
                *mounted(plan, side, (0, top / 2, -0.25), (span, top, 0.5)),
            )
            continue
        width = (span - DOOR_WIDTH) / 2
        for sign in (-1, 1):
            x = sign * (DOOR_WIDTH + width) / 2
            yield (
                "facade",
                *mounted(plan, side, (x, top / 2, -0.25), (width, top, 0.5)),
            )
        for level, above in zip(doors, [*doors[1:], plan.floors]):
            low = level * plan.eaves + FLOOR + DOOR_HEIGHT
            high = above * plan.eaves
            yield (
                "lintel",
                *mounted(
                    plan,
                    side,
                    (0, (low + high) / 2, -0.25),
                    (DOOR_WIDTH, high - low, 0.5),
                ),
            )


def slopes(lower, upper):
    """Approximate a pitched roof with solid layers at most four studs tall.

    The lowest layer covers the whole footprint so that no gap opens above the
    walls. The others follow the slope at mid height.
    """
    count = ceil((upper[1] - lower[1]) / ROOF_STEP)
    step = (upper[1] - lower[1]) / count
    for i in range(count):
        t = (i + 0.5) / count if i else 0
        w, d = (2 * (a + t * (z - a)) for a, z in zip(lower[::2], upper[::2]))
        yield "roof", (0, lower[1] + (i + 0.5) * step, 0), (w, step, d)


def gable(width, depth, eaves, pitch):
    half = width / 2
    return slopes((half, eaves, depth / 2), (0, eaves + half * pitch, depth / 2))


def _hall(
    bays=3,
    depth=16,
    eaves=12,
    pitch=1,
    spire=False,
    furnished=False,
    floors=1,
    balcony=False,
    **_,
):
    plan = Plan(bays, depth, eaves, pitch, floors, balcony)
    for level in range(floors):
        yield "floor", *slab(plan, level)
        if level and balcony:
            (x, y, z), size = hull(balcony_deck)
            y += level * eaves
            yield "balcony", (x, y, z + depth / 2), size
            for rail in balcony_rails():
                (x, y, z), size = guard(rail, FLOOR)
                yield "balustrade", (x, y + level * eaves, z + depth / 2), size
    yield from walls(plan)
    yield from gable(plan.width, depth, plan.roof_base, pitch)
    if spire:
        peak = plan.roof_base + plan.width / 2 * pitch
        yield "spire", *hull(lantern, 0, peak, depth * LANTERN)
    if furnished:
        yield "table", *hull(study_table, 0, plan)
        for sign in (-1, 1):
            yield "bench", *hull(side_bench, 0, plan, sign)


def _inn():
    for box in trades.INN_GALLERY:
        yield "gallery", *box
    steps = list(trades.inn_steps())
    for box in steps:
        yield "step", *box
    yield "balcony", *trades.INN_BALCONY
    # The visible side rail leaves two studs to step off the flight. Its box
    # stops at the top step, level with the gallery, for a more forgiving exit.
    ((x, y, z), (w, h, d)), *rails = (*trades.INN_RAILS, *trades.INN_BALCONY_RAILS)
    (_, _, top), (_, _, tread) = steps[-1]
    rear, front = top + tread / 2, z + d / 2
    rails.append(((x, y, (rear + front) / 2), (w, h, front - rear)))
    for rail in rails:
        yield "balustrade", *guard(rail, trades.EAVES + FLOOR)
    yield "counter", *hull(trades.inn_counter)
    for x, z in trades.INN_TABLES:
        yield "table", *hull(trades.inn_table, x, z)


def _trade(model, pitch=1, awning=False, chimney=False, **_):
    plan = trades.inn_plan(pitch) if model == "inn" else Plan(eaves=trades.EAVES)
    yield "floor", *slab(plan, 0)
    yield from walls(plan)
    if model in ("inn", "shop"):
        yield from gable(trades.ROOF_WIDTH, plan.depth, plan.roof_base, pitch)
    if model == "inn":
        yield from _inn()
    elif model == "forge":
        yield from slopes(trades.HIP, trades.forge_ridge(pitch))
        yield "anvil", *hull(trades.anvil, 0)
        yield "hearth", *hull(trades.hearth, 0)
    elif model == "shop":
        yield "counter", *hull(trades.shop_counter)
        for x in trades.STOCK_X:
            yield "shelf", *hull(trades.stock, x)
    else:
        yield from slopes(trades.HIP, trades.TOWER_RING)
        yield "shaft", *hull(trades.tower_shaft)
        yield "crown", *hull(trades.tower_crown)
        yield "spire", *hull(trades.tower_lantern, pitch)
        yield "brazier", *hull(trades.brazier)
    if awning:
        yield "awning", *hull(awning_canopy, 0, "red")
    if chimney:
        yield "chimney", *hull(chimney_stack, 0, model, pitch)


def _stairs(width=8, **run):
    for front, back, top in flight(**run):
        yield "step", (0, top / 2, (front + back) / 2), (width, top, back - front)


def _arches(model, built, bays=1):
    """Piers with one beam above the inner crown. The haunches stay open."""
    center, size = bounds(built)
    width = BAY_WIDTH * bays
    top = CROWN if model == "arch" else center[1] + size[1] / 2
    low = SPRING + RADIUS - THICKNESS
    # Arcade spandrels fill the wall above each pier up to the cornice.
    rise = SPRING if model == "arch" else low
    _, (w, _, d) = hull(column, 0)
    for i in range(bays + 1):
        yield "pier", (i * BAY_WIDTH - width / 2, rise / 2, 0), (w, rise, d)
    span = width if model == "arch" else size[0]
    yield "lintel", (0, (low + top) / 2, 0), (span, top - low, size[2])


def _lodge(bedrooms):
    for name, _, center, size in structure(bedrooms):
        yield name, center, size
    for side in (-1, 1):
        yield "wall", (14.75 * side, 12, 0), (0.5, 24, 25)
        yield "facade", (8.75 * side, 12, 12.75), (12.5, 24, 0.5)
    yield "rear", (0, 12, -12.75), (30, 24, 0.5)
    yield "lintel", (0, 15.875, 12.75), (5, 16.25, 0.5)


def _battered(block, slab=True):
    """Follow one leaning volume with boxes set at the middle of each layer.

    The layers end at the door head and, below a gap in the parapet, at the roof.
    """
    (x, y, z), (width, depth), roof, openings, floor = block
    head, top = floor + DOOR_HEIGHT, roof + desert.PARAPET + 0.34

    def lean(low, high):
        return desert.BATTER * (low + high) / 2

    if floor:
        yield "floor", (x, floor / 2, z), (width + 0.7, floor, depth + 0.7)
    for side, name in enumerate(("facade", "wall", "rear", "wall")):
        span, plane = (depth, width / 2) if side % 2 else (width, depth / 2)
        doors, gaps = (
            [(o.x, o.width) for o in openings if o.side == side and o.kind in kinds]
            for kinds in (("door", "passage"), ("gap",))
        )
        layers = [(0, head, doors, name)]
        if gaps:
            layers += [(head, roof, (), name), (roof, top, gaps, "parapet")]
        else:
            layers.append((head, top, (), "lintel" if doors else name))
        for low, high, cuts, label in layers:
            inward = lean(low, high)
            shrink = 1 - 2 * inward / span
            for middle, length in desert.runs(span, cuts):
                (dx, dy, dz), size = faced(
                    side,
                    plane - inward,
                    (middle * shrink, (low + high) / 2, -desert.WALL / 2),
                    (length * shrink, high - low, desert.WALL),
                )
                yield label, (x + dx, y + dy, z + dz), size
    if slab:
        inset = 2 * lean(roof, roof) + desert.WALL
        yield "roof", (x, y + roof - 0.25, z), (width - inset, 0.5, depth - inset)


def _adobe(storeys=2, width=18, stairs=True, shade=False, **_):
    blocks = desert.adobe_blocks(storeys, width, stairs)
    for block in blocks:
        yield from _battered(block)
    ground = blocks[0]
    yield "divan", *hull(desert.divan, ground.at[0], ground.size[0])
    if stairs:
        run = desert.adobe_stair(width, ground)
        for name, boxes in zip(("step", "balustrade"), desert.outside_stair(*run)):
            for box in boxes:
                yield name, *box
    if shade:
        # Its thin posts stay passable, since they stand next to the upper door.
        shade = desert.adobe_shade(blocks)
        line = desert.awning_line(0, shade)
        yield "awning", *hull(desert.cloth, 0, "red", shade.at[0], shade.width, line)


def _ring(name, low, high, outer, inner):
    """Close a square around an opening, given two half widths or half sizes."""
    (a, c), (i, j) = outer, inner
    y, h = (low + high) / 2, high - low
    for sign in (-1, 1):
        yield name, (sign * (a + i) / 2, y, 0), (a - i, h, 2 * c)
        yield name, (0, y, sign * (c + j) / 2), (2 * i, h, c - j)


def _dome(width=18, rise=1, **_):
    """Keep the hall open into the drum and the lower part of the dome."""
    block = desert.dome_block(width)
    roof = block.roof
    yield from _battered(block, slab=False)
    half, _, top, back, front = desert.PORTAL
    z, deep = (back + front) / 2, front - back
    head = FLOOR + DOOR_HEIGHT
    jamb = half - DOOR_WIDTH / 2
    for sign in (-1, 1):
        x = sign * (half - jamb / 2)
        yield "portal", (x, (FLOOR + head) / 2, z), (jamb, head - FLOOR, deep)
    yield "portal", (0, (head + top) / 2, z), (2 * half, top - head, deep)
    # A square of the same area stands for each round or octagonal ring.
    height, *radii = desert.DRUM
    outer, inner = (r * pi**0.5 / 2 for r in radii)
    reach = [s / 2 - desert.BATTER * roof - 0.5 for s in block.size]
    yield from _ring("roof", roof - 0.5, roof, reach, (inner, inner))
    yield from _ring("drum", roof, roof + height, (outer, outer), (inner, inner))
    base, radius = roof + height, desert.SHELL[0]
    crown = desert.dome_profile(radius, rise, 1)[-1][0]
    count = ceil(crown / 3)
    step = crown / count
    halves = [
        desert.dome_radius(radius, rise, (i + 0.5) * step) * pi**0.5 / 2
        for i in range(count)
    ]
    for i, (a, c) in enumerate(zip(halves, halves[1:])):
        low = base + i * step
        yield from _ring("dome", low, low + step, (a, a), (c, c))
    a = 2 * halves[-1]
    yield "dome", (0, base + crown - step / 2, 0), (a, step, a)
    yield "fountain", *hull(desert.fountain)


def _windtower(height=32, **_):
    block = desert.tower_block()
    yield from _battered(block)
    neck, bottom, top = desert.tower_shaft(height, block.roof)
    side = bottom + top
    middle = (block.roof + neck) / 2
    yield "shaft", (0, middle, 0), (side, neck - block.roof, side)
    paint = desert.Paint("gold", "light", "brass", "purple", "amber")
    yield "crown", *hull(desert.vents, 0, paint, neck, top)


def _stall(width=8, **_):
    line = desert.stall_line(0)
    posts, rails = desert.stall_frame(width, line)
    yield "counter", *hull(desert.stall_counter, width)
    for box in posts:
        yield "post", *box
    for rail in rails:
        yield "rail", *guard(rail, 0)
    yield "awning", *hull(desert.cloth, 0, "red", 0, width, line)


DESERT = {"adobe": _adobe, "dome": _dome, "windtower": _windtower, "stall": _stall}


def proxies(model, params, built):
    """Yield named boxes for one component, given its generated geometry."""
    if model in SIZES:
        size = SIZES[model]
        yield model, (0, size[1] / 2, 0), size
    elif model == "lodge":
        yield from _lodge(params.get("bedrooms", 3))
    elif model == "hall":
        yield from _hall(**params)
    elif model in trades.TRADES:
        yield from _trade(model, **params)
    elif model in DESERT:
        yield from DESERT[model](**params)
    elif model == "stairs":
        yield from _stairs(**params)
    elif model == "arch":
        yield from _arches(model, built)
    elif model == "arcade":
        yield from _arches(model, built, params.get("bays", 2))
    elif model == "solid" and params.get("op") is not None:
        raise ValueError("automatic collisions unavailable for solid with op")
    elif model in CLOSED or model == "solid":
        yield model, *bounds(built)
    else:
        raise ValueError(f"automatic collisions unavailable for {model}")


def ladders(model, params):
    """Yield what a climbing aid needs to know about each ladder.

    A row holds the front of the foot, the point where the wall meets the upper
    floor, and the distance from the foot to the room side of the wall.
    """
    if model == "adobe" and params.get("storeys") == 3:
        blocks = desert.adobe_blocks(
            3, params.get("width", 18), params.get("stairs", True)
        )
        x, y, z, rise = desert.adobe_ladder(blocks)
        front = desert.LEAN + desert.POLE
        # The wall box of the room is set at the middle of its layer.
        inner = desert.WALL - desert.BATTER * (rise - DOOR_HEIGHT / 2)
        yield (x + front, y, z), (x, y + rise, z), front + inner


def _placed(transform):
    """Return the turn of one copy and a function that moves its points."""
    dx, dy, dz, c, s, scale, co, si, axis = transform
    sx = -1 if axis == "x" else 1
    sz = -1 if axis == "z" else 1
    a, b = co * sx * c - si * sz * s, co * sx * s + si * sz * c

    def place(point):
        x, y, z = point
        return (
            co * sx * dx + si * sz * dz + a * x + b * z,
            dy + scale * y,
            co * sz * dz - si * sx * dx + sx * sz * (a * z - b * x),
        )

    return a, b, place


def copy_ladders(target, rows, transform):
    _, _, place = _placed(transform)
    for foot, head, depth in rows:
        target.append((place(foot), place(head), depth * transform[5]))


def copy_boxes(target, boxes, transform):
    if not boxes:
        return
    scale = transform[5]
    a, b, place = _placed(transform)
    if min(abs(a), abs(b)) > scale * 1e-10:
        raise ValueError("collision boxes require quarter turns")
    for name, center, (w, h, d) in boxes:
        size = (
            (w * scale, h * scale, d * scale)
            if abs(a) > abs(b)
            else (d * scale, h * scale, w * scale)
        )
        target.append((name, place(center), size))
