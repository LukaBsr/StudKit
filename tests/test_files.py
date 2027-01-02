"""Names and fields that games and tools read, as described in docs/files.md."""

import json
import math
import re
import struct
import unittest
import zlib
from pathlib import Path

from studkit.native import artifacts
from studkit.pipeline import build, load_recipe
from studkit.registry import GLOW
from studkit.studscript import parse

GUIDE = Path("docs/files.md").read_text(encoding="utf-8")
REFERENCE = Path(__file__).with_name("reference")


def block(language, after):
    """Return the first code block of a language after a heading of the guide."""
    text = GUIDE[GUIDE.index(after) :]
    return re.search(rf"```{language}\n(.*?)```", text, re.S)[1]


def scene(body, **settings):
    text = f"building Yard {{\n detail low\n require triangles <= 200000\n{body}\n}}"
    return build({**parse(text), **settings})


def asset(data):
    glb = artifacts(data)[data["name"] + ".glb"]
    length = struct.unpack_from("<I", glb, 12)[0]
    return json.loads(glb[20 : 20 + length]), glb[28 + length :]


def tree(data):
    """Return each instance with its (node, mesh) children, in file order."""
    found, _ = asset(data)
    nodes, meshes = found["nodes"], found["meshes"]
    return {
        nodes[root]["name"]: [
            (nodes[child]["name"], meshes[nodes[child]["mesh"]]["name"])
            for child in nodes[root].get("children", [])
        ]
        for root in found["scenes"][0]["nodes"]
    }


def instances(body):
    return list(tree(scene(body)))


def shapes(data):
    return json.loads(artifacts(data)["Shapes.json"])


def extent(points):
    return [[fn(p[axis] for p in points) for axis in range(3)] for fn in (min, max)]


def placed_corners(data):
    """Return every corner of the GLB in the space of the whole model."""
    found, binary = asset(data)
    result = []
    for root in found["scenes"][0]["nodes"]:
        node = found["nodes"][root]
        at = node.get("translation", [0, 0, 0])
        _, y, _, w = node.get("rotation", [0, 0, 0, 1])
        angle, size = 2 * math.atan2(y, w), node.get("scale", [1])[0]
        c, s = math.cos(angle) * size, math.sin(angle) * size
        for child in node.get("children", [root]):
            mesh = found["meshes"][found["nodes"][child]["mesh"]]
            accessor = found["accessors"][
                mesh["primitives"][0]["attributes"]["POSITION"]
            ]
            view = found["bufferViews"][accessor["bufferView"]]
            for i in range(accessor["count"]):
                start = view["byteOffset"] + i * view["byteStride"]
                px, py, pz = struct.unpack_from("<3f", binary, start)
                result.append(
                    (
                        at[0] + c * px + s * pz,
                        at[1] + size * py,
                        at[2] - s * px + c * pz,
                    )
                )
    return result


class NameTests(unittest.TestCase):
    def test_guide_example(self):
        lines = block("text", "## Names in the GLB").splitlines()
        expected, instance = {}, None
        for line in lines:
            words = line.split()
            if line.startswith(" "):
                self.assertEqual(words[1], "mesh")
                expected[instance].append((words[0], words[2]))
            else:
                instance = words[0]
                expected[instance] = []
        recipe = block("studscript", "## Names in the GLB")
        self.assertEqual(tree(build(parse(recipe))), expected)

    def test_single_model(self):
        for text, names in (
            ("hall low", ["hallStone", "hallAmberGlow", "hallVioletGlow"]),
            ("streetlamp\nname Lamp", ["LampStone", "LampGlow"]),
            ("bench", ["benchStone"]),
        ):
            found, _ = asset(build(parse(text)))
            for kind in ("nodes", "meshes"):
                self.assertEqual([item["name"] for item in found[kind]], names)

    def test_endings(self):
        endings = {key.capitalize() + "Glow" for key in GLOW}
        table = GUIDE[GUIDE.index("| Ending |") : GUIDE.index("A layer without")]
        self.assertEqual(set(re.findall(r"`([A-Z][a-z]+Glow)`", table)), endings)
        for pane in sorted(GLOW - {"violet"}):
            names = dict(tree(scene(f"hall pane={pane}"))["Hall_1"])
            self.assertEqual(
                set(names),
                {"Hall_1Stone", f"Hall_1{pane.capitalize()}Glow", "Hall_1VioletGlow"},
            )

    def test_numbers(self):
        for body, expected in (
            ("chair\ntable\nchair", "Chair_1 Table_1 Chair_2"),
            ("group {\nchair\ntable\n}\nchair", "Chair_1 Table_1 Chair_2"),
            (
                "repeat 2 step 9 0 0 group {\nchair\nbench\n}",
                "Chair_1 Bench_1 Chair_2 Bench_2",
            ),
        ):
            self.assertEqual(" ".join(instances(body)), expected)

    def test_patterns_start_with_the_original(self):
        for body, places in (
            ("repeat 3 step 5 0 0 chair at 1 0 0", [(1, 0), (6, 0), (11, 0)]),
            ("radial 4 chair at 0 0 10", [(0, 10), (10, 0), (0, -10), (-10, 0)]),
            ("mirror x chair at 4 0 1", [(4, 1), (-4, 1)]),
            ("mirror z chair at 1 0 4", [(1, 4), (1, -4)]),
        ):
            found, _ = asset(scene(body))
            roots = [found["nodes"][i] for i in found["scenes"][0]["nodes"]]
            names = [f"Chair_{i}" for i in range(1, len(places) + 1)]
            self.assertEqual([node["name"] for node in roots], names)
            for node, (x, z) in zip(roots, places, strict=True):
                self.assertAlmostEqual(node["translation"][0], x)
                self.assertAlmostEqual(node["translation"][2], z)

    def test_composed_models(self):
        tavern = instances("inn\ninterior tavern")
        self.assertEqual(tavern[0], "Lodge_1")
        self.assertNotIn("Inn_1", tavern)
        for trade, interior in (
            ("shop", "retail"),
            ("forge", "workshop"),
            ("tower", "guard"),
        ):
            found = instances(f"{trade} interior={interior}")
            self.assertEqual(found[0], trade.capitalize() + "_1")
            self.assertGreater(len(found), 1)
        for body in ("market shop=2 inn=1 seed=1", "district pairs=1"):
            kinds = {name.split("_")[0] for name in instances(body)}
            self.assertLessEqual({"Road", "Plaza", "Bench", "Streetlamp"}, kinds)
        market = instances("market shop=2 inn=1 seed=1")
        self.assertLessEqual({"Shop_1", "Shop_2", "Inn_1"}, set(market))

    def test_meshes_are_shared_when_equal(self):
        def meshes(body):
            return [pairs[0][1] for pairs in tree(scene(body)).values()]

        one, two = "ChairMesh1Stone", "ChairMesh2Stone"
        self.assertEqual(meshes("chair\nchair at 9 0 0 rotate 45 scale 2"), [one] * 2)
        self.assertEqual(
            meshes("chair\nchair accent=purple\nchair at 9 0 0"), [one, two, one]
        )
        self.assertEqual(meshes("mirror x chair at 4 0 0"), [one, two])

    def test_new_parts_at_the_end_keep_earlier_names(self):
        text = "chair\nmirror x bench at 5 0 0\nhall at 0 0 40"
        before = tree(scene(text))
        for extra in ("chair accent=purple", "bench", "hall floors=2 at 0 0 90"):
            after = tree(scene(f"{text}\n{extra}"))
            self.assertEqual({k: after[k] for k in before}, before)
            self.assertEqual(len(after), len(before) + 1)


class SpaceTests(unittest.TestCase):
    def test_units_and_axes(self):
        cube = extent(placed_corners(scene("block")))
        self.assertEqual(cube, [[-1, 0, -1], [1, 2, 1]])
        # Stairs climb toward the front, which is +Z.
        steps = placed_corners(scene("stairs steps=4 rise=0.5 tread=1.5"))
        top = [z for _, y, z in steps if y == 2]
        self.assertEqual(extent(steps), [[-4, 0, -3], [4, 2, 3]])
        self.assertEqual((min(top), max(top)), (1.5, 3))

    def test_glb_and_shapes_share_one_space(self):
        for name in ("patterns", "tavern", "family"):
            data = build(load_recipe(REFERENCE / f"{name}.stud"))
            layers = shapes(data)["models"][data["name"]]
            points = [p for layer in layers for p in layer[0]]
            for a, b in zip(extent(placed_corners(data)), extent(points)):
                for x, y in zip(a, b):
                    self.assertAlmostEqual(x, y, places=4)


class ShapeTests(unittest.TestCase):
    def test_fields(self):
        for path in sorted(REFERENCE.glob("*.stud")):
            if " op=" in path.read_text(encoding="utf-8"):
                continue
            data = build(load_recipe(path))
            found = shapes(data)
            with self.subTest(path.name):
                self.assertLessEqual({"colors", "models"}, set(found))
                self.assertEqual(list(found["models"]), [data["name"]])
                colors, layers = found["colors"], found["models"][data["name"]]
                self.assertEqual(len(layers), 2)
                for color in colors:
                    self.assertEqual(len(color), 3)
                    self.assertTrue(all(type(v) is int and 0 <= v < 256 for v in color))
                glowing = {list(data["palette"]).index(key) + 1 for key in GLOW}
                for (points, triangles), glow in zip(layers, (False, True)):
                    self.assertTrue(all(len(point) == 3 for point in points))
                    for *corners, color in triangles:
                        self.assertEqual(len(corners), 3)
                        self.assertTrue(all(1 <= i <= len(points) for i in corners))
                        self.assertTrue(1 <= color <= len(colors))
                        self.assertEqual(color in glowing, glow)
                self.assertEqual(sum(len(t) for _, t in layers), data["triangles"])

    def test_corners_run_counterclockwise(self):
        for body in ("block", "stairs", "mirror x stairs at 9 0 0"):
            data = scene(body)
            points, triangles = shapes(data)["models"]["Yard"][0]
            middle = [sum(axis) / len(points) for axis in zip(*points)]
            volume = 0
            for a, b, c, _ in triangles:
                p, q, r = (
                    [v - m for v, m in zip(points[i - 1], middle)] for i in (a, b, c)
                )
                volume += (
                    p[0] * (q[1] * r[2] - q[2] * r[1])
                    + p[1] * (q[2] * r[0] - q[0] * r[2])
                    + p[2] * (q[0] * r[1] - q[1] * r[0])
                )
            self.assertGreater(volume, 0, body)

    def test_empty_layer_and_trimmed_export(self):
        self.assertEqual(shapes(scene("bench"))["models"]["Yard"][1], [[], []])
        data = scene("hall")
        plain, trimmed = artifacts(data), artifacts(data, trim_hidden=True)
        self.assertEqual(plain["Shapes.json"], trimmed["Shapes.json"])
        self.assertNotEqual(plain["Yard.glb"], trimmed["Yard.glb"])

    def test_guide_sample(self):
        sample = json.loads(block("json", "## Shapes.json"))
        found = shapes(scene("bench"))
        self.assertEqual(set(sample), set(found))
        self.assertEqual(sample["colors"], found["colors"][:2])
        self.assertEqual(len(sample["models"]["Yard"]), 2)


class BoxTests(unittest.TestCase):
    def test_fields(self):
        for name in ("collisions", "tavern", "trades", "port"):
            data = build(load_recipe(REFERENCE / f"{name}.stud"))
            boxes = json.loads(artifacts(data)["Collisions.json"])
            low, high = data["report"]["bounds"]
            self.assertTrue(boxes)
            for box in boxes:
                self.assertLessEqual({"name", "center", "size"}, set(box))
                self.assertTrue(isinstance(box["name"], str) and box["name"])
                self.assertEqual((len(box["center"]), len(box["size"])), (3, 3))
                for c, s, a, b in zip(box["center"], box["size"], low, high):
                    self.assertGreater(s, 0)
                    self.assertTrue(a - 1e-6 <= c - s / 2 and c + s / 2 <= b + 1e-6)

    def test_boxes_follow_the_model(self):
        """A box is the full size in the same space as the shapes."""
        for place in ("", "at 5 1 -3 rotate 90 scale 2", "at 5 0 0 rotate 180"):
            data = scene(f"collisions automatic\nbench {place}")
            (box,) = json.loads(artifacts(data)["Collisions.json"])
            points = shapes(data)["models"]["Yard"][0][0]
            for axis, (a, b) in enumerate(zip(*extent(points))):
                self.assertAlmostEqual(box["center"][axis], (a + b) / 2)
                self.assertAlmostEqual(box["size"][axis], b - a)

    def test_guide_sample(self):
        sample = json.loads(block("json", "## Collisions.json"))
        found = json.loads(
            artifacts(scene("collisions automatic\nbench"))["Collisions.json"]
        )
        self.assertEqual(len(sample), len(found))
        self.assertEqual(set(sample[0]), set(found[0]))
        for key in ("center", "size"):
            for a, b in zip(sample[0][key], found[0][key], strict=True):
                self.assertAlmostEqual(a, b, places=3)


class PaletteTests(unittest.TestCase):
    def test_tiles_follow_the_colors(self):
        data = scene("bench")
        files = artifacts(data)
        png, colors = files["Palette.png"], shapes(data)["colors"]
        self.assertIn(png, files["Yard.glb"])
        width, height = struct.unpack_from(">II", png, 16)
        self.assertEqual(width, height)
        length = struct.unpack_from(">I", png, 33)[0]
        self.assertEqual(png[37:41], b"IDAT")
        raw, stride = zlib.decompress(png[41 : 41 + length]), 1 + width * 3
        tile = width // 4
        for index in range(16):
            column, row = index % 4, 3 - index // 4
            start = (row * tile + tile // 2) * stride
            self.assertEqual(raw[start], 0)
            start += 1 + (column * tile + tile // 2) * 3
            expected = colors[min(index, len(colors) - 1)]
            self.assertEqual(list(raw[start : start + 3]), expected)


if __name__ == "__main__":
    unittest.main()
