import base64
import json
import struct
import unittest

from studkit.glb import glb_bytes
from studkit.native import triangle_uv

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGMQMgkDAAD4AJ3MaiF4AAAAAElFTkSuQmCC"
)


class GlbTests(unittest.TestCase):
    def unpack_glb(self, glb):
        self.assertEqual(struct.unpack_from("<4sII", glb), (b"glTF", 2, len(glb)))
        chunks = []
        cursor = 12
        while cursor < len(glb):
            size, tag = struct.unpack_from("<I4s", glb, cursor)
            self.assertEqual(size % 4, 0)
            cursor += 8
            chunks.append((tag, glb[cursor : cursor + size]))
            cursor += size
        self.assertEqual(cursor, len(glb))
        self.assertEqual(chunks[0][0], b"JSON")
        if len(chunks) == 1:
            return json.loads(chunks[0][1]), b""
        self.assertEqual([tag for tag, _ in chunks], [b"JSON", b"BIN\0"])
        return json.loads(chunks[0][1]), chunks[1][1]

    def accessor_values(self, asset, binary, index):
        accessor = asset["accessors"][index]
        view = asset["bufferViews"][accessor["bufferView"]]
        self.assertEqual(accessor["componentType"], 5126)
        components = {"VEC2": 2, "VEC3": 3}[accessor["type"]]
        start = view["byteOffset"] + accessor["byteOffset"]
        return [
            struct.unpack_from(
                f"<{components}f", binary, start + i * view["byteStride"]
            )
            for i in range(accessor["count"])
        ]

    def test_meshes_and_embedded_palette(self):
        points = [(1.1, 2, 3), (4.4, 2, 3), (1.1, 6, 3), (500, 500, 500)]
        layers = [
            (points, [(0, 1, 2, 0, (0, 0, 1))]),
            (points, [(2, 1, 0, 15, (0, 0, -1))]),
        ]
        asset, binary = self.unpack_glb(glb_bytes("Portal", layers, PNG))
        self.assertEqual(asset["asset"]["version"], "2.0")
        self.assertEqual(asset["scenes"][asset["scene"]]["nodes"], [0, 1])
        self.assertEqual(
            [node["name"] for node in asset["nodes"]], ["PortalStone", "PortalGlow"]
        )
        for layer, node in enumerate(asset["nodes"]):
            with self.subTest(layer=layer):
                points, ((a, b, c, color, normal),) = layers[layer]
                primitive = asset["meshes"][node["mesh"]]["primitives"][0]
                self.assertEqual(primitive["mode"], 4)
                self.assertEqual(primitive["material"], layer)
                self.assertNotIn("indices", primitive)
                attrs = primitive["attributes"]
                vertices = self.accessor_values(asset, binary, attrs["POSITION"])
                for actual, expected in zip(
                    vertices, (points[a], points[b], points[c])
                ):
                    for x, y in zip(actual, expected):
                        self.assertAlmostEqual(x, y, places=6)
                position = asset["accessors"][attrs["POSITION"]]
                self.assertEqual(
                    position["min"], [min(axis) for axis in zip(*vertices)]
                )
                self.assertEqual(
                    position["max"], [max(axis) for axis in zip(*vertices)]
                )
                self.assertEqual(
                    self.accessor_values(asset, binary, attrs["NORMAL"]), [normal] * 3
                )
                uvs = self.accessor_values(asset, binary, attrs["TEXCOORD_0"])
                for actual, expected in zip(uvs, triangle_uv(color)):
                    for x, y in zip(actual, expected):
                        self.assertAlmostEqual(x, y)

        materials = asset["materials"]
        self.assertNotIn("emissiveTexture", materials[0])
        self.assertEqual(materials[1]["emissiveFactor"], [1, 1, 1])
        texture_index = materials[1]["emissiveTexture"]["index"]
        for material in materials:
            self.assertEqual(
                material["pbrMetallicRoughness"]["baseColorTexture"]["index"],
                texture_index,
            )
        texture = asset["textures"][texture_index]
        image = asset["images"][texture["source"]]
        self.assertEqual(image["mimeType"], "image/png")
        view = asset["bufferViews"][image["bufferView"]]
        start = view["byteOffset"]
        end = start + view["byteLength"]
        self.assertEqual(binary[start:end], PNG)
        self.assertEqual(asset["buffers"][view["buffer"]]["byteLength"], end)
        self.assertEqual(binary[end:], b"\0" * (-end % 4))

    def test_glow_only_uses_first_material(self):
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
        layers = [([], []), (points, [(0, 1, 2, 4, (0, 0, 1))])]
        asset, _ = self.unpack_glb(glb_bytes("Lantern", layers, PNG))
        self.assertEqual([node["name"] for node in asset["nodes"]], ["LanternGlow"])
        self.assertEqual(asset["meshes"][0]["primitives"][0]["material"], 0)
        self.assertEqual(asset["materials"][0]["emissiveFactor"], [1, 1, 1])
