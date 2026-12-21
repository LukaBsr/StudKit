import json
import unittest
from collections import Counter

from studkit.__main__ import build
from studkit.market import market
from studkit.studscript import parse


class MarketTests(unittest.TestCase):
    def test_seed_and_trade_counts(self):
        counts = dict(inn=2, forge=1, shop=4, tower=1)
        parts = market(seed=42, **counts)
        self.assertEqual(parts, market(seed=42, **counts))
        self.assertNotEqual(parts, market(seed=43, **counts))
        stores = [p for p in parts if p["model"] in counts]
        self.assertEqual(Counter(p["model"] for p in stores), counts)
        self.assertEqual(len({tuple(p["at"]) for p in stores}), 8)
        self.assertEqual(len({tuple(p["params"].items()) for p in stores}), 8)
        for p in stores:
            self.assertLess(p["at"][0] * p["rotate"], 0)

    def test_block_with_odd_count(self):
        spec = parse("""district Port {
  let n=1
  shop $n
  theme harbor
  variation low
  detail low
}""")
        self.assertEqual(spec["require"]["triangles"], 100000)
        data = build(spec)
        self.assertEqual(data["report"]["instances"], 9)
        self.assertEqual(data, build(json.loads(json.dumps(spec))))
        spec["require"]["triangles"] = 200
        with self.assertRaisesRegex(ValueError, "budget"):
            build(spec)

    def test_nested_market(self):
        scene = parse("""building Promenade {
  market low tower=1 forge=1 theme=autumn at 5 0 0 rotate 90
  require triangles <= 30000
}""")
        self.assertEqual(build(scene)["report"]["instances"], 10)

    def test_standalone(self):
        spec = parse("market low shop=1")
        self.assertEqual(
            build(spec)["groups"],
            build(parse("district Bay {\n  detail low\n  shop 1\n}"))["groups"],
        )

    def test_limits(self):
        for opts in (
            {},
            {"shop": 9},
            {"shop": -1, "inn": 2},
            {"inn": True},
            {"shop": 2, "seed": 2**32},
            {"inn": 1, "theme": "unknown"},
            {"tower": 1, "variation": 1},
        ):
            with self.assertRaises(ValueError):
                market(**opts)
        for line in ("shop 2", "shop 1 2", "bank 1", "group {"):
            with self.assertRaisesRegex(ValueError, "line 3"):
                parse("district Bad {\nshop 1\n" + line + "\n}")
