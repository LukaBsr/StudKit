import unittest

from studkit.pipeline import build
from studkit.studscript import parse


class GroupSyntax(unittest.TestCase):
    def test_patterns(self):
        spec = parse("""building Garden {
 let n=3
 radial $n group rotate 20 {
   mirror x group {
     block at 3 0 0
   }
 }
}""")
        self.assertEqual(build(spec)["report"]["instances"], 6)

    def test_invalid_groups(self):
        for text in (
            "group {\n}",
            "group {\nlet n=1\nblock\n}",
            "mirror y block",
            "radial 2 group {\nblock",
            "group at 0 2 {\nblock\n}",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                build(parse("scene A {\n" + text + "\n}"))
