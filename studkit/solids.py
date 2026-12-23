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
    b, detail, *, w=2, h=2, d=2, x=0, y=0, z=0, material="slate", bevel=0, segments=1
):
    emit(b, box((x, y, z), (w, h, d), material, bevel, segments))
