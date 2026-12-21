import unittest

from benchmarks.districts import compare


class MarketFixture(unittest.TestCase):
    def test_equivalent_district_recipes(self):
        report, forms = compare()
        self.assertEqual(report["instances"], 14)
        self.assertEqual(report["triangles"], 19396)
        self.assertEqual(len(forms), 3)
