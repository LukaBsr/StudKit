"""Remember where a scene places each model so that equal meshes are stored once."""

import math
from collections import Counter

# Position, image of the +Z axis on the ground, uniform scale and handedness.
ORIGIN = ((0, 0, 0), (0, 1), 1, False)


def moved(placement, transform):
    """Follow a placement through one transform from scene.placements."""
    (x, y, z), front, size, mirrored = placement
    dx, dy, dz, c, s, scale, cosine, sine, axis = transform

    def turn(x, z, dx=0, dz=0):
        u = dx + c * x + s * z
        v = dz - s * x + c * z
        if axis == "x":
            u = -u
        if axis == "z":
            v = -v
        return cosine * u + sine * v, cosine * v - sine * u

    x, z = turn(x, z, dx, dz)
    return (
        (x, dy + scale * y, z),
        turn(*front),
        scale * size,
        mirrored != bool(axis),
    )


def _mirror(groups):
    """Reflect X and reverse the faces, so no node needs a negative scale."""
    return [
        ([(-x, y, z) for x, y, z in points], [face[::-1] for face in faces], paint)
        for points, faces, paint in groups
    ]


def _quaternion(front):
    half = math.atan2(*front) / 2
    y, w = round(math.sin(half), 9) + 0.0, round(math.cos(half), 9) + 0.0
    return [0, y if w else abs(y), 0, w]


def share(placed):
    """Return unique meshes and named instances of (model, groups, placement).

    A mirrored placement gets its own mesh. Reflections along X and Z differ by
    half a turn, so one mirrored mesh serves both.
    """
    meshes, instances = [], []
    known = {}
    shapes, copies = Counter(), Counter()
    for model, groups, (position, front, scale, mirrored) in placed:
        label = model[:1].upper() + model[1:]
        counts = tuple(len(part) for group in groups for part in group)
        same = known.setdefault((label, mirrored, counts), [])
        mesh = next((i for i, other in same if other == groups), None)
        if mesh is None:
            mesh = len(meshes)
            same.append((mesh, groups))
            shapes[label] += 1
            meshes.append(
                dict(
                    name=f"{label}Mesh{shapes[label]}",
                    groups=_mirror(groups) if mirrored else groups,
                )
            )
        copies[label] += 1
        instances.append(
            dict(
                name=f"{label}_{copies[label]}",
                mesh=mesh,
                at=[value + 0.0 for value in position],
                rotation=_quaternion(front),
                scale=scale,
            )
        )
    return dict(meshes=meshes, instances=instances)
