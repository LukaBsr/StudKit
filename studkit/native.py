"""Native Y-up mesh and palette export. No external runtime required."""

import json
import struct
import zlib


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
    """Triangulate once for all output formats, retaining both layer slots."""
    from .triangulation import triangulate

    if worker is not None:
        triangulate = worker.triangulate
    palette = data["palette"]
    colors = [list(bytes.fromhex(rgb)) for rgb in palette.values()]
    indices = {key: i for i, key in enumerate(palette)}
    layers = []
    for points, faces, paint in data["groups"]:
        tris = [
            (a, b, c, indices[m], normal)
            for a, b, c, m, normal in triangulate(points, faces, paint)
        ]
        layers.append((points, tris))
    if sum(len(tris) for _, tris in layers) != data["triangles"]:
        raise ValueError("native triangle count differs from recipe")
    return colors, layers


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


def artifacts(data, *, worker=None):
    from .glb import glb_bytes

    colors, layers = prepare(data, worker=worker)
    files = {
        "Shapes.json": compact(shapes(data["name"], colors, layers)),
        "Palette.png": palette_png(colors),
    }
    files[data["name"] + ".glb"] = glb_bytes(data["name"], layers, files["Palette.png"])
    if "collisions" in data:
        files["Collisions.json"] = compact(data["collisions"])
    return files
