import unittest

from benchmarks.inns import compare


class InnFixture(unittest.TestCase):
    def test_wayfarer(self):
        report, forms = compare()
        self.assertEqual(len(forms), 3)
        self.assertEqual(report["triangles"], 10748)
        self.assertEqual(report["collision_boxes"], 59)
        self.assertEqual(report["packed_bytes"], 214440)
