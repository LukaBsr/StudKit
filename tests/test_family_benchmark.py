import unittest

from benchmarks.families import compare


class BenchmarkFamilyTests(unittest.TestCase):
    def test_roundtrip(self):
        _, _, rows = compare()
        self.assertEqual(
            [row[0] for row in rows], ["Pavilion", "Bronze", "Moon", "Winter"]
        )
        self.assertEqual([row[1]["instances"] for row in rows], [4, 4, 6, 14])
