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

    def test_stairs_component(self):
        for line, part in (
            ("stairs", {}),
            ("stairs low", {"detail": "low"}),
            ("stairs width=8 at 0 0 0", {"params": {"width": 8}, "at": [0, 0, 0]}),
            ("stairs steps=6 rotate 90", {"params": {"steps": 6}, "rotate": 90}),
            ("repeat 2 step 9 0 0 stairs", {"repeat": 2, "step": [9, 0, 0]}),
        ):
            part = {"model": "stairs", **part}
            for body, parts in (
                (line, [part]),
                (
                    f"group at 1 0 2 {{\n{line}\n}}",
                    [{"parts": [part], "at": [1, 0, 2]}],
                ),
                (f"inn low\nchair\n{line}", None),
            ):
                with self.subTest(body=body):
                    spec = parse(f"building A {{\n{body}\ncollisions automatic\n}}")
                    if parts is None:
                        self.assertEqual(spec["parts"][-1], part)
                        continue
                    expected = dict(name="A", parts=parts, collisions="automatic")
                    self.assertEqual(spec, expected)
                    self.assertEqual(build(spec), build(expected))
                    self.assertGreaterEqual(build(spec)["report"]["collision_boxes"], 4)

    def test_stairs_directive(self):
        inn = "building A {\ninn low\ninterior tavern\n"
        params = {"interior": "tavern", "stairs": "automatic"}
        spec = parse(inn + "stairs automatic\nstairs width=6 at 0 0 20\n}")
        self.assertEqual(
            spec["parts"],
            [
                {"model": "inn", "detail": "low", "params": params},
                {"model": "stairs", "params": {"width": 6}, "at": [0, 0, 20]},
            ],
        )
        for text, error in (
            (inn + "stairs\n}", "line 4: write stairs automatic for the inn"),
            (inn + "stairs automatic\nstairs automatic\n}", "duplicate stairs"),
            ("building A {\nstairs automatic\n}", "line 2: expected one inn"),
            ("building A {\ngroup {\nstairs automatic\n}\n}", "line 3: expected one"),
            ("district A {\nstairs width=6\n}", "invalid district directive"),
        ):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, error):
                parse(text)

    def test_json_and_detail(self):
        actual = build(parse("scene A {\ndetail low\nwindow max\ncolumn\n}"))
        self.assertEqual(actual["triangles"], 960 + 116)
        with self.assertRaises(ValueError):
            build({"name": "A", "parts": [{"model": "block"}], "model": "column"})
