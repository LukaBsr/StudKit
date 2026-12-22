"""Triangulate StudKit polygons in stud space using only the standard library."""

import math
from collections import defaultdict

_AREA_TOLERANCE = 1e-12


def _subtract(p, origin):
    return tuple(a - b for a, b in zip(p, origin))


def _cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _local_points(points):
    """Translate to the first point and scale to keep geometric tests relative."""
    origin = points[0]
    relative = [_subtract(point, origin) for point in points]
    extent = max(abs(value) for point in relative for value in point)
    if not math.isfinite(extent):
        # Opposite coordinates close to the largest float can overflow subtraction.
        return _local_points([tuple(value / 2 for value in point) for point in points])
    if not extent:
        return relative
    return [tuple(value / extent for value in point) for point in relative]


def _turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a, b, p):
    return all(
        min(x, y) - _AREA_TOLERANCE <= value <= max(x, y) + _AREA_TOLERANCE
        for x, y, value in zip(a, b, p)
    )


def _intersects(a, b, c, d):
    ab_c, ab_d = _turn(a, b, c), _turn(a, b, d)
    cd_a, cd_b = _turn(c, d, a), _turn(c, d, b)
    tolerance = _AREA_TOLERANCE
    if (
        ab_c > tolerance and ab_d < -tolerance or ab_c < -tolerance and ab_d > tolerance
    ) and (
        cd_a > tolerance and cd_b < -tolerance or cd_a < -tolerance and cd_b > tolerance
    ):
        return True
    return any(
        abs(turn) <= tolerance and _on_segment(start, end, point)
        for turn, start, end, point in (
            (ab_c, a, b, c),
            (ab_d, a, b, d),
            (cd_a, c, d, a),
            (cd_b, c, d, b),
        )
    )


def _project(local, label):
    # The sum of the signed fan areas gives the polygon normal, including for
    # concave polygons. Project along its dominant axis to preserve winding.
    area_vectors = [_cross(a, b) for a, b in zip(local[1:], local[2:])]
    normal = tuple(math.fsum(axis) for axis in zip(*area_vectors))
    drop = max(range(3), key=lambda axis: abs(normal[axis]))
    if abs(normal[drop]) <= _AREA_TOLERANCE:
        raise ValueError(f"{label} is degenerate")
    axes = ((drop + 1) % 3, (drop + 2) % 3)
    projected = [(point[axes[0]], point[axes[1]]) for point in local]
    if len(set(projected)) != len(projected):
        raise ValueError(f"{label} has coincident projected vertices")
    return projected, 1 if normal[drop] > 0 else -1


def _ear_clip(projected, winding, label):
    count = len(projected)
    edges = list(zip(projected, projected[1:] + projected[:1]))
    for i, (a, b) in enumerate(edges):
        for c, d in edges[i + 2 : count - (i == 0)]:
            if _intersects(a, b, c, d):
                raise ValueError(f"{label} has intersecting edges")

    corners = list(range(count))
    while len(corners) > 3:
        for index, middle in enumerate(corners):
            left = corners[index - 1]
            right = corners[(index + 1) % len(corners)]
            a, b, c = projected[left], projected[middle], projected[right]
            if winding * _turn(a, b, c) <= _AREA_TOLERANCE:
                continue
            if any(
                winding * _turn(a, b, p) >= -_AREA_TOLERANCE
                and winding * _turn(b, c, p) >= -_AREA_TOLERANCE
                and winding * _turn(c, a, p) >= -_AREA_TOLERANCE
                for corner in corners
                if corner not in (left, middle, right)
                for p in (projected[corner],)
            ):
                continue
            yield left, middle, right
            corners.pop(index)
            break
        else:
            raise ValueError(
                f"{label} cannot be triangulated without degenerate triangles"
            )
    yield tuple(corners)


def _face_triangles(points, face, label):
    local = _local_points([points[index] for index in face])
    if len(face) == 3:
        triangles = [(0, 1, 2)]
    else:
        projected, winding = _project(local, label)
        triangles = _ear_clip(projected, winding, label)
    result = []
    for a, b, c in triangles:
        normal = _cross(_subtract(local[b], local[a]), _subtract(local[c], local[a]))
        length = math.hypot(*normal)
        if length <= _AREA_TOLERANCE:
            raise ValueError(f"{label} contains a degenerate triangle")
        result.append(
            (face[a], face[b], face[c], tuple(value / length for value in normal))
        )
    return result


def _face_connections(faces):
    edges = defaultdict(list)
    for index, face in enumerate(faces):
        for a, b in zip(face, face[1:] + face[:1]):
            key = (a, b) if a < b else (b, a)
            edges[key].append((index, a < b))

    neighbors = [[] for _ in faces]
    boundary = set()
    for edge, uses in edges.items():
        if len(uses) == 1:
            boundary.add(uses[0][0])
            continue
        if len(uses) > 2:
            raise ValueError(f"Edge {edge} belongs to more than two faces")
        (a, dir_a), (b, dir_b) = uses
        multiplier = -1 if dir_a == dir_b else 1
        neighbors[a].append((b, multiplier))
        neighbors[b].append((a, multiplier))
    return neighbors, boundary


def _signed_volume(points, faces, triangles, component, windings):
    indices = sorted({vertex for index in component for vertex in faces[index]})
    local = dict(zip(indices, _local_points([points[index] for index in indices])))
    return math.fsum(
        windings[index] * _dot(local[a], _cross(local[b], local[c]))
        for index in component
        for a, b, c, _ in triangles[index]
    )


def _windings(points, faces, triangles):
    neighbors, boundary = _face_connections(faces)
    windings = [0] * len(faces)
    for seed, winding in enumerate(windings):
        if winding:
            continue
        windings[seed] = 1
        component = [seed]
        for index in component:
            for other, multiplier in neighbors[index]:
                required = windings[index] * multiplier
                if not windings[other]:
                    windings[other] = required
                    component.append(other)
                elif windings[other] != required:
                    raise ValueError(
                        f"Faces {index + 1} and {other + 1} have incompatible winding"
                    )
        if boundary.isdisjoint(component):
            volume = _signed_volume(points, faces, triangles, component, windings)
            if volume == 0:
                raise ValueError(f"Closed component at face {seed + 1} has zero volume")
            if volume < 0:
                for index in component:
                    windings[index] *= -1
    return windings


def triangulate(points, faces, paint):
    """Return (a, b, c, material, unit_normal) for each triangle in face order.

    Indices are zero based. Faces connect through shared index pairs. Closed
    components face outward, and open components retain their first face's
    orientation. Normals follow the resulting triangle winding.
    """
    if len(faces) != len(paint):
        raise ValueError("Expected one material per face")
    points = [tuple(point) for point in points]
    for point in points:
        if len(point) != 3 or not all(math.isfinite(value) for value in point):
            raise ValueError("Expected finite XYZ points")
    faces = [tuple(face) for face in faces]
    triangles = []
    for index, face in enumerate(faces):
        label = f"Face {index + 1}"
        if (
            len(face) < 3
            or any(
                type(vertex) is not int or not 0 <= vertex < len(points)
                for vertex in face
            )
            or len(set(face)) != len(face)
        ):
            raise ValueError(f"{label} has invalid vertex indices")
        triangles.append(_face_triangles(points, face, label))

    result = []
    for winding, material, face in zip(
        _windings(points, faces, triangles), paint, triangles
    ):
        for a, b, c, normal in face:
            if winding < 0:
                b, c = c, b
                normal = tuple(-value for value in normal)
            result.append((a, b, c, material, normal))
    return result
