import json
import struct
import unittest

from studkit.glb import MESH_TRIANGLES, glb_bytes, mesh_summary, split_mesh
from studkit.pipeline import build


def read(glb):
    length = struct.unpack_from("<I", glb, 12)[0]
    return json.loads(glb[20 : 20 + length]), glb[28 + length :]


class InstanceTests(unittest.TestCase):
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
                dict(meshes=len(names), placed=len(names), largest=MESH_TRIANGLES),
            )


if __name__ == "__main__":
    unittest.main()
