import unittest

from studkit.constraints import inspect_mesh
from studkit.facade import decorated
from studkit.geometry import Build
from studkit.shell import DOOR_HEIGHT, DOOR_WIDTH, FLOOR


def _no_geometry(*args, **kwargs):
    pass


class TradeFacades(unittest.TestCase):
    def test_features_are_independent_and_sign_is_default(self):
        wrapper = decorated("shop", _no_geometry)
        default = Build("test")
        wrapper(default, 1)
        self.assertGreater(default.triangles(), 0)
        for feature in ("awning", "chimney", "timber"):
            plain = Build("test")
            wrapper(plain, 1, sign=False)
            self.assertEqual(plain.triangles(), 0)
            wrapper(plain, 1, sign=False, **{feature: True})
            inspect_mesh(plain, {"no_degenerate_faces": True})
            self.assertGreater(plain.triangles(), 0)

    def test_clear_doorway_and_distinct_signs_at_all_detail_levels(self):
        for detail in range(3):
            signs = set()
            for model in ("inn", "forge", "shop", "tower"):
                wrapper = decorated(model, _no_geometry)
                plaque = Build("test")
                wrapper(plaque, detail)
                signs.add(tuple(plaque.groups[0][0]))

                facade = Build("test")
                wrapper(facade, detail, awning=True, chimney=True, timber=True)
                inspect_mesh(facade, {"no_degenerate_faces": True})
                for vertices, faces, _ in facade.groups:
                    for face in faces:
                        x, y, z = zip(*(vertices[i] for i in face))
                        intersects_door = (
                            max(z) > 0
                            and min(y) < FLOOR + DOOR_HEIGHT
                            and max(y) > FLOOR
                            and min(x) < DOOR_WIDTH / 2
                            and max(x) > -DOOR_WIDTH / 2
                        )
                        self.assertFalse(intersects_door, (model, x, y, z))
            self.assertEqual(len(signs), 4)

    def test_forwards_trade_options_and_validates_decorations(self):
        calls = []

        def generator(b, detail, *, pane, pitch):
            calls.append((b, detail, pane, pitch))

        wrapper = decorated("inn", generator)
        facade = Build("test")
        wrapper(facade, 2, pane="violet", pitch=1.2, accent="purple", awning=True)
        self.assertEqual(calls, [(facade, 2, "violet", 1.2)])
        self.assertIn("purple", facade.groups[0][2])
        self.assertIn("light", facade.groups[0][2])
        for options in ({"accent": "missing"}, {"awning": 1}, {"sign": "false"}):
            with self.assertRaises(ValueError):
                wrapper(facade, 2, **options)
        self.assertEqual(len(calls), 1)
