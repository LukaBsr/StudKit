"""Sun-baked buildings with battered walls, flat parapet roofs and domes."""

from math import acos, asin, cos, pi, sin, tau
from typing import NamedTuple

from .geometry import Build
from .parameters import LUMINOUS, limits, luminous, within
from .shell import DOOR_HEIGHT, DOOR_WIDTH, FLOOR, mount

DEPTH = 16
WALL = 1
STAIR = 4  # Width taken from the house by the outside flight.
PARAPET = 1.5
BATTER = 0.045  # Horizontal studs lost per stud of height on every face.
RISER = 0.75
LADDER = 8  # Distance of the ladder from the rear of its wall.
LEAN = 1.1  # Distance between the foot of the ladder and that wall.
POLE = 0.27
VENT = 6.5  # Height of the open slots of the wind tower.
WALLS = ["gold", "light", "brass"]
ACCENTS = ["purple", "red", "slate", "edge", "iron", "tile"]


class Opening(NamedTuple):
    side: int  # Quarter turns from the front, as in shell.mount.
    x: float
    width: float
    bottom: float
    top: float
    kind: str = "window"


class Block(NamedTuple):
    """One enterable volume, in the argument order of _volume."""

    at: tuple
    size: tuple
    roof: float
    openings: list
    floor: float = 0


class Awning(NamedTuple):
    at: tuple
    width: float
    depth: float
    back: float = 9
    posts: tuple = (-1, 1)


class Paint(NamedTuple):
    wall: str
    trim: str
    base: str
    accent: str
    pane: str


def _paint(wall, accent, pane):
    return Paint(
        wall,
        "gold" if wall == "light" else "light",
        "tile" if wall == "brass" else "brass",
        accent,
        pane,
    )


def _switch(name, value):
    if type(value) is not bool:
        raise ValueError(f"{name} must be a boolean")


def _emit(b, points, painted):
    """Add one closed solid whose faces use several matte materials."""
    vertices, faces, paint = b.groups[0]
    offset = len(vertices)
    vertices.extend(points)
    for material, face in painted:
        faces.append(tuple(offset + i for i in face))
        paint.append(material)


def runs(span, cuts):
    """Yield the center and length of each wall stretch between the cuts."""
    left = -span / 2
    for x, width in [*sorted(cuts), (span / 2, 0)]:
        length = x - width / 2 - left
        if length > 0.01:
            yield left + length / 2, length
        left = x + width / 2


def _doorway(x, floor, width):
    """Keep the hall's door clearance once the wall has been tapered."""
    shrink = 1 - BATTER * (floor + DOOR_HEIGHT) / (width / 2)
    edges = [x + sign * DOOR_WIDTH / 2 for sign in (-1, 1)]
    left = min(edges[0], edges[0] / shrink)
    right = max(edges[1], edges[1] / shrink)
    return Opening(
        0, (left + right) / 2, right - left, floor, floor + DOOR_HEIGHT, "door"
    )


def _windows(side, span, bottom, cuts=()):
    """Center one small window on every stretch that leaves solid masonry."""
    # Stretches beside a door reach the building corner and need a wider pier.
    least = 3.9 if cuts else 3.2
    for x, length in runs(span, cuts):
        count = int(length // 5.5) or int(length >= least)
        for i in range(count):
            center = x + (i - (count - 1) / 2) * length / count
            yield Opening(side, center, 1.7, bottom, bottom + 2.7)


def _masonry(wall, detail, paint, span, floor, top, openings):
    """Cut every opening out of one watertight slab with mitred ends."""
    xs = {-span / 2, span / 2}
    ys = {floor, top}
    for hole in openings:
        xs |= {hole.x - hole.width / 2, hole.x + hole.width / 2}
        ys |= {hole.bottom, hole.top}
    xs, ys = _distinct(xs), _distinct(ys)
    columns, rows = len(xs), len(ys)
    solid = set()
    for i in range(columns - 1):
        for j in range(rows - 1):
            x, y = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if not any(
                abs(x - o.x) < o.width / 2 and o.bottom < y < o.top for o in openings
            ):
                solid.add((i, j))
    faces = []
    layer = columns * rows
    for i, j in sorted(solid):
        a, c, d, e = (
            u + v * columns for u, v in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
        )
        faces.append((a, c, d, e))
        faces.append((e + layer, d + layer, c + layer, a + layer))
        for near, (p, q) in (
            ((i, j - 1), (a, c)),
            ((i + 1, j), (c, d)),
            ((i, j + 1), (d, e)),
            ((i - 1, j), (e, a)),
        ):
            if near not in solid:
                faces.append((q, p, p + layer, q + layer))
    used = {k: n for n, k in enumerate(sorted({k for face in faces for k in face}))}
    inside = span / 2 - WALL
    wall.add(
        paint.wall,
        [
            (min(inside, max(-inside, x)) if deep else x, y, -WALL * deep)
            for k in used
            for deep, x, y in [(k // layer, xs[k % columns], ys[k % layer // columns])]
        ],
        [tuple(used[k] for k in face) for face in faces],
    )
    for hole in openings:
        if hole.kind == "door":
            _door_trim(wall, detail, paint, hole.x, hole.width, hole.top)
        elif hole.kind == "window":
            _window_trim(wall, detail, paint, hole.x, hole.width, hole.bottom, hole.top)


def _distinct(values):
    """Sort coordinates and drop repeats that differ by rounding only."""
    result = []
    for value in sorted(values):
        if not result or value - result[-1] > 1e-6:
            result.append(value)
    return result


def _door_trim(wall, detail, paint, x, width, head):
    wall.box("tile", (x, head + 0.32, 0.02), (width + 2, 0.6, 0.74))
    height = head - FLOOR - 0.02
    for sign in (-1, 1):
        center = x + sign * (width / 2 + 0.4)
        wall.box(paint.accent, (center, FLOOR + height / 2, 0.03), (0.64, height, 0.46))
        if detail:
            wall.box(paint.trim, (center + sign * 0.02, 1.1, 0.06), (0.76, 0.36, 0.56))
    if detail == 2:
        for i in range(4):
            wall.box(
                "brass",
                (x + (i - 1.5) * width / 4, head + 0.32, 0.41),
                (0.26, 0.26, 0.1),
            )


def _window_trim(wall, detail, paint, x, width, bottom, head):
    middle = (bottom + head) / 2
    wall.box(paint.pane, (x, middle, -0.62), (width, head - bottom, 0.14))
    wall.box("tile", (x, head + 0.18, -0.02), (width + 0.9, 0.4, 0.5))
    if detail:
        wall.box(paint.trim, (x, bottom - 0.06, 0), (width + 0.5, 0.28, 0.56))
        for sign in (-1, 1):
            wall.box(
                paint.accent,
                (x + sign * (width / 2 + 0.47), middle, 0.05),
                (0.8, head - bottom - 0.2, 0.26),
            )
    if detail == 2:
        wall.box("tile", (x, middle, -0.42), (0.13, head - bottom, 0.16))
        wall.box("tile", (x, middle, -0.38), (width, 0.13, 0.16))


def _taper(b, part, at, size):
    """Lean every wall inward. Axis-aligned boxes keep planar faces."""
    width, depth = size
    dx, dy, dz = at
    for (points, faces, paint), (out, polys, materials) in zip(
        part.groups, b.groups, strict=True
    ):
        offset = len(out)
        for x, y, z in points:
            lean = 2 * BATTER * y
            out.append(
                (dx + x * (1 - lean / width), dy + y, dz + z * (1 - lean / depth))
            )
        polys.extend(tuple(offset + i for i in face) for face in faces)
        materials.extend(paint)


def _frustum(b, material, at, bottom, top, height):
    b.lathe(material, at, [(0, bottom * 2**0.5), (height, top * 2**0.5)], 4, 1, pi / 4)


def _volume(b, detail, paint, at, size, roof, openings, floor=0, slab=True, horns=True):
    """Build one enterable block. The roof terrace is walkable at Y = roof."""
    width, depth = size
    top = roof + PARAPET
    part = Build("volume", b.glow)
    for side in range(4):
        span, plane = (depth - 2 * WALL, width / 2) if side % 2 else (width, depth / 2)
        holes = sorted((o for o in openings if o.side == side), key=lambda o: o.x)
        wall = Build("wall", b.glow)
        _masonry(wall, detail, paint, depth if side % 2 else width, floor, top, holes)
        overhang = -0.3 if side % 2 else 0.3
        gaps = [(o.x, o.width) for o in holes if o.kind == "gap"]
        for x, length in runs(span + overhang, gaps):
            wall.box(paint.trim, (x, top + 0.17, -WALL / 2), (length, 0.34, WALL + 0.3))
        if floor:
            doors = [
                (o.x, o.width + 1.6) for o in holes if o.kind in ("door", "passage")
            ]
            for x, length in runs(span + (2.2 if side % 2 else 0.24), doors):
                wall.box(paint.base, (x, 0.8, -0.04), (length, 1.1, 0.32))
        mount(part, wall, side, plane)
    if slab:
        part.box("edge", (0, roof - 0.25, 0), (width - 2 * WALL, 0.5, depth - 2 * WALL))
    if floor:
        part.box(paint.base, (0, floor / 2, 0), (width + 0.7, floor, depth + 0.7))
    if horns:
        for x in (-1, 1):
            for z in (-1, 1):
                corner = (x * (width - WALL) / 2, top - 0.1, z * (depth - WALL) / 2)
                _frustum(part, paint.wall, corner, 0.82, 0.6, 1.35)
                if detail:
                    _frustum(
                        part,
                        paint.trim,
                        (corner[0], top + 1.2, corner[2]),
                        0.36,
                        0.24,
                        0.55,
                    )
    _taper(b, part, at, size)


def _beams(b, detail, at, size, roof):
    """Run round ceiling beams through the front and rear walls."""
    x, y, z = at
    width, depth = size
    count = max(3, int(width // (3.2, 2.4, 2.1)[detail]))
    sides = (4, 6, 8)[detail]
    length = depth - 2 * BATTER * roof + 2.3
    stride = (width - 3.6) / (count - 1)
    for i in range(count):
        center = x + (i - (count - 1) / 2) * stride
        outline = [
            (
                center + 0.32 * cos(tau * (a + 0.5) / sides),
                y + roof - 0.77 + 0.32 * sin(tau * (a + 0.5) / sides),
            )
            for a in range(sides)
        ]
        b.poly("tile", outline, z, length)


def cloth(b, detail, accent, x, width, line):
    """Hang one striped sheet. The line holds (y, z) points from back to front."""
    stripes = (5, 7, 9)[detail]
    profile = [*line, *((y - 0.13, z) for y, z in reversed(line))]
    n = len(profile)
    points = [
        (x - width / 2 + width * i / stripes, y, z)
        for i in range(stripes + 1)
        for y, z in profile
    ]
    faces = []
    for stripe in range(stripes):
        material = "light" if stripe % 2 else accent
        for i in range(n):
            a, c = stripe * n + i, stripe * n + (i + 1) % n
            faces.append((material, (a, c, c + n, a + n)))
    last = stripes * n
    for i in range(len(line) - 1):
        cap = (i, n - 1 - i, n - 2 - i, i + 1)
        faces.append((accent, cap))
        faces.append((accent, tuple(last + j for j in reversed(cap))))
    _emit(b, points, faces)


def _sag(detail, back, front, drop):
    """Sample a hanging curve between two (y, z) ends."""
    steps = (2, 4, 6)[detail]
    for i in range(steps + 1):
        t = i / steps
        yield (
            back[0] + (front[0] - back[0]) * t - 4 * drop * t * (1 - t),
            back[1] + (front[1] - back[1]) * t,
        )


def _under(line, z):
    """Return the height just below the middle of the sheet at depth z."""
    for (low, start), (high, end) in zip(line, line[1:]):
        if start <= z <= end:
            return low + (high - low) * (z - start) / (end - start) - 0.12
    raise ValueError("depth outside the cloth")


def _jar(b, detail, material, at, size):
    rings = [(0, 0.3), (0.5, 0.52), (0.95, 0.24), (1.15, 0.34)]
    b.lathe(
        material,
        at,
        [(h * size, r * size) for h, r in rings],
        (5, 6, 8)[detail],
        1,
        0.2,
    )


def outside_stair(left, right, rise):
    """Climb from the front to a rear landing level with the terrace.

    Return the boxes of the steps and those of the guard on the right.
    """
    count = round(rise / RISER)
    landing = 4.4
    tread = (DEPTH - landing) / (count - 1)
    guard = 0.6
    walk = right - guard - left
    steps, guards = [], []
    for step in range(count):
        front = DEPTH / 2 - step * tread
        deep = landing if step == count - 1 else tread
        height = (step + 1) * RISER
        steps.append(
            ((left + walk / 2, height / 2, front - deep / 2), (walk, height, deep))
        )
    # Each guard block spans two treads and stands clear of the higher one.
    for step in range(0, count, 2):
        front = DEPTH / 2 - step * tread
        deep = min(2 * tread, front + DEPTH / 2)
        if step + 2 >= count:
            deep = front + DEPTH / 2
        height = (min(step + 2, count)) * RISER + 1.9
        guards.append(
            ((right - guard / 2, height / 2, front - deep / 2), (guard, height, deep))
        )
    return steps, guards


def _outside_stair(b, paint, *run):
    steps, guards = outside_stair(*run)
    for center, size in steps:
        b.box(paint.wall, center, size)
    for (x, y, z), (width, height, deep) in guards:
        b.box(paint.wall, (x, y, z), (width, height, deep))
        b.box(paint.trim, (x, height + 0.12, z), (width + 0.2, 0.24, deep))


def _ladder(b, detail, x, y, z, rise):
    """Lean two poles on a wall whose outer face is at X = x."""
    foot, head = (x + LEAN, y), (x - 0.05, y + rise)
    extra = 2.4 / rise
    tip = (head[0] + (head[0] - foot[0]) * extra, head[1] + rise * extra)
    for side in (-0.75, 0.75):
        outline = [
            (px + dx, py)
            for (px, py), dx in ((foot, 0), (foot, POLE), (tip, POLE), (tip, 0))
        ]
        b.poly("tile", outline, z + side, 0.26)
    rungs = (6, 9, 11)[detail]
    for i in range(rungs):
        t = (i + 0.7) / rungs
        b.box(
            "brass",
            (foot[0] + (head[0] - foot[0]) * t, y + rise * t, z),
            (0.17, 0.17, 1.9),
        )


def divan(b, x, width, base="brass", accent="purple"):
    rear = -DEPTH / 2 + WALL
    b.box(base, (x, 1, rear + 1), (width - 2 * WALL - 0.3, 1.5, 1.9))
    b.box(accent, (x, 1.9, rear + 1.05), (width - 2 * WALL - 1.4, 0.32, 1.5))


def _hearthside(b, detail, paint, x, width):
    """Furnish the ground room along its rear wall."""
    divan(b, x, width, paint.base, paint.accent)
    if detail:
        b.box(paint.accent, (x, FLOOR + 0.03, 0.5), (6, 0.08, 4.6))
        b.box(paint.trim, (x, FLOOR + 0.06, 0.5), (4.9, 0.08, 3.5))
        for dx, size in ((-1, 1.5), (0.35, 1.1)):
            _jar(b, detail, "tile", (x - width / 2 + 2.9 + dx, FLOOR, 4.7), size)


def adobe_blocks(storeys, width, stairs):
    """Lay out the stepped volumes from the ground up."""
    roof = 14 * RISER
    run = STAIR if stairs else 0
    size = (width - run, DEPTH)
    center = -run / 2
    door = _doorway(-center, FLOOR, size[0])
    openings = [
        door,
        *_windows(0, size[0], 4.2, [(door.x, door.width + 1.6)]),
        *_windows(2, size[0], 4.6),
        *_windows(3, DEPTH - 2 * WALL, 4.6),
    ]
    if stairs:
        # The rear end of the right-hand parapet opens onto the landing.
        openings.append(Opening(1, 5.2, 3.2, roof, roof + PARAPET, "gap"))
    else:
        openings.extend(_windows(1, DEPTH - 2 * WALL, 4.6))
    blocks = [Block((center, 0, 0), size, roof, openings, FLOOR)]
    # Upper blocks share a rear left corner, stepped in from the one below.
    left, rear = center - size[0] / 2, -DEPTH / 2
    base = roof
    for level in range(1, storeys):
        left, rear = left + 0.9, rear + 0.9
        if level == 1:
            size, roof = (0.6 * size[0], 11), 9.5
        else:
            size = (max(7.8, 0.7 * size[0]), 5.5)
        at = (left + size[0] / 2, base, rear + size[1] / 2)
        door = _doorway(0, 0, size[0])
        openings = [door, *_windows(0, size[0], 3.6, [(door.x, door.width + 1.6)])]
        for side in (1, 2, 3):
            span = size[0] if side == 2 else size[1] - 2 * WALL
            openings.extend(_windows(side, span, 3.8))
        if level == 1 and storeys == 3:
            # Leave the parapet open where the ladder reaches the next terrace.
            # The walls lean inward, so a wider cut leaves 2.8 studs at the top.
            shrink = 1 - 2 * BATTER * roof / size[1]
            gap = Opening(
                1,
                (size[1] / 2 - LADDER) / shrink,
                2.8 / shrink,
                roof,
                roof + PARAPET,
                "gap",
            )
            openings.append(gap)
        blocks.append(Block(at, size, roof, openings))
        base += roof
    return blocks


def adobe_ladder(blocks):
    """Return X of the wall at the upper terrace, Y of the foot, Z and the rise."""
    (x, y, z), size, roof, *_ = blocks[1]
    edge = x + size[0] / 2 - BATTER * roof
    return edge, y, z - size[1] / 2 + LADDER, roof


def adobe_stair(width, block):
    """Place the flight between the leaning wall and the edge of the lot."""
    return block.at[0] + block.size[0] / 2 - 0.8, width / 2, block.roof


def adobe_shade(blocks):
    ground, *upper = blocks
    if not upper:
        # The rear posts stand in front of the landing at the top of the flight.
        return Awning((ground.at[0] - 1, ground.roof, 1), ground.size[0] - 5, 7)
    # The rear edge rests in the leaning wall above the upper door.
    (x, y, z), (_, depth), *_ = upper[0]
    return Awning((x, y, z + depth / 2 + 1), 7.4, 3, 8.35, (1,))


@limits(storeys=range(1, 4), width=(18, 26), wall=WALLS, accent=ACCENTS, pane=LUMINOUS)
def adobe(
    b,
    detail,
    storeys=2,
    width=18,
    wall="gold",
    accent="purple",
    pane="amber",
    stairs=True,
    shade=False,
):
    """A stepped townhouse whose lower roofs serve as terraces."""
    within(adobe, storeys=storeys, width=width, wall=wall, accent=accent)
    luminous(b, pane)
    _switch("stairs", stairs)
    if storeys == 3 and stairs and width < 20:
        raise ValueError("three storeys with stairs need a width of at least 20")
    _switch("shade", shade)
    paint = _paint(wall, accent, pane)
    blocks = adobe_blocks(storeys, width, stairs)
    for level, block in enumerate(blocks):
        (x, y, z), size, roof, *_ = block
        _volume(b, detail, paint, *block)
        _beams(b, detail, block.at, size, roof)
        if level == 0:
            _hearthside(b, detail, paint, x, size[0])
            if stairs:
                _outside_stair(b, paint, *adobe_stair(width, block))
        elif level == 1 and storeys == 3:
            _ladder(b, detail, *adobe_ladder(blocks))
    if shade:
        _awning(b, detail, paint, adobe_shade(blocks))


def awning_line(detail, awning):
    """Return the hanging (y, z) curve of a cloth from back to front."""
    _, y, z = awning.at
    half = awning.depth / 2
    back = y + awning.back
    return list(_sag(detail, (back, z - half), (back - 0.7, z + half), half / 10))


def awning_posts(awning, line):
    x, y, z = awning.at
    for side in awning.posts:
        post = z + side * (awning.depth / 2 - 0.3)
        height = _under(line, post) - y
        for dx in (-1, 1):
            center = (x + dx * (awning.width / 2 - 0.3), y + height / 2, post)
            yield center, (0.28, height, 0.28)


def _awning(b, detail, paint, awning):
    """Raise a cloth sheet above a terrace, on posts at the rear and front."""
    line = awning_line(detail, awning)
    for center, size in awning_posts(awning, line):
        b.box("tile", center, size)
    cloth(b, detail, paint.accent, awning.at[0], awning.width, line)


def _pierced_slab(b, material, size, radius, top):
    """Close a flat roof around a round opening."""
    n = 16
    loops = []
    for height, hole in (
        (top - 0.5, True),
        (top - 0.5, False),
        (top, False),
        (top, True),
    ):
        for i in range(n):
            x, z = cos(tau * i / n), sin(tau * i / n)
            if hole:
                loops.append((radius * x, height, radius * z))
            else:
                reach = max(abs(x), abs(z))
                loops.append((size[0] / 2 * x / reach, height, size[1] / 2 * z / reach))
    b.add(
        material,
        loops,
        [
            (ring * n + i, following * n + i, following * n + j, ring * n + j)
            for ring in range(4)
            for following in [(ring + 1) % 4]
            for i in range(n)
            for j in [(i + 1) % n]
        ],
    )


def _vault(b, outer, inner, n, paints, y):
    """Join two rising (y, radius) profiles into one hollow, closed solid."""
    rings = [*reversed(inner), *outer]
    points = [
        (r * cos(tau * a / n), y + h, r * sin(tau * a / n))
        for h, r in rings
        for a in range(n)
    ]
    outside, inside = paints
    faces = [(inside, tuple(range(n)))]
    for ring in range(len(rings) - 1):
        material = inside if ring < len(inner) else outside
        for i in range(n):
            a, c = ring * n + i, ring * n + (i + 1) % n
            faces.append((material, (a, a + n, c + n, c)))
    last = len(points) - n
    faces.append((outside, tuple(last + i for i in reversed(range(n)))))
    _emit(b, points, faces)


SHIFT = 0.22  # Moves the arc centers past the axis, which points the dome.


def dome_radius(radius, rise, height):
    """Return the radius of the same curve at a height above its spring."""
    reach = 1 + SHIFT
    return radius * (reach * cos(asin(height / (radius * rise * reach))) - SHIFT)


def dome_profile(radius, rise, steps):
    """Sample a pointed arch with a small flat crown."""
    shift = SHIFT
    reach = 1 + shift
    limit = 0.965 * acos(shift / reach)
    return [
        (
            radius * rise * reach * sin(limit * i / steps),
            radius * (reach * cos(limit * i / steps) - shift),
        )
        for i in range(steps + 1)
    ]


def _octagon(b, material, y, height, outer, inner):
    """Add an open eight-sided ring, measured to the middle of its sides."""
    corner = cos(pi / 8)
    points = [
        (
            r / corner * cos(tau * (a + 0.5) / 8),
            y + h,
            r / corner * sin(tau * (a + 0.5) / 8),
        )
        for h, r in ((0, inner), (0, outer), (height, outer), (height, inner))
        for a in range(8)
    ]
    b.add(
        material,
        points,
        [
            (ring * 8 + i, following * 8 + i, following * 8 + j, ring * 8 + j)
            for ring in range(4)
            for following in [(ring + 1) % 4]
            for i in range(8)
            for j in [(i + 1) % 8]
        ],
    )


def _drum(b, detail, paint, y, height, outer, inner):
    """Stack an octagonal ring with a glowing slit through every side."""
    _octagon(b, paint.wall, y, height, outer, inner)
    for side in range(8):
        slit = Build("slit", b.glow)
        middle = y + height / 2
        slit.box(
            paint.pane,
            (0, middle, (outer + inner) / 2),
            (0.9, height - 1, outer - inner + 0.12),
        )
        if detail:
            slit.box(
                paint.trim, (0, middle - height / 2 + 0.42, outer), (1.6, 0.24, 0.4)
            )
            slit.box(
                paint.trim, (0, middle + height / 2 - 0.42, outer), (1.6, 0.24, 0.4)
            )
        c, s = cos(tau * side / 8), sin(tau * side / 8)
        for (vertices, faces, materials), target in zip(
            slit.groups, b.groups, strict=True
        ):
            offset = len(target[0])
            target[0].extend((c * x + s * z, h, c * z - s * x) for x, h, z in vertices)
            target[1].extend(tuple(offset + i for i in face) for face in faces)
            target[2].extend(materials)


# Half width, half opening, top, rear and front of the panel around the entrance.
PORTAL = (4.3, 2.75, 15.4, DEPTH / 2 - 0.85, DEPTH / 2 + 0.9)
# Height, outer and inner radius of the ring between the roof and the dome.
DRUM = (2.9, 5.7, 4.8)
SHELL = (5.45, 4.75)  # Outer and inner radius of the dome at its spring.


def _portal(b, detail, paint):
    """Frame the entrance in a tall panel with a blind pointed arch."""
    half, inner, top, back, front = PORTAL
    spring, crown = 8.1, 12
    z, deep = (back + front) / 2, front - back
    for sign in (-1, 1):
        x = sign * (half + inner) / 2
        b.box(paint.wall, (x, (FLOOR + top) / 2, z), (half - inner, top - FLOOR, deep))
        b.box(paint.base, (x, 0.85, z + 0.06), (half - inner + 0.24, 1.2, deep + 0.1))
        spandrel = [
            (sign * inner, spring),
            (sign * inner, crown),
            (0, crown),
            (sign * inner * 0.6, spring + 2.5),
        ]
        b.poly(paint.wall, spandrel if sign > 0 else spandrel[::-1], z, deep - 0.06)
        if detail:
            b.box(paint.accent, (x, 8.4, front), (0.62, 11.6, 0.22))
    b.box(paint.wall, (0, (crown + top) / 2, z), (2 * inner, top - crown, deep))
    b.box(
        paint.accent, (0, (spring + crown) / 2, back + 0.95), (5.4, crown - spring, 0.2)
    )
    b.box("tile", (0, spring - 0.12, back + 1.1), (5.4, 0.45, 0.6))
    b.box(paint.pane, (0, spring + 1.5, back + 1.08), (1, 1.6, 0.16))
    b.box(paint.trim, (0, top + 0.2, z), (2 * half + 0.4, 0.4, deep + 0.4))
    b.box(paint.accent, (0, 13.75, front), (5.2, 0.9, 0.22))
    count = (3, 5, 5)[detail]
    for i in range(count):
        x = (i - (count - 1) / 2) * 2 * (half - 0.6) / (count - 1)
        _frustum(b, paint.wall, (x, top + 0.35, z), 0.56, 0.38, 1)


def dome_block(width):
    door = _doorway(0, FLOOR, width)._replace(kind="passage")
    openings = [door, *_windows(0, width, 4.2, [(0, 8.8)])]
    for side in (1, 2, 3):
        span = width if side == 2 else DEPTH - 2 * WALL
        openings.extend(_windows(side, span, 4.6))
    return Block((0, 0, 0), (width, DEPTH), 11.5, openings, FLOOR)


def fountain(b, base="brass", trim="light", pane="amber"):
    b.lathe(base, (0, FLOOR, 0), [(0, 1.9), (0.5, 1.9)], 8)
    b.lathe(trim, (0, FLOOR + 0.5, 0), [(0, 0.8), (1.9, 0.55), (2.3, 1.1)], 8)
    b.gem(pane, (0, 3.75, 0), 0.6, 0.75)


@limits(width=(18, 28), rise=(0.6, 1.4), wall=WALLS, accent=ACCENTS, pane=LUMINOUS)
def dome(b, detail, width=18, rise=1, wall="light", accent="purple", pane="amber"):
    """A square hall that opens upward into a hollow pointed dome."""
    within(dome, width=width, rise=rise, wall=wall, accent=accent)
    luminous(b, pane)
    paint = _paint(wall, accent, pane)
    block = dome_block(width)
    size, roof = block.size, block.roof
    _volume(b, detail, paint, *block, slab=False, horns=False)
    _portal(b, detail, paint)
    lean = 2 * BATTER * roof
    room = [(s - 2 * WALL) * (1 - lean / s) + 0.1 for s in size]
    _pierced_slab(b, "edge", room, 4.6, roof)
    drum = DRUM[0]
    _drum(b, detail, paint, roof, *DRUM)
    n, steps = ((12, 4), (20, 6), (28, 8))[detail]
    y = roof + drum
    shell, lining = (dome_profile(radius, rise, steps) for radius in SHELL)
    _vault(b, shell, lining, n, (accent, paint.trim), y)
    # The inner edge stays buried in the drum and the vault, clear of the opening.
    _octagon(b, paint.trim, y - 0.2, 0.45, 5.95 * cos(pi / 8), 4.83)
    tip = y + shell[-1][0]
    b.lathe("brass", (0, tip - 0.25, 0), [(0, 0.5), (0.5, 0.2), (1.5, 0.12)], 6)
    b.gem("amber", (0, tip + 1.7, 0), 0.4, 0.6)
    # Small cupolas repeat the dome on the four parapet corners.
    x = width / 2 - WALL / 2 - BATTER * (roof + PARAPET)
    z = DEPTH / 2 - WALL / 2 - BATTER * (roof + PARAPET)
    for sx in (-1, 1):
        for sz in (-1, 1):
            at = (sx * x, roof + PARAPET + 0.1, sz * z)
            _frustum(b, paint.wall, at, 0.95, 0.85, 1.4)
            b.lathe(
                accent,
                (at[0], at[1] + 1.4, at[2]),
                dome_profile(0.8, rise, (2, 3, 4)[detail]),
                (6, 8, 10)[detail],
            )
    fountain(b, paint.base, paint.trim, pane)


def tower_block():
    size = (11, 11)
    openings = [_doorway(0, FLOOR, size[0])]
    for side in (1, 2, 3):
        span = size[0] if side == 2 else size[0] - 2 * WALL
        openings.extend(_windows(side, span, 4.6))
    return Block((0, 0, 0), size, 10.5, openings, FLOOR)


def tower_shaft(height, roof):
    """Return the top of the shaft and its half width at both ends."""
    neck = height - VENT - 2.7
    half = 3.6
    return neck, half, half - 0.025 * (neck - roof)


@limits(height=(24, 44), wall=WALLS, accent=ACCENTS, pane=LUMINOUS)
def windtower(b, detail, height=32, wall="gold", accent="purple", pane="amber"):
    """A slender tower that catches wind in tall slots above a small room."""
    within(windtower, height=height, wall=wall, accent=accent)
    luminous(b, pane)
    paint = _paint(wall, accent, pane)
    block = tower_block()
    roof = block.roof
    _volume(b, detail, paint, *block)
    _beams(b, detail, block.at, block.size, roof)
    neck, half, top = tower_shaft(height, roof)
    _frustum(b, wall, (0, roof, 0), half, top, neck - roof)
    clear = roof + PARAPET + 1
    rows = int((neck - clear) // 4.5)
    for row in range(rows):
        y = clear + (row + 0.6) * (neck - clear) / rows
        face = half - 0.025 * (y - roof)
        for side in range(4):
            slit = Build("slit", b.glow)
            slit.box(pane, (0, y - 1.2, -0.2), (0.9, 2.2, 0.56))
            slit.box("tile", (0, y + 0.1, -0.1), (1.7, 0.36, 0.7))
            if detail:
                for x in (-2, 2):
                    slit.box("tile", (x, y + 1.6, 0.3), (0.32, 0.32, 1.5))
                slit.box(paint.trim, (0, y - 2.45, -0.1), (1.5, 0.26, 0.7))
            mount(b, slit, side, face)
    vents(b, detail, paint, neck, top)


def vents(b, detail, paint, base, half):
    outer = half + 0.35
    b.box(paint.accent, (0, base + 0.35, 0), (2 * outer + 0.1, 0.9, 2 * outer + 0.1))
    b.box(paint.trim, (0, base + 0.95, 0), (2 * outer + 0.6, 0.35, 2 * outer + 0.6))
    low, high = base + 1.1, base + VENT
    middle, tall = (low + high) / 2, high - low
    b.box("ink", (0, middle, 0), (2 * outer - 1.8, tall, 2 * outer - 1.8))
    for x in (-1, 1):
        for z in (-1, 1):
            shift = outer - 0.5
            b.box(paint.wall, (x * shift, middle, z * shift), (1, tall, 1))
    fins = (2, 3, 4)[detail]
    gap = (2 * outer - 2) / (fins + 1)
    for side in range(4):
        face = Build("vents")
        for i in range(fins):
            x = (i - (fins - 1) / 2) * gap
            face.box(paint.wall, (x, middle, -0.55), (0.36, tall, 0.8))
        if detail:
            face.box("tile", (0, middle + 0.3, -0.45), (2 * outer - 2, 0.24, 0.3))
        mount(b, face, side, outer)
    b.box(paint.trim, (0, high + 0.2, 0), (2 * outer + 0.6, 0.5, 2 * outer + 0.6))
    b.box(paint.wall, (0, high + 0.75, 0), (2 * outer, 0.7, 2 * outer))
    for x in (-1, 0, 1):
        for z in (-1, 0, 1):
            if x and z:
                at = (x * (outer - 0.6), high + 1, z * (outer - 0.6))
                _frustum(b, paint.wall, at, 0.7, 0.45, 1.7)
            elif x or z:
                at = (x * (outer - 0.5), high + 1, z * (outer - 0.5))
                _frustum(b, paint.wall, at, 0.5, 0.3, 1)


def stall_line(detail):
    return [*_sag(detail, (9.1, -2.95), (7.75, 2.9), 0.55), (7.05, 3.2)]


def stall_frame(width, line):
    """Return the boxes of the four posts and of the two side rails."""
    edge = width / 2 - 0.35
    posts, rails = [], []
    for x in (-edge, edge):
        for z in (-2.35, 2.35):
            height = _under(line, z)
            posts.append(((x, height / 2, z), (0.32, height, 0.32)))
        rails.append(((x, 1.5, 0.3), (0.22, 0.24, 3.9)))
    return posts, rails


def stall_counter(b, width, base="brass", trim="light"):
    b.box(base, (0, 1.475, 1.45), (width - 1.1, 2.95, 1.5))
    b.box(trim, (0, 3.07, 1.45), (width - 0.8, 0.26, 2))


@limits(width=(6, 14), accent=ACCENTS, pane=LUMINOUS)
def stall(b, detail, width=8, accent="purple", pane="amber"):
    """A market counter under a sagging striped cloth, open at the rear."""
    within(stall, width=width, accent=accent)
    luminous(b, pane)
    paint = _paint("gold", accent, pane)
    edge = width / 2 - 0.35
    line = stall_line(detail)
    posts, rails = stall_frame(width, line)
    for i, (center, size) in enumerate(posts):
        b.box("tile", center, size)
        if detail:
            b.box("brass", (center[0], 0.25, center[2]), (0.6, 0.5, 0.6))
        if i % 2:
            b.box("tile", *rails[i // 2])
    cloth(b, detail, accent, 0, width, line)
    stall_counter(b, width, paint.base, paint.trim)
    panels = max(3, int(width // 2))
    stride = (width - 1.4) / panels
    for i in range(panels):
        x = (i - (panels - 1) / 2) * stride
        b.box("light" if i % 2 else accent, (x, 2.05, 2.23), (stride - 0.05, 1.7, 0.14))
    wares = ("red", "gold", "tile", "slate")
    baskets = max(3, int(width // 1.7))
    spread = (width - 1.9) / baskets
    sides = (6, 8, 10)[detail]
    for i in range(baskets):
        x = (i - (baskets - 1) / 2) * spread
        b.lathe("brass", (x, 3.2, 1.45), [(0, 0.38), (0.45, 0.55)], sides)
        b.lathe(wares[i % 4], (x, 3.6, 1.45), [(0, 0.47), (0.5, 0.08)], sides)
    b.box("tile", (-edge + 1.1, 0.7, -1.7), (1.5, 1.4, 1.3))
    _jar(b, detail, "brass", (edge - 1, 0, -1.6), 1.7)
    if detail:
        b.box("tile", (-edge + 1.2, 1.9, -1.75), (1.1, 1, 1))
        _jar(b, detail, "slate", (edge - 2.2, 0, -1.9), 1.2)
    hook = _under(line, 0.4)
    b.box("iron", (0, (6.4 + hook) / 2, 0.4), (0.09, hook - 6.4, 0.09))
    b.gem(pane, (0, 6.1, 0.4), 0.32, 0.55)


DESERT = {"adobe": adobe, "dome": dome, "windtower": windtower, "stall": stall}
