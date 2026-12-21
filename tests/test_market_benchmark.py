import unittest

from benchmarks.districts import compare
from benchmarks.markets import PORT


class PortFixture(unittest.TestCase):
    def test_equal_trade_recipes(self):
        report, forms = compare(PORT)
        self.assertEqual(report["instances"], 18)
        self.assertEqual(report["triangles"], 21176)
        self.assertEqual(len(forms), 3)
