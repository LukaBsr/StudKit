"""Indexed solids in stud space with one material name per polygon."""

from dataclasses import dataclass

from .bevel import beveled_box


@dataclass
class Solid:
    points: list
    faces: list
    paint: list


def box(center, size, material, bevel=0, segments=1):
    points, faces = beveled_box(center, size, bevel, segments)
    return Solid(points, faces, [material] * len(faces))


def emit(b, solid):
    """Append faces to the correct layers without duplicating shared vertices."""
    for glow in (False, True):
        indices = {}
        points, faces, paint = b.groups[int(glow)]
        for face, material in zip(solid.faces, solid.paint, strict=True):
            if (material in b.glow) != glow:
                continue
            for v in face:
                if v not in indices:
                    indices[v] = len(points)
                    points.append(solid.points[v])
            faces.append(tuple(indices[v] for v in face))
            paint.append(material)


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


def boolean(op, left, right):
    """Combine closed inputs, tagging new cut surfaces with the cutter material."""
    if op not in ("union", "difference", "intersection"):
        raise ValueError("Expected union, difference or intersection")
    try:
        import manifold3d as md
        import numpy as np
    except ImportError as exc:
        raise ValueError(
            "Boolean operations require pip install studkit[solids]"
        ) from exc
    from .triangulation import triangulate

    names = list(dict.fromkeys([*left.paint, *right.paint]))
    ids = {name: i for i, name in enumerate(names)}

    def convert(source):
        triangles = triangulate(source.points, source.faces, source.paint)
        if not triangles:
            raise ValueError("Expected a nonempty solid")
        mesh = md.Mesh64(
            np.array(source.points, dtype=np.float64),
            np.array([t[:3] for t in triangles], dtype=np.uint64),
            face_id=np.array([ids[t[3]] for t in triangles], dtype=np.uint64),
        )
        body = md.Manifold(mesh)
        if body.status() != md.Error.NoError:
            raise ValueError(f"Invalid closed solid ({body.status()})")
        return body

    a, b = convert(left), convert(right)
    if op == "union":
        result = a + b
    elif op == "intersection":
        result = a ^ b
    else:
        result = a - b
    if result.status() != md.Error.NoError or result.is_empty():
        raise ValueError(f"{op} produced an empty or invalid solid")
    mesh = result.to_mesh64()
    return Solid(
        [tuple(p) for p in mesh.vert_properties.tolist()],
        [tuple(t) for t in mesh.tri_verts.tolist()],
        [names[i] for i in mesh.face_id],
    )
