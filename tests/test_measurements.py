import unittest

from benchmarks.formats import measurements


class MeasurementTests(unittest.TestCase):
    def test_examples(self):
        self.assertEqual([n for _, n, _ in measurements()], [1620, 4956, 19824])
