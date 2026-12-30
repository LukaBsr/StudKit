import json
import math
import struct
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from studkit.geometry import Build
from studkit.glb import MESH_TRIANGLES, glb_bytes, mesh_summary, split_mesh
from studkit.instances import ORIGIN, share
from studkit.native import artifacts, flatten, model_glb, prepare, triangle_uv
from studkit.pipeline import build, load_recipe
from studkit.registry import COLORS, GLOW, generators
from studkit.scene import append_copy, placements
from studkit.triangulation import triangulate

NESTED = {
    "name": "Nested",
    "detail": "low",
    "require": {"triangles": 200000},
    "parts": [
        {
            "radial": 5,
            "at": [3, 1, 2],
            "rotate": 17,
            "scale": 0.7,
            "parts": [
                {"model": "hall", "mirror": "x", "at": [20, 0, 1], "rotate": 33},
                {
                    "mirror": "z",
                    "at": [0, 0, 30],
                    "rotate": 100,
                    "scale": 1.5,
                    "parts": [
                        {"model": "forge", "mirror": "x", "at": [12, 0, 0]},
                        {"model": "bench", "repeat": 2, "step": [0, 3, 1]},
                    ],
                },
            ],
        }
    ],
}


def read(glb):
    length = struct.unpack_from("<I", glb, 12)[0]
    return json.loads(glb[20 : 20 + length]), glb[28 + length :]


def vertices(asset, binary, mesh):
    """Return (position, normal, uv) corners of one stored mesh."""
    (primitive,) = asset["meshes"][mesh]["primitives"]
    accessor = asset["accessors"][primitive["attributes"]["POSITION"]]
    view = asset["bufferViews"][accessor["bufferView"]]
    block = binary[view["byteOffset"] : view["byteOffset"] + view["byteLength"]]
    return [(v[:3], v[3:6], v[6:]) for v in struct.iter_unpack("<8f", block)]


def turned(rotation, point):
    x, y, z, w = rotation
    px, py, pz = point
    # Expanded q * p * conjugate(q) for a unit quaternion.
    tx, ty, tz = (
        2 * (y * pz - z * py),
        2 * (z * px - x * pz),
        2 * (x * py - y * px),
    )
    return (
        px + w * tx + y * tz - z * ty,
        py + w * ty + z * tx - x * tz,
        pz + w * tz + x * ty - y * tx,
    )


def world(glb):
    """Apply every node transform. Return the corners of both layers in order."""
    asset, binary = read(glb)
    layers = {"Stone": [], "Glow": []}
    for root in asset["scenes"][0]["nodes"]:
        node = asset["nodes"][root]
        at = node.get("translation", (0, 0, 0))
        rotation = node.get("rotation", (0, 0, 0, 1))
        scale = node.get("scale", (1, 1, 1))
        for child in node["children"]:
            mesh = asset["nodes"][child]
            assert set(mesh) == {"name", "mesh"}
            layer = "Glow" if mesh["name"].endswith("Glow") else "Stone"
            for point, normal, uv in vertices(asset, binary, mesh["mesh"]):
                point = turned(rotation, [a * b for a, b in zip(point, scale)])
                layers[layer].append(
                    (
                        [a + b for a, b in zip(point, at)],
                        turned(rotation, normal),
                        uv,
                    )
                )
    return list(layers.values())


class InstanceTests(unittest.TestCase):
    def check_world(self, data):
        glb = model_glb(data)
        # Triangulate the same geometry again, without instances.
        flat = {key: value for key, value in data.items() if key != "scene"}
        layers = prepare(flat)[1][0]
        # Each instance stores its glow by color, in palette order.
        meshes, glow = prepare(data)[1], []
        for item in data["scene"]["instances"]:
            count = len(meshes[item["mesh"]][1][1])
            part = layers[1][1][len(glow) : len(glow) + count]
            glow.extend(sorted(part, key=lambda triangle: triangle[3]))
        layers = [layers[0], (layers[1][0], glow)]
        extent = max(abs(v) for points, _ in layers for p in points for v in p)
        for corners, (points, triangles) in zip(world(glb), layers, strict=True):
            self.assertEqual(len(corners), 3 * len(triangles))
            corners = iter(corners)
            for a, b, c, color, target in triangles:
                for index, tile in zip((a, b, c), triangle_uv(color)):
                    point, normal, uv = next(corners)
                    self.assertLess(math.dist(point, points[index]), extent * 4e-7)
                    self.assertLess(math.dist(normal, target), 1e-6)
                    self.assertLess(math.dist(uv, tile), 1e-7)
        return glb

    def test_nodes_reproduce_the_flattened_geometry(self):
        for path in (
            "examples/cloister.stud",
            "examples/inns/wayfarer.stud",
            "examples/markets/port.stud",
            "examples/halls/market.stud",
        ):
            with self.subTest(path=path):
                self.check_world(build(load_recipe(Path(path))))
        with self.subTest("nested mirrors, turns and scales"):
            data = build(NESTED)
            self.assertEqual(data["report"]["instances"], 50)
            asset, _ = read(self.check_world(data))
            for node in asset["nodes"]:
                self.assertGreater(min(node.get("scale", [1])), 0)

    def test_prototypes_triangulate_like_placed_copies(self):
        """Shapes.json keeps the indices of a direct triangulation."""
        transforms = [
            next(placements(dict(at=[31.7, -2, 12.3], rotate=angle, scale=scale)))
            for angle, scale in ((90, 1), (37.3, 0.31))
        ] + list(placements(dict(mirror="z", at=[5, 1, 90.1], rotate=211)))
        for model, draw in generators().items():
            child = Build(model, GLOW)
            draw(child, 0)
            child.instances = [(model, child.groups, ORIGIN)]
            target = Build("Scene", GLOW)
            for transform in transforms:
                append_copy(target, child, transform)
            scene = share(target.instances)
            self.assertEqual(len(scene["meshes"]), 2)
            data = dict(
                name="Scene",
                palette=COLORS,
                groups=target.groups,
                triangles=target.triangles(),
                scene=scene,
            )
            order = list(COLORS)
            layers = flatten(data, prepare(data)[1])
            for (_, triangles), group in zip(layers, target.groups):
                self.assertEqual(
                    [t[:4] for t in triangles],
                    [
                        (a, b, c, order.index(m))
                        for a, b, c, m, _ in triangulate(*group)
                    ],
                    model,
                )

    def test_equal_models_share_meshes(self):
        def scene(*parts):
            spec = {"name": "Room", "require": {"triangles": 20000}}
            return build({**spec, "parts": list(parts)})["scene"]

        table = {"model": "table", "detail": "low"}
        shared = scene(
            dict(table, repeat=3, step=[6, 0, 0]),
            dict(table, params={"accent": "red"}, at=[0, 0, 9], rotate=45, scale=2),
        )
        self.assertEqual(len(shared["meshes"]), 1)
        self.assertEqual(
            [item["name"] for item in shared["instances"]],
            ["Table_1", "Table_2", "Table_3", "Table_4"],
        )
        self.assertEqual(shared["instances"][1]["at"], [6, 0, 0])
        self.assertEqual(shared["instances"][1]["rotation"], [0, 0, 0, 1])
        self.assertEqual(shared["instances"][3]["scale"], 2)

        painted = scene(table, dict(table, params={"accent": "purple"}, at=[6, 0, 0]))
        self.assertEqual(
            [mesh["name"] for mesh in painted["meshes"]], ["TableMesh1", "TableMesh2"]
        )
        mirrored = scene(
            {"model": "shop", "detail": "low", "mirror": "x", "at": [20, 0, 0]},
            {"model": "shop", "detail": "low", "mirror": "z", "at": [0, 0, 40]},
        )
        self.assertEqual([item["mesh"] for item in mirrored["instances"]], [0, 1, 0, 1])
        # Two reflections make a turn, which needs no second mirrored mesh.
        parts = [{"model": "bench", "mirror": "x", "at": [9, 0, 0]}]
        twice = scene({"mirror": "z", "at": [0, 0, 9], "parts": parts})
        self.assertEqual([item["mesh"] for item in twice["instances"]], [0, 1, 1, 0])
        self.assertEqual(twice["instances"][3]["rotation"], [0, 1, 0, 0])

    def test_glow_colors_have_their_own_meshes(self):
        lamp = dict(model="streetlamp")
        parts = [dict(model="hall", at=[0, 0, 30]), lamp, dict(lamp, at=[9, 0, 0])]
        data = build(dict(name="Lit", parts=parts, require={"triangles": 20000}))
        for trim_hidden in (False, True):
            asset, binary = read(model_glb(data, trim_hidden=trim_hidden))
            # One color keeps the plain name. Several add the palette key.
            self.assertEqual(
                [mesh["name"] for mesh in asset["meshes"]],
                [
                    *("HallMesh1Stone", "HallMesh1AmberGlow", "HallMesh1VioletGlow"),
                    *("StreetlampMesh1Stone", "StreetlampMesh1Glow"),
                ],
            )
            self.assertEqual(
                [node["name"] for node in asset["nodes"] if "mesh" in node][1:3],
                ["Hall_1AmberGlow", "Hall_1VioletGlow"],
            )
            self.assertEqual(len(asset["materials"]), 2)
            for index, mesh in enumerate(asset["meshes"]):
                if mesh["name"].endswith("Glow"):
                    tiles = {
                        (int(u * 4), int(v * 4))
                        for _, _, (u, v) in vertices(asset, binary, index)
                    }
                    self.assertEqual(len(tiles), 1, mesh["name"])

        single = build(load_recipe(Path("examples/hall.stud")))
        asset, _ = read(model_glb(single))
        self.assertEqual(
            [node["name"] for node in asset["nodes"]],
            ["hallStone", "hallAmberGlow", "hallVioletGlow"],
        )

    def test_names_are_unique_and_end_in_their_layer(self):
        data = build(NESTED)
        asset, _ = read(model_glb(data))
        for items in (asset["nodes"], asset["meshes"]):
            names = [item["name"] for item in items]
            self.assertEqual(len(names), len(set(names)))
        for item in (*asset["meshes"], *(n for n in asset["nodes"] if "mesh" in n)):
            self.assertRegex(item["name"], "(Stone|Glow)$")
        self.assertIn("Hall_10Stone", [node["name"] for node in asset["nodes"]])

    def test_expanded_models_and_single_models(self):
        spec = {"model": "district", "params": {"pairs": 1}, "budget": 30000}
        district = build(spec)
        self.assertEqual(len(district["scene"]["instances"]), 10)
        self.check_world(district)
        hall = build({"model": "hall", "name": "Hall"})
        self.assertNotIn("scene", hall)
        asset, _ = read(model_glb(hall))
        self.assertEqual(
            asset["nodes"],
            [
                {"name": "HallStone", "mesh": 0},
                {"name": "HallAmberGlow", "mesh": 1},
                {"name": "HallVioletGlow", "mesh": 2},
            ],
        )

    def test_changed_groups_are_rejected(self):
        data = build({"name": "Two", "parts": [{"model": "bench"}]})
        data["groups"][0][0].append((0, 0, 0))
        data["scene"]["meshes"][0]["groups"] = build({"model": "bench"})["groups"]
        with self.assertRaisesRegex(ValueError, "instances differ"):
            artifacts(data)

    def test_collision_files_follow_available_boxes(self):
        parts = [{"model": "table"}]
        data = build({"name": "Room", "collisions": "automatic", "parts": parts})
        self.assertIn("Room.studio.luau", artifacts(data))
        with patch("studkit.studio.studio_script", side_effect=AssertionError):
            model_glb(data)
            files = artifacts({**data, "collisions": []})
        self.assertEqual(files["Collisions.json"], b"[]")
        self.assertNotIn("Room.studio.luau", files)


class SplitTests(unittest.TestCase):
    def grid(self, columns, offset=0):
        """Connected strip with two triangles per column."""
        points = [(x, 0, z) for x in range(columns + 1) for z in (0, 1)]
        faces = [(i, i + 1, i + 3, i + 2) for i in range(0, 2 * columns, 2)]
        return points, [tuple(offset + i for i in face) for face in faces]

    def test_pieces_stay_together(self):
        def piece(start, size):
            return [(start, start + i + 1, start + i + 2, 0, None) for i in range(size)]

        a, b, c, d = piece(0, 4), piece(10, 5), piece(20, 23), piece(50, 2)
        self.assertEqual(split_mesh(a, 4), [a])
        self.assertEqual(split_mesh(a + b, 8), [a, b])
        # Interleaved pieces are gathered. Only the oversized one is cut.
        mixed = [t for pair in zip(a, b) for t in pair] + b[4:] + c + d
        parts = split_mesh(mixed, 10)
        self.assertEqual(parts, [a + b, c[:10], c[10:20], c[20:] + d])
        self.assertEqual(split_mesh(mixed, 10), parts)

    def test_single_model_above_the_limit(self):
        points, faces = self.grid(12000)
        triangles = [(a, b, c, 0, (0, 1, 0)) for a, b, c, _ in faces]
        triangles += [(a, c, d, 0, (0, 1, 0)) for a, _, c, d in faces]
        for count, names in (
            (MESH_TRIANGLES, ["BigStone"]),
            (MESH_TRIANGLES + 1, ["BigPart1Stone", "BigPart2Stone"]),
        ):
            glb = glb_bytes("Big", [(points, triangles[:count]), ([], [])], b"")
            asset, _ = read(glb)
            self.assertEqual([node["name"] for node in asset["nodes"]], names)
            self.assertEqual(
                mesh_summary(glb),
                dict(
                    meshes=len(names),
                    placed=len(names),
                    largest=MESH_TRIANGLES,
                    triangles=count,
                ),
            )

    def test_large_glow_is_cut_within_each_color(self):
        points, faces = self.grid(12000)
        triangles = [(a, b, c, 0, (0, 1, 0)) for a, b, c, _ in faces]
        triangles += [(a, c, d, 0, (0, 1, 0)) for a, _, c, d in faces]
        triangles.append((*triangles[0][:3], 1, (0, 1, 0)))
        glb = glb_bytes("Big", [([], []), (points, triangles)], b"", ("amber", "white"))
        asset, _ = read(glb)
        self.assertEqual(
            [node["name"] for node in asset["nodes"]],
            ["BigAmberPart1Glow", "BigAmberPart2Glow", "BigWhiteGlow"],
        )

    def test_large_generator_in_a_scene(self):
        with tempfile.TemporaryDirectory() as folder:
            pack = Path(folder) / "pack.py"
            pack.write_text(
                "def field(b, detail):\n"
                "    for i in range(2100):\n"
                "        b.box('slate', (i, 0, 0), (0.5, 1, 1))\n"
                "    b.box('amber', (0, 3, 0), (1, 1, 1))\n"
                "MODELS = {'field': field}\n",
                encoding="utf-8",
            )
            part = {"model": "field", "repeat": 2, "step": [0, 0, 5]}
            spec = {"name": "Big", "parts": [part], "require": {"triangles": 60000}}
            data = build(spec, pack)
        glb = self.assert_limit(data)
        asset, _ = read(glb)
        self.assertEqual(
            [node["name"] for node in asset["nodes"][:4]],
            ["Field_1Part1Stone", "Field_1Part2Stone", "Field_1Glow", "Field_1"],
        )
        placed = Counter(node["mesh"] for node in asset["nodes"] if "mesh" in node)
        self.assertEqual(set(placed.values()), {2})
        self.assertEqual(sum(len(layer) for layer in world(glb)), 3 * data["triangles"])

    def assert_limit(self, data):
        glb = model_glb(data)
        self.assertLessEqual(mesh_summary(glb)["largest"], MESH_TRIANGLES)
        return glb

    def test_large_scenes(self):
        params = {"pairs": 4, "floors": 3}
        self.assert_limit(
            build({"model": "district", "params": params, "budget": 100000})
        )
        self.assert_limit(build({"model": "market", "params": {"inn": 8}}))


if __name__ == "__main__":
    unittest.main()
