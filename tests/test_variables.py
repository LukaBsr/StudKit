import unittest

from studkit.pipeline import build
from studkit.studscript import parse


class Variables(unittest.TestCase):
    def test_typed_references(self):
        spec = parse("""building Hall {
 let width=2 size=0.5
 arcade bays=$width at 0 2 3 scale $size
}""")
        plain = parse("building Hall {\n arcade 2 at 0 2 3 scale 0.5\n}")
        self.assertEqual(build(spec), build(plain))
        self.assertEqual(spec["parts"][0]["scale"], "$size")

    def test_errors(self):
        for body in (
            "let x=2 x=3",
            "let x=$other",
            "let x=NaN",
            "let x=2\nblock scale $y",
            "let x=true\nblock scale $x",
        ):
            with self.subTest(body=body), self.assertRaises(ValueError):
                build(parse(f"scene Demo {{\n{body}\nblock\n}}"))
