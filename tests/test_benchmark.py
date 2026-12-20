import unittest

from benchmarks.tokens import compare


class BenchmarkTests(unittest.TestCase):
    def test_equivalent_geometry(self):
        self.assertEqual(compare()[0], 1620)
