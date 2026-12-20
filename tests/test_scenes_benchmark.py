import unittest

from benchmarks.scenes import compare


class BenchmarkScenes(unittest.TestCase):
    def test_cloister(self):
        report, texts = compare()
        self.assertEqual(report["instances"], 12)
        self.assertEqual(report["triangles"], 23744)
        self.assertLess(len(texts["JSON repeated"]), len(texts["JSON expanded"]))
