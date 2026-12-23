"""Modular stone paving and freestanding furniture for hall exteriors."""

from math import pi


def _dimension(name, value, minimum, maximum):
    if type(value) not in (int, float) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be in {minimum}..{maximum}")


def _paving(b, width, depth, columns, rows, material):
    b.box("iron", (0, -0.275, 0), (width, 0.45, depth))
    cell_width = width / columns
    cell_depth = depth / rows
    joint = 0.045
    for column in range(columns):
        x = (column - (columns - 1) / 2) * cell_width
        for row in range(rows):
            z = (row - (rows - 1) / 2) * cell_depth
            b.box(
                material(column, row),
                (x, -0.045, z),
                (cell_width - joint, 0.09, cell_depth - joint),
            )


def road(b, detail, width=12, length=16):
    """Lay a centered section along Z, with no raised curb at the joints."""
    _dimension("width", width, 4, 64)
    _dimension("length", length, 4, 128)
    columns = (3, 5, 7)[detail]
    rows = (4, 8, 12)[detail]

    def material(column, row):
        if column in (0, columns - 1):
            return "edge" if detail == 2 and row % 3 == 1 else "iron"
        return "slate"

    _paving(b, width, length, columns, rows, material)


def plaza(b, detail, width=16, depth=16):
    """Lay paving with a border and a flush, four-point central motif."""
    _dimension("width", width, 4, 64)
    _dimension("depth", depth, 4, 64)
    count = (5, 7, 9)[detail]
    center = count // 2

    def material(column, row):
        x = abs(column - center)
        z = abs(row - center)
        if max(x, z) == center:
            return "iron"
        if x == z == 0:
            return "gold"
        if min(x, z) == 0:
            return "brass"
        if detail and x == z == 1:
            return "edge"
        return "slate"

    _paving(b, width, depth, count, count, material)


def flight(steps=4, rise=0.5, tread=1.5):
    """Yield the front, back and top of each tread, centered along Z."""
    start = -steps * tread / 2
    for step in range(steps):
        yield start + step * tread, start + (step + 1) * tread, rise * (step + 1)


def stairs(b, detail, width=8, steps=4, rise=0.5, tread=1.5):
    """Build a centered run rising toward +Z from a footing at Y=0."""
    _dimension("width", width, 3, 32)
    _dimension("rise", rise, 0.125, 1)
    _dimension("tread", tread, 0.5, 4)
    if type(steps) is not int or not 1 <= steps <= 24:
        raise ValueError("steps must be an integer in 1..24")
    left = -width / 2
    right = width / 2
    for step, (front, back, y) in enumerate(flight(steps, rise, tread)):
        previous = rise * step
        nosing = front + min(0.18, tread / 4)
        for x, reverse in ((left, False), (right, True)):
            side = [(x, 0, back), (x, y, back)]
            if detail:
                side.append((x, y, nosing))
            side.append((x, y, front))
            if step:
                side.append((x, previous, front))
            side.append((x, 0, front))
            face = tuple(range(len(side)))
            if reverse:
                face = face[:1] + face[:0:-1]
            b.add("iron", side, [face])
        b.add(
            "iron",
            [(left, 0, front), (right, 0, front), (right, 0, back), (left, 0, back)],
            [(0, 1, 2, 3)],
        )
        b.add(
            "iron",
            [
                (left, previous, front),
                (left, y, front),
                (right, y, front),
                (right, previous, front),
            ],
            [(0, 1, 2, 3)],
        )
        bands = [("slate", front, back)]
        if detail:
            bands = [
                ("brass" if detail == 2 else "edge", front, nosing),
                ("slate", nosing, back),
            ]
        for material, near, far in bands:
            b.add(
                material,
                [(left, y, near), (left, y, far), (right, y, far), (right, y, near)],
                [(0, 1, 2, 3)],
            )
    b.add(
        "iron",
        [(left, 0, back), (right, 0, back), (right, y, back), (left, y, back)],
        [(0, 1, 2, 3)],
    )


def streetlamp(b, detail, height=8, pane="amber"):
    """Set a caged luminous lantern on a tapered metal post."""
    _dimension("height", height, 4, 16)
    if not isinstance(pane, str) or pane not in b.glow:
        raise ValueError("pane must be a luminous palette key")
    top = height - 2
    b.lathe("iron", (0, 0, 0), [(0, 0.74), (0.25, 0.74), (0.44, 0.50), (0.7, 0.42)])
    b.lathe("iron", (0, 0.66, 0), [(0, 0.27), (top - 0.6, 0.19)])
    b.lathe(
        "brass", (0, top, 0), [(0, 0.22), (0.18, 0.60), (0.3, 0.60)], 4, angle=pi / 4
    )
    b.box(pane, (0, top + 0.79, 0), (0.72, 1, 0.72))
    for x in (-0.39, 0.39):
        for z in (-0.39, 0.39):
            b.box("iron", (x, top + 0.81, z), (0.13, 1.14, 0.13))
    b.lathe(
        "tile",
        (0, top + 1.28, 0),
        [(0, 0.73), (0.16, 0.73), (0.62, 0.14)],
        4,
        angle=pi / 4,
    )
    b.lathe("gold", (0, height - 0.18, 0), [(0, 0.12), (0.18, 0.045)], 6)
    if detail:
        b.lathe("brass", (0, 0.57, 0), [(0, 0.45), (0.12, 0.26)])
        b.lathe("brass", (0, top - 0.3, 0), [(0, 0.26), (0.12, 0.26)])
    if detail == 2:
        for side in (-1, 1):
            b.box("brass", (side * 0.405, top + 0.92, 0), (0.11, 0.12, 0.84))
            b.box("brass", (0, top + 0.92, side * 0.405), (0.84, 0.12, 0.11))


def bench(b, detail, width=5):
    """Place an iron and dark tile bench facing +Z with a 1.5-stud seat."""
    _dimension("width", width, 3, 12)
    b.box("tile", (0, 1.38, 0.11), (width, 0.24, 1.58))
    b.box("tile", (0, 2.45, -0.76), (width, 0.82, 0.21))
    for sign in (-1, 1):
        x = sign * (width / 2 - 0.45)
        b.box("iron", (x, 0.11, 0), (0.6, 0.22, 1.69))
        b.box("iron", (x, 0.76, 0.64), (0.26, 1.22, 0.26))
        b.box("iron", (x, 1.49, -0.72), (0.27, 2.78, 0.31))
        b.box("iron", (x, 1.23, -0.04), (0.29, 0.24, 1.58))
        if detail:
            b.box("iron", (x, 1.83, 0.64), (0.19, 0.70, 0.22))
            b.box("brass", (x, 2.17, -0.04), (0.29, 0.15, 1.61))
        if detail == 2:
            b.box("gold", (x, 2.45, -0.62), (0.2, 0.2, 0.12))
