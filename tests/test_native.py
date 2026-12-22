import json
import struct
import unittest
import zlib

from studkit.__main__ import build
from studkit.native import artifacts, palette_png, triangle_uv
from studkit.studscript import parse


class NativeTests(unittest.TestCase):
    def test_png_and_uv_agree(self):
        colors = [(i, 100 + i, 255 - i) for i in range(16)]
        png = palette_png(colors)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        size = struct.unpack_from(">I", png, 33)[0]
        raw = zlib.decompress(png[41 : 41 + size])
        self.assertEqual(len(raw), 385 * 128)
        for i, color in enumerate(colors):
            for u, v in triangle_uv(i):
                index = int(v * 128) * 385 + 1 + int(u * 128) * 3
                self.assertEqual(raw[index : index + 3], bytes(color))
        for value in (16, -1, True):
            with self.assertRaises(ValueError):
                triangle_uv(value)

    def test_shapes(self):
        data = build({"model": "block"})
        files = artifacts(data)
        self.assertEqual(files, artifacts(data))
        self.assertNotIn("Collisions.json", files)
        obj = json.loads(files["Shapes.json"])
        solid, glow = obj["models"]["block"]
        self.assertEqual(glow, [[], []])
        self.assertEqual(len(solid[1]), 12)
        for a, b, c, m in solid[1]:
            self.assertTrue(all(1 <= n <= 8 for n in (a, b, c)))
            self.assertEqual(m, 1)
        self.assertEqual(obj["colors"][0], [62, 82, 101])

    def test_inn(self):
        data = build(
            parse(
                "building Test {\ninn low floors=2\ninterior tavern\ncollisions automatic\n}"
            )
        )
        files = artifacts(data)
        self.assertEqual(len(json.loads(files["Collisions.json"])), 65)
        layers = json.loads(files["Shapes.json"])["models"]["Test"]
        self.assertTrue(all(layer[1] for layer in layers))
        self.assertEqual(sum(len(f) for v, f in layers), data["triangles"])
