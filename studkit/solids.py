"""Indexed solids in stud space with one material name per polygon."""

import inspect
from dataclasses import dataclass

from .bevel import beveled_box
from .parameters import MATERIAL, limits, within
from .triangulation import triangulate


@dataclass
class Solid:
    points: list
    faces: list
    paint: list


def box(center, size, material, bevel=0, segments=1):
    points, faces = beveled_box(center, size, bevel, segments)
    return Solid(points, faces, [material] * len(faces))


def checked_triangles(solid, *, budget=None):
    """Validate the complete boundary before material layers are separated."""
    if not solid.faces or len(solid.paint) != len(solid.faces):
        raise ValueError("A solid needs one material per face")
    if any(not isinstance(m, str) or not m.strip() for m in solid.paint):
        raise ValueError("Expected material names")
    if budget is not None and (
        type(budget) is not int or sum(len(f) - 2 for f in solid.faces) > budget
    ):
        raise ValueError("Solid exceeds triangle budget")
    triangles = triangulate(solid.points, solid.faces, solid.paint)
    edges = set()
    for a, b, c, _, _ in triangles:
        for i, j in ((a, b), (b, c), (c, a)):
            if (i, j) in edges:
                raise ValueError("Repeated directed edge")
            edges.add((i, j))
    if any((j, i) not in edges for i, j in edges):
        raise ValueError("Expected a closed solid")
    return triangles


def emit(b, solid, *, budget=None):
    """Append faces to the correct layers without duplicating shared vertices."""
    triangles = checked_triangles(solid, budget=budget)
    for glow in (False, True):
        indices = {}
        points, faces, paint = b.groups[int(glow)]
        for a1, a2, a3, material, _ in triangles:
            face = (a1, a2, a3)
            if (material in b.glow) != glow:
                continue
            for v in face:
                if v not in indices:
                    indices[v] = len(points)
                    points.append(solid.points[v])
            faces.append(tuple(indices[v] for v in face))
            paint.append(material)


OPERATIONS = ["union", "difference", "intersection"]


@limits(op=OPERATIONS, material=MATERIAL, tool_material=MATERIAL)
def solid_model(
    b,
    detail,
    *,
    w=2,
    h=2,
    d=2,
    x=0,
    y=0,
    z=0,
    material="slate",
    bevel=0,
    segments=1,
    op=None,
    **tool,
):
    """A box with optional bevels, combined with a tool box when op is set."""
    base = box((x, y, z), (w, h, d), material, bevel, segments)
    if op is not None:
        cutter = tool_box(**tool)
        base = boolean(op, base, cutter)
    elif tool:
        raise ValueError("Tool parameters require op")
    emit(b, base)


def tool_box(
    *,
    tool_w=1,
    tool_h=1,
    tool_d=3,
    tool_x=0,
    tool_y=0,
    tool_z=0,
    tool_material="edge",
    tool_bevel=0,
    tool_segments=1,
):
    return box(
        (tool_x, tool_y, tool_z),
        (tool_w, tool_h, tool_d),
        tool_material,
        tool_bevel,
        tool_segments,
    )


def _with_tool(model):
    """Publish the tool parameters in place of the catch-all argument."""
    *own, _ = inspect.signature(model).parameters.values()
    return inspect.Signature([*own, *inspect.signature(tool_box).parameters.values()])


solid_model.__signature__ = _with_tool(solid_model)


def boolean(op, left, right):
    """Combine closed inputs, tagging new cut surfaces with the cutter material."""
    within(solid_model, op=op)
    try:
        import manifold3d as md
        import numpy as np
    except ImportError as exc:
        raise ValueError(
            "Boolean operations require pip install studkit[solids]"
        ) from exc

    inputs = [checked_triangles(left), checked_triangles(right)]
    names = list(dict.fromkeys([*left.paint, *right.paint]))
    ids = {name: i for i, name in enumerate(names)}

    def convert(source, triangles):
        mesh = md.Mesh64(
            np.array(source.points, dtype=np.float64),
            np.array([t[:3] for t in triangles], dtype=np.uint64),
            face_id=np.array([ids[t[3]] for t in triangles], dtype=np.uint64),
        )
        body = md.Manifold(mesh)
        if body.status() != md.Error.NoError:
            raise ValueError(f"Invalid closed solid ({body.status()})")
        return body

    a, b = convert(left, inputs[0]), convert(right, inputs[1])
    if op == "union":
        result = a + b
    elif op == "intersection":
        result = a ^ b
    else:
        result = a - b
    if result.status() != md.Error.NoError or result.is_empty():
        raise ValueError(f"{op} produced an empty or invalid solid")
    mesh = result.to_mesh64()
    solid = Solid(
        [tuple(p) for p in mesh.vert_properties.tolist()],
        [tuple(t) for t in mesh.tri_verts.tolist()],
        [names[i] for i in mesh.face_id],
    )
    oriented = checked_triangles(solid)
    if any(t[:3] != face for t, face in zip(oriented, solid.faces, strict=True)):
        raise ValueError("Enclosed cavities cannot retain winding in native exports")
    return solid
