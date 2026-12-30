"""Write a self-contained glTF 2.0 binary from native StudKit triangles."""

import json
import struct

from .native import triangle_uv

_HEADER = struct.Struct("<4sII")
_CHUNK = struct.Struct("<I4s")
_VERTEX = struct.Struct("<8f")
_POSITION = struct.Struct("<3f")

# Roblox rejects a single mesh above this many triangles.
MESH_TRIANGLES = 20_000
_LAYERS = ("Stone", "Glow")


def _chunk(tag, data, fill):
    padded = data + fill * (-len(data) % 4)
    return _CHUNK.pack(len(padded), tag) + padded


def split_mesh(triangles, limit=MESH_TRIANGLES):
    """Cut a large triangle list into parts, keeping connected pieces together.

    Pieces fill each part in the order of their first triangle. Only a piece
    that exceeds the limit by itself is cut, in face order.
    """
    if len(triangles) <= limit:
        return [triangles]
    parent = {}

    def root(vertex):
        while parent.setdefault(vertex, vertex) != vertex:
            parent[vertex] = vertex = parent[parent[vertex]]
        return vertex

    for a, b, c, *_ in triangles:
        parent[root(b)] = parent[root(c)] = root(a)
    pieces = {}
    for triangle in triangles:
        pieces.setdefault(root(triangle[0]), []).append(triangle)
    parts = [[]]
    for piece in pieces.values():
        if len(parts[-1]) + len(piece) > limit:
            parts.append([])
        for start in range(0, len(piece), limit):
            if start:
                parts.append([])
            parts[-1].extend(piece[start : start + limit])
    return [part for part in parts if part]


def split_colors(triangles, keys):
    """Give each palette color its own (label, triangles) pair.

    Studio lights a mesh as a whole, so glow colors need separate meshes. One
    color keeps an empty label.
    """
    colors = {}
    for triangle in triangles:
        colors.setdefault(triangle[3], []).append(triangle)
    if len(colors) == 1:
        return [("", triangles)]
    return [(glow_label(keys[index]), colors[index]) for index in sorted(colors)]


def glow_label(key):
    return key[:1].upper() + key[1:]


class _Writer:
    """Collect meshes, then assemble the binary file around them."""

    def __init__(self, keys):
        self.keys = keys
        self.binary = bytearray()
        self.views, self.accessors = [], []
        self.meshes, self.materials, self.nodes = [], [], []
        self.layers = {}

    def add(self, name, layers):
        """Store one mesh per layer part. Return each name suffix and index."""
        result = []
        for layer, (points, triangles) in zip(_LAYERS, layers):
            if not triangles:
                continue
            material = self._material(layer)
            colors = [("", triangles)]
            if layer == "Glow":
                colors = split_colors(triangles, self.keys)
            for label, group in colors:
                parts = split_mesh(group)
                for i, part in enumerate(parts, 1):
                    suffix = label + (f"Part{i}{layer}" if len(parts) > 1 else layer)
                    result.append((suffix, len(self.meshes)))
                    primitive = self._primitive(points, part, material)
                    self.meshes.append(
                        {"name": name + suffix, "primitives": [primitive]}
                    )
        return result

    def node(self, **fields):
        self.nodes.append(fields)
        return len(self.nodes) - 1

    def _material(self, layer):
        if layer not in self.layers:
            material = {
                "name": layer,
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": 0,
                    "roughnessFactor": 0.55,
                },
            }
            if layer == "Glow":
                material.update(emissiveTexture={"index": 0}, emissiveFactor=[1, 1, 1])
            self.layers[layer] = len(self.materials)
            self.materials.append(material)
        return self.layers[layer]

    def _primitive(self, points, triangles, material):
        offset = len(self.binary)
        used = set()
        for a, b, c, color, normal in triangles:
            for index, uv in zip((a, b, c), triangle_uv(color)):
                self.binary.extend(_VERTEX.pack(*points[index], *normal, *uv))
            used.update((a, b, c))

        view = len(self.views)
        self.views.append(
            {
                "buffer": 0,
                "byteOffset": offset,
                "byteLength": len(self.binary) - offset,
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
            attributes[semantic] = len(self.accessors)
            self.accessors.append(accessor)
        return {"attributes": attributes, "material": material, "mode": 4}

    def file(self, name, roots, png):
        scene = {"name": name}
        asset = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [scene]}
        if roots:
            scene["nodes"] = roots
            image = {
                "buffer": 0,
                "byteOffset": len(self.binary),
                "byteLength": len(png),
            }
            self.binary.extend(png)
            asset.update(
                bufferViews=[*self.views, image],
                accessors=self.accessors,
                nodes=self.nodes,
                meshes=self.meshes,
                materials=self.materials,
                buffers=[{"byteLength": len(self.binary)}],
                images=[
                    {
                        "name": "Palette",
                        "bufferView": len(self.views),
                        "mimeType": "image/png",
                    }
                ],
                textures=[{"sampler": 0, "source": 0}],
                samplers=[
                    {
                        "magFilter": 9728,
                        "minFilter": 9728,
                        "wrapS": 33071,
                        "wrapT": 33071,
                    }
                ],
            )
        text = json.dumps(asset, separators=(",", ":")).encode("utf-8")
        chunks = [_chunk(b"JSON", text, b" ")]
        if self.binary:
            chunks.append(_chunk(b"BIN\0", bytes(self.binary), b"\0"))
        length = _HEADER.size + sum(map(len, chunks))
        return _HEADER.pack(b"glTF", 2, length) + b"".join(chunks)


def glb_bytes(name, layers, png, keys=()):
    """Return a Y-up GLB with stud coordinates and an embedded palette PNG.

    The palette keys name the meshes of a glow layer with several colors.
    """
    writer = _Writer(keys)
    roots = [
        writer.node(name=name + suffix, mesh=mesh)
        for suffix, mesh in writer.add(name, layers)
    ]
    return writer.file(name, roots, png)


def scene_bytes(name, meshes, instances, png, keys=()):
    """Return a GLB with one node per instance and each (name, layers) mesh once."""
    writer = _Writer(keys)
    stored = [writer.add(*mesh) for mesh in meshes]
    roots = []
    for item in instances:
        placement = {}
        if any(item["at"]):
            placement["translation"] = item["at"]
        if item["rotation"] != [0, 0, 0, 1]:
            placement["rotation"] = item["rotation"]
        if item["scale"] != 1:
            placement["scale"] = [item["scale"]] * 3
        children = [
            writer.node(name=item["name"] + suffix, mesh=mesh)
            for suffix, mesh in stored[item["mesh"]]
        ]
        roots.append(writer.node(name=item["name"], **placement, children=children))
    return writer.file(name, roots, png)


def mesh_summary(glb):
    """Count stored meshes, the nodes that show them and their triangles."""
    length = struct.unpack_from("<I", glb, _HEADER.size)[0]
    asset = json.loads(glb[20 : 20 + length])
    sizes = [
        asset["accessors"][mesh["primitives"][0]["attributes"]["POSITION"]]["count"]
        // 3
        for mesh in asset.get("meshes", [])
    ]
    placed = [node["mesh"] for node in asset.get("nodes", []) if "mesh" in node]
    return dict(
        meshes=len(sizes),
        placed=len(placed),
        largest=max(sizes, default=0),
        triangles=sum(sizes[mesh] for mesh in placed),
    )
