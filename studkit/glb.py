"""Write a self-contained glTF 2.0 binary from native StudKit triangles."""

import json
import struct

from .native import triangle_uv

_HEADER = struct.Struct("<4sII")
_CHUNK = struct.Struct("<I4s")
_VERTEX = struct.Struct("<8f")
_POSITION = struct.Struct("<3f")


def _chunk(tag, data, fill):
    padded = data + fill * (-len(data) % 4)
    return _CHUNK.pack(len(padded), tag) + padded


def _primitive(asset, binary, points, triangles, material):
    offset = len(binary)
    used = set()
    for a, b, c, color, normal in triangles:
        for index, uv in zip((a, b, c), triangle_uv(color)):
            binary.extend(_VERTEX.pack(*points[index], *normal, *uv))
        used.update((a, b, c))

    view = len(asset["bufferViews"])
    asset["bufferViews"].append(
        {
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(binary) - offset,
            "byteStride": _VERTEX.size,
            "target": 34962,
        }
    )
    attributes = {}
    for semantic, byte_offset, kind in (
        ("POSITION", 0, "VEC3"),
        ("NORMAL", 12, "VEC3"),
        ("TEXCOORD_0", 24, "VEC2"),
    ):
        accessor = {
            "bufferView": view,
            "byteOffset": byte_offset,
            "componentType": 5126,
            "count": len(triangles) * 3,
            "type": kind,
        }
        if semantic == "POSITION":
            # The bounds must describe the float32 values stored in the buffer.
            for label, fn in (("min", min), ("max", max)):
                bounds = [
                    fn(points[index][axis] for index in used) for axis in range(3)
                ]
                accessor[label] = _POSITION.unpack(_POSITION.pack(*bounds))
        attributes[semantic] = len(asset["accessors"])
        asset["accessors"].append(accessor)
    return {"attributes": attributes, "material": material, "mode": 4}


def glb_bytes(name, layers, png):
    """Return a Y-up GLB with stud coordinates and an embedded palette PNG."""
    scene = {"name": name}
    asset = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [scene]}
    binary = bytearray()
    meshes = []
    nodes = []
    materials = []
    for layer, (points, triangles) in enumerate(layers):
        if not triangles:
            continue
        if not meshes:
            asset["bufferViews"] = []
            asset["accessors"] = []
        layer_name = name + ("Glow" if layer else "Stone")
        material = {
            "name": "Glow" if layer else "Stone",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0},
                "metallicFactor": 0,
                "roughnessFactor": 0.55,
            },
        }
        if layer:
            material.update(emissiveTexture={"index": 0}, emissiveFactor=[1, 1, 1])
        primitive = _primitive(asset, binary, points, triangles, len(materials))
        nodes.append({"name": layer_name, "mesh": len(meshes)})
        meshes.append({"name": layer_name, "primitives": [primitive]})
        materials.append(material)

    if meshes:
        scene["nodes"] = list(range(len(nodes)))
        image_view = len(asset["bufferViews"])
        asset["bufferViews"].append(
            {"buffer": 0, "byteOffset": len(binary), "byteLength": len(png)}
        )
        binary.extend(png)
        asset.update(
            nodes=nodes,
            meshes=meshes,
            materials=materials,
            buffers=[{"byteLength": len(binary)}],
            images=[
                {"name": "Palette", "bufferView": image_view, "mimeType": "image/png"}
            ],
            textures=[{"sampler": 0, "source": 0}],
            samplers=[
                {"magFilter": 9728, "minFilter": 9728, "wrapS": 33071, "wrapT": 33071}
            ],
        )

    chunks = [
        _chunk(b"JSON", json.dumps(asset, separators=(",", ":")).encode("utf-8"), b" ")
    ]
    if binary:
        chunks.append(_chunk(b"BIN\0", bytes(binary), b"\0"))
    return _HEADER.pack(b"glTF", 2, _HEADER.size + sum(map(len, chunks))) + b"".join(
        chunks
    )
