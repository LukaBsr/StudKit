"""Indexed cuboid meshes with a chamfer or a circular edge profile."""

import math
from itertools import product
from numbers import Real

_SIGNS = (-1, 1)
_FACE_CORNERS = ((-1, -1), (1, -1), (1, 1), (-1, 1))


def _finite_number(value, label):
    if not isinstance(value, Real) or isinstance(value, bool):
        raise ValueError(f"{label} must contain finite numbers")
    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError(f"{label} must contain finite numbers") from error
    if not math.isfinite(value):
        raise ValueError(f"{label} must contain finite numbers")
    return value


def _xyz(values, label):
    try:
        values = tuple(values)
    except TypeError as error:
        raise ValueError(f"{label} must have three coordinates") from error
    if len(values) != 3:
        raise ValueError(f"{label} must have three coordinates")
    return tuple(_finite_number(value, label) for value in values)


def _plain_box(center, half):
    points = [
        (center[0] + x * half[0], center[1] + y * half[1], center[2] + z * half[2])
        for z in _SIGNS
        for x, y in _FACE_CORNERS
    ]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)]
    for left in range(4):
        right = (left + 1) % 4
        faces.append((left, right, right + 4, left + 4))
    return points, faces


def _rounded_box(center, half, radius, segments):
    inner = tuple(value - radius for value in half)
    samples = [
        math.sin(math.pi * index / (2 * segments)) for index in range(segments + 1)
    ]
    points, faces = [], []
    vertices = {}

    def add_face(face, outward):
        face = tuple(face)
        faces.append(face if outward else face[::-1])

    for signs in product(_SIGNS, repeat=3):
        corner = {}
        vertices[signs] = corner
        for i in range(segments + 1):
            for j in range(segments - i + 1):
                weights = (i, j, segments - i - j)
                direction = tuple(samples[weight] for weight in weights)
                length = math.hypot(*direction)
                offset = [
                    half[axis]
                    if weight == segments
                    else inner[axis] + radius * direction[axis] / length
                    for axis, weight in enumerate(weights)
                ]
                corner[weights] = len(points)
                points.append(
                    tuple(
                        origin + sign * value
                        for origin, sign, value in zip(center, signs, offset)
                    )
                )

        # A triangular grid over each spherical octant. Reflections flip winding.
        outward = math.prod(signs) > 0
        for i in range(segments):
            for j in range(segments - i):
                k = segments - i - j
                right = corner[i + 1, j, k - 1]
                top = corner[i, j + 1, k - 1]
                add_face((corner[i, j, k], right, top), outward)
                if k > 1:
                    add_face((right, corner[i + 1, j + 1, k - 2], top), outward)

    for axis in range(3):
        # Cyclic axis order makes the cross product of the other axes positive here.
        first, second = (axis + 1) % 3, (axis + 2) % 3
        weights = [0, 0, 0]
        weights[axis] = segments
        for sign in _SIGNS:
            face = []
            for a, b in _FACE_CORNERS:
                signs = [sign, sign, sign]
                signs[first], signs[second] = a, b
                face.append(vertices[tuple(signs)][tuple(weights)])
            add_face(face, sign > 0)

        # Cylindrical strips borrow their two end profiles from the corners.
        for a, b in product(_SIGNS, repeat=2):
            profiles = []
            for sign in _SIGNS:
                signs = [sign, sign, sign]
                signs[first], signs[second] = a, b
                corner = vertices[tuple(signs)]
                weights = [0, 0, 0]
                profile = []
                for step in range(segments + 1):
                    weights[first], weights[second] = segments - step, step
                    profile.append(corner[tuple(weights)])
                profiles.append(profile)
            low, high = profiles
            for step in range(segments):
                add_face((low[step], low[step + 1], high[step + 1], high[step]), a == b)

    return points, faces


def beveled_box(center, size, bevel=0, segments=1):
    """Return XYZ points and outward faces with shared, zero-based indices.

    The size is the outside XYZ extent in studs. The bevel radius must be
    smaller than half the shortest side. Use one segment for a flat chamfer
    or up to eight for a rounded edge. A zero radius gives a plain box.
    """
    center = _xyz(center, "Box center")
    half = tuple(value / 2 for value in _xyz(size, "Box size"))
    if min(half) <= 0:
        raise ValueError("Box size must have three positive dimensions")
    bevel = _finite_number(bevel, "Box bevel radius")
    if not 0 <= bevel < min(half):
        raise ValueError(
            "Box bevel radius must be nonnegative and below half the shortest side"
        )
    if type(segments) is not int or not 1 <= segments <= 8:
        raise ValueError("Box bevel segments must be an integer from 1 to 8")

    points, faces = (
        _rounded_box(center, half, bevel, segments)
        if bevel
        else _plain_box(center, half)
    )
    if not all(math.isfinite(value) for point in points for value in point):
        raise ValueError("Box coordinates must be finite")
    if len(set(points)) != len(points):
        raise ValueError("Box dimensions or bevel are too small at this center")
    return points, faces
