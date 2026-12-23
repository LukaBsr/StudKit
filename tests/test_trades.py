import unittest

from studkit.constraints import inspect_mesh
from studkit.geometry import Build
from studkit.pipeline import build
from studkit.registry import COLORS, GLOW
from studkit.shell import DOOR_HEIGHT, DOOR_WIDTH, FLOOR
from studkit.trades import TRADES


class TradeBuildings(unittest.TestCase):
    def test_buildings_fit_the_lot_and_doorway_at_all_details(self):
        for name, generator in TRADES.items():
            previous = 0
            for detail in range(3):
                with self.subTest(name=name, detail=detail):
                    b = Build(name, GLOW)
                    generator(b, detail, "frost")
                    b.validate(COLORS, 8000)
                    report = inspect_mesh(b, {"no_degenerate_faces": True})
                    lower, upper = report["bounds"]
                    self.assertGreaterEqual(lower[0], -10)
                    self.assertLessEqual(upper[0], 10)
                    self.assertGreaterEqual(lower[2], -10)
                    self.assertLessEqual(upper[2], 10)
                    self.assertIn("frost", b.groups[1][2])
                    self.assertGreater(report["triangles"], previous)
                    previous = report["triangles"]
                    for points, faces, _ in b.groups:
                        for face in faces:
                            x, y, z = zip(*(points[index] for index in face))
                            blocks_door = (
                                min(z) < 8.01
                                and max(z) > 7.49
                                and min(x) < DOOR_WIDTH / 2 - 0.00001
                                and max(x) > -DOOR_WIDTH / 2 + 0.00001
                                and max(y) > FLOOR + 0.00001
                                and min(y) < FLOOR + DOOR_HEIGHT - 0.00001
                            )
                            self.assertFalse(blocks_door, (name, x, y, z))

    def test_pitch_changes_the_roof_and_trade_silhouettes_differ(self):
        heights = {}
        for name, generator in TRADES.items():
            low, high = Build(name, GLOW), Build(name, GLOW)
            generator(low, 0, pitch=0.6)
            generator(high, 0, pitch=1.5)
            low_height = max(y for points, _, _ in low.groups for _, y, _ in points)
            high_height = max(y for points, _, _ in high.groups for _, y, _ in points)
            self.assertGreater(high_height, low_height)
            heights[name] = low_height
        self.assertEqual(len(set(heights.values())), len(TRADES))


class TradeBudget(unittest.TestCase):
    def test_standalone(self):
        for name in TRADES:
            self.assertLessEqual(build({"model": name})["triangles"], 10000)
        with self.assertRaisesRegex(ValueError, "budget"):
            build({"model": "inn", "budget": 5000})
