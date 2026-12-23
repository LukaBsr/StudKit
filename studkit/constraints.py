"""Measure pure geometry and enforce optional recipe constraints."""

import math
from collections import Counter

from .parameters import unknown

_LIMITS = ("triangles", "materials")
_AXES = ("x", "y", "z")
_SYMMETRY_DECIMALS = 6
_MIN_TRIANGLE_AREA = 1e-12


def _validate_requirements(requirements):
    if not isinstance(requirements, dict):
        raise ValueError("constraints must be an object")
    for name, value in requirements.items():
        if name in _LIMITS:
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} constraint must be a positive integer")
        elif name == "symmetry":
            if value not in _AXES:
                raise ValueError("symmetry constraint must be x, y, or z")
        elif name == "no_degenerate_faces":
            if value is not True:
                raise ValueError("no_degenerate_faces constraint must be true")
        else:
            known = (*_LIMITS, "symmetry", "no_degenerate_faces")
            raise ValueError(unknown("Unknown mesh constraint", name, known))


def _triangle_area(first, second, third):
    ux, uy, uz = (b - a for a, b in zip(first, second))
    vx, vy, vz = (c - a for a, c in zip(first, third))
    return math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) / 2


def _check_face_areas(build):
    for group_index, (vertices, faces, _) in enumerate(build.groups, 1):
        for face_index, face in enumerate(faces, 1):
            first = vertices[face[0]]
            for triangle_index, (left, right) in enumerate(zip(face[1:], face[2:]), 1):
                area = _triangle_area(first, vertices[left], vertices[right])
                if area <= _MIN_TRIANGLE_AREA:
                    raise ValueError(
                        f"Degenerate face in group {group_index}, face {face_index}, "
                        f"fan triangle {triangle_index}: area {area:.6g} square studs "
                        f"(must exceed {_MIN_TRIANGLE_AREA:g})"
                    )


def _check_symmetry(vertices, axis):
    index = _AXES.index(axis)
    points = Counter(
        tuple(round(coordinate, _SYMMETRY_DECIMALS) for coordinate in point)
        for point in vertices
    )
    reflected = Counter()
    for point, count in points.items():
        mirror = point[:index] + (-point[index],) + point[index + 1 :]
        reflected[mirror] = count
    unmatched = points - reflected
    if unmatched:
        raise ValueError(
            f"Mesh fails {axis}-axis symmetry across {axis}=0: "
            f"{sum(unmatched.values())} unmatched vertices after rounding "
            f"to {_SYMMETRY_DECIMALS} decimal places in studs"
        )


def inspect_mesh(build, requirements):
    """Return JSON-ready mesh measurements and enforce requirements.

    The build must have valid polygons. Triangle and material limits are
    inclusive. Bounds are minimum and maximum XYZ coordinates in studs, or
    an empty list for a mesh without vertices. The optional area check uses
    each face's fan about its first vertex and rejects triangle areas at or
    below 1e-12 square studs. Symmetry reflects the vertex multiset across the
    named coordinate's zero plane, rounding each coordinate to 1e-6 studs.
    """
    _validate_requirements(requirements)
    vertices = [point for points, _, _ in build.groups for point in points]
    materials = {material for _, _, colors in build.groups for material in colors}
    coordinates = list(zip(*vertices))
    bounds = (
        [[min(axis) for axis in coordinates], [max(axis) for axis in coordinates]]
        if coordinates
        else []
    )
    report = {
        "triangles": build.triangles(),
        "materials": len(materials),
        "bounds": bounds,
    }

    for name in _LIMITS:
        limit = requirements.get(name)
        if limit is not None and report[name] > limit:
            raise ValueError(f"Mesh has {report[name]} {name}, exceeding limit {limit}")
    if "no_degenerate_faces" in requirements:
        _check_face_areas(build)
    if "symmetry" in requirements:
        _check_symmetry(vertices, requirements["symmetry"])
    return report
