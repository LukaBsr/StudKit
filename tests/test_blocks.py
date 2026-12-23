import unittest

from studkit.pipeline import build
from studkit.studscript import parse


class BlockTests(unittest.TestCase):
    def test_symmetric_pair(self):
        spec = parse("""# Pair
scene Pair {
 repeat 2 step 4 0 0 block at -2 0 0 rotate 90 scale 2
 require triangles <= 24
 require materials <= 1
 require symmetry x
 require no_degenerate_faces
}
""")
        result = build(spec)
        self.assertEqual(result["report"]["instances"], 2)
        self.assertEqual(result["triangles"], 24)
        self.assertEqual(result["report"]["materials"], 1)
        spec["parts"][0]["at"][0] = -3
        with self.assertRaises(ValueError):
            build(spec)

    def test_invalid_syntax(self):
        for body in (
            "",
            "arch at 1 2",
            "block scale 1 scale 2",
            "repeat 2 arch",
            "require unknown",
            "block\nrequire materials <= 2\nrequire materials <= 3",
            "block\n}\nblock",
        ):
            with self.subTest(body=body), self.assertRaises(ValueError):
                parse("building A {\n" + body + "\n}")
        with self.assertRaises(ValueError):
            parse("scene A {\narch")

    def test_json_and_detail(self):
        actual = build(parse("scene A {\ndetail low\nwindow max\ncolumn\n}"))
        self.assertEqual(actual["triangles"], 960 + 116)
        with self.assertRaises(ValueError):
            build({"name": "A", "parts": [{"model": "block"}], "model": "column"})
