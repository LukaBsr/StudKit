import unittest

from studkit.pipeline import build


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


if __name__ == "__main__":
    unittest.main()
