import unittest

from studkit.pipeline import build
from studkit.shell import DOOR_HEIGHT, DOOR_WIDTH, FLOOR
from studkit.studscript import parse


def hull(data):
    for vertices, faces, _ in data["groups"]:
        for face in faces:
            yield tuple(
                (min(axis), max(axis)) for axis in zip(*(vertices[i] for i in face))
            )


class HallFloors(unittest.TestCase):
    def test_default_and_single_floor_balcony(self):
        baseline = build({"model": "hall"})
        for balcony in (False, True):
            self.assertEqual(
                baseline,
                build({"model": "hall", "params": {"floors": 1, "balcony": balcony}}),
            )

    def test_stacked_slabs_and_roof(self):
        baseline = build(
            parse("""building Hall {
  hall eaves=10
}""")
        )["report"]["bounds"][1]
        for floors in (2, 3):
            values = []
            for balcony in (False, True):
                result = build(
                    parse(f"""building Hall {{
  hall floors={floors} balcony={str(balcony).lower()} eaves=10
  require triangles <= 12000
  require no_degenerate_faces
}}""")
                )
                values.append(result["report"]["bounds"][1])
                faces = list(hull(result))
                for level in range(1, floors):
                    elevation = level * 10
                    threshold = elevation + FLOOR
                    self.assertIn(
                        ((-8.75, 8.75), (threshold, threshold), (-7.75, 7.75)), faces
                    )
                    blockers = [
                        face
                        for face in faces
                        for (x0, x1), (y0, y1), (z0, z1) in [face]
                        if x0 < DOOR_WIDTH / 2
                        and x1 > -DOOR_WIDTH / 2
                        and y0 < threshold + DOOR_HEIGHT
                        and y1 > threshold
                        and z0 < 9.5
                        and z1 > 7.875
                    ]
                    self.assertEqual(bool(blockers), not balcony)
                    if balcony:
                        self.assertTrue(
                            any(
                                y0 == y1 == threshold
                                and x0 < -DOOR_WIDTH / 2
                                and x1 > DOOR_WIDTH / 2
                                and z0 < 8 < z1
                                and z1 >= 11.5
                                for (x0, x1), (y0, y1), (z0, z1) in faces
                            )
                        )
                        self.assertTrue(
                            any(
                                x0 < -3
                                and x1 > 3
                                and y0 > threshold + 2.5
                                and y1 < threshold + 3.25
                                and z0 > 11
                                for (x0, x1), (y0, y1), (z0, _) in faces
                            )
                        )
            without, with_balcony = values
            self.assertAlmostEqual(without[1], baseline[1] + (floors - 1) * 10)
            self.assertEqual(without[1], with_balcony[1])
            self.assertGreater(with_balcony[2], without[2])

    def test_invalid_floors_and_balcony(self):
        for params in (
            {"floors": 0},
            {"floors": 4},
            {"floors": 2.0},
            {"floors": True},
            {"balcony": 1},
        ):
            with self.subTest(params=params), self.assertRaises(ValueError):
                build({"model": "hall", "params": params})
