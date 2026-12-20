import unittest

from studkit.constraints import inspect_mesh
from studkit.geometry import Build
from studkit.roof import roof


class RoofTests(unittest.TestCase):
    def test_bounds(self):
        for width, depth, h, pitch in ((18, 12, 10, 0.6), (42, 32, 18, 1.5)):
            costs = []
            for detail in range(3):
                b = Build("roof", {"amber", "violet"})
                roof(b, detail, width, depth, h, pitch, True)
                report = inspect_mesh(
                    b, {"no_degenerate_faces": True, "triangles": 3000}
                )
                low, high = report["bounds"]
                self.assertGreater(low[1], 7.75)
                self.assertGreater(high[1], h + width * pitch / 2 + 7)
                for i, dim in ((0, width), (2, depth)):
                    self.assertLessEqual(max(abs(low[i]), high[i]), dim / 2 + 1.3)
                costs.append(report["triangles"])
            self.assertLess(costs[0], costs[1])
            self.assertLess(costs[1], costs[2])
