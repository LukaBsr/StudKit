"""Native Y-up mesh and palette export. No external runtime required."""

import json
import struct
import zlib
from itertools import islice

from .hidden import trim


def triangle_uv(index):
    """Corner UVs inside one palette tile, measured from the top left."""
    if type(index) is not int or not 0 <= index < 16:
        raise ValueError("palette index must be 0..15")
    return tuple(
        ((index % 4 + x) / 4, 1 - (index // 4 + y) / 4)
        for x, y in ((0.26, 0.26), (0.74, 0.26), (0.5, 0.74))
    )


def _chunk(kind, payload):
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload))
    )


def palette_png(colors):
    """RGB8 PNG with tile zero in the lower left, like the legacy palette."""
    if not 1 <= len(colors) <= 16:
        raise ValueError("expected 1..16 colors")
    tiles = [bytes(c) * 32 for c in colors]
    tiles.extend([tiles[-1]] * (16 - len(tiles)))
    raw = b"".join((b"\0" + b"".join(tiles[i : i + 4])) * 32 for i in (12, 8, 4, 0))
    header = struct.pack(">IIBBBBB", 128, 128, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(raw))
        + _chunk(b"IEND", b"")
    )


def prepare(data, *, worker=None):
    """Triangulate every unique mesh once, in one request per layer.

    Return RGB colors and, for each mesh, a (points, triangles) pair per layer.
    A single model is its own only mesh. Anything that changes the exported
    triangles belongs between this function and encode.
    """
    from .triangulation import triangulate

    if worker is not None:
        triangulate = worker.triangulate
    palette = data["palette"]
    colors = [list(bytes.fromhex(rgb)) for rgb in palette.values()]
    indices = {key: i for i, key in enumerate(palette)}
    if "scene" in data:
        meshes = [mesh["groups"] for mesh in data["scene"]["meshes"]]
    else:
        meshes = [data["groups"]]
    result = [[] for _ in meshes]
    for layer in zip(*meshes, strict=True):
        points, faces, paint = [], [], []
        for vertices, polygons, materials in layer:
            offset = len(points)
            points.extend(vertices)
            faces.extend(
                [tuple(offset + i for i in face) for face in polygons]
                if offset
                else polygons
            )
            paint.extend(materials)
        triangles = iter(triangulate(points, faces, paint))
        offset = 0
        for target, (vertices, polygons, _) in zip(result, layer):
            count = sum(len(face) - 2 for face in polygons)
            target.append(
                (
                    vertices,
                    [
                        (a - offset, b - offset, c - offset, indices[m], normal)
                        for a, b, c, m, normal in islice(triangles, count)
                    ],
                )
            )
            offset += len(vertices)
    return colors, result


def flatten(data, meshes):
    """Return the whole model as one (points, triangles) pair per layer."""
    order = [0]
    if "scene" in data:
        order = [item["mesh"] for item in data["scene"]["instances"]]
    layers = []
    for layer, (points, _, _) in enumerate(data["groups"]):
        offset, result = 0, []
        for index in order:
            vertices, triangles = meshes[index][layer]
            result.extend(
                [
                    (a + offset, b + offset, c + offset, m, normal)
                    for a, b, c, m, normal in triangles
                ]
                if offset
                else triangles
            )
            offset += len(vertices)
        if offset != len(points):
            raise ValueError("scene instances differ from the model geometry")
        layers.append((points, result))
    if sum(len(triangles) for _, triangles in layers) != data["triangles"]:
        raise ValueError("native triangle count differs from recipe")
    return layers


def shapes(name, colors, layers):
    """Return one-based vertex and material indices for Luau."""
    return dict(
        colors=colors,
        models={
            name: [
                [points, [[a + 1, b + 1, c + 1, m + 1] for a, b, c, m, _ in tris]]
                for points, tris in layers
            ]
        },
    )


def compact(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")


def encode(data, meshes, png):
    """Write prepared meshes to a GLB, with shared meshes for a scene."""
    from .glb import glb_bytes, scene_bytes

    keys = tuple(data["palette"])
    if "scene" not in data:
        return glb_bytes(data["name"], meshes[0], png, keys)
    scene = data["scene"]
    named = [(mesh["name"], layers) for mesh, layers in zip(scene["meshes"], meshes)]
    return scene_bytes(data["name"], named, scene["instances"], png, keys)


def model_glb(data, *, worker=None, trim_hidden=False):
    """Return only the GLB of a build result."""
    colors, meshes = prepare(data, worker=worker)
    if trim_hidden:
        meshes = trim(meshes)
    return encode(data, meshes, palette_png(colors))


def artifacts(data, *, worker=None, trim_hidden=False):
    """Return every native file of a build result by name.

    trim_hidden drops enclosed triangles from the GLB and changes no other file.
    """
    from .studio import studio_script

    name = data["name"]
    colors, meshes = prepare(data, worker=worker)
    files = {
        "Shapes.json": compact(shapes(name, colors, flatten(data, meshes))),
        "Palette.png": palette_png(colors),
    }
    if trim_hidden:
        meshes = trim(meshes)
    files[name + ".glb"] = encode(data, meshes, files["Palette.png"])
    if "collisions" in data:
        files["Collisions.json"] = compact(data["collisions"])
    if data.get("collisions"):
        files[name + ".studio.luau"] = studio_script(data).encode("utf-8")
    return files


def outdated(name, files):
    """Name the optional files that an earlier export may have left behind.

    Boxes of a previous version would no longer match the exported model.
    """
    return {"Collisions.json", name + ".studio.luau"} - set(files)
