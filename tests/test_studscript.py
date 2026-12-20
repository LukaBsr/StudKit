import unittest

from studkit.studscript import parse


class ParserTests(unittest.TestCase):
    def test_header(self):
        self.assertEqual(parse("# comment\n\narcade 5 max"), parse("arcade bays=5 max"))
        self.assertEqual(parse("window"), {"model": "window"})
        self.assertEqual(
            parse('demo a=true b=1.5 c=red d="two words" e=null')["params"],
            dict(a=True, b=1.5, c="red", d="two words", e=None),
        )

    def test_reject(self):
        for text in (
            "",
            "arcade 0",
            "arcade 6",
            "arch 3",
            "arcade 2 bays=3",
            "arcade bays=true",
            "arch high low",
            "demo x=1e400",
            "demo x=[]",
            "demo x=NaN",
            'demo x="open',
            "demo x=print(1)",
            "arch\nwindow",
            "arch\nname ../test",
            "arch\nbudget 0",
            "arch\npalette a=fff",
            "arch\nname A\nname B",
            "arch\npalette a=000000 a=ffffff",
        ):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "line "):
                parse(text)
