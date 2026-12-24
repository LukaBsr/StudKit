import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from studkit.collisions import proxies
from studkit.desert import adobe_blocks, adobe_shade, awning_line, awning_posts
from studkit.pipeline import build
from studkit.studscript import parse


def scene(*parts, detail="low"):
    return build(
        dict(
            name="Test",
            detail=detail,
            collisions="automatic",
            parts=[dict(p) for p in parts],
            require={"triangles": 200000},
        )
    )


def names(data):
    return Counter(b["name"] for b in data["collisions"])


def spans(box):
    return [
        (c - s / 2, c + s / 2) for c, s in zip(box["center"], box["size"], strict=True)
    ]


def hits(data, low, high):
    """Names of the boxes that overlap a volume, ignoring mere contact."""
    return [
        box["name"]
        for box in data["collisions"]
        if all(
            a < z - 1e-6 and b > y + 1e-6
            for (a, b), y, z in zip(spans(box), low, high, strict=True)
        )
    ]


def walk(data, *path, feet=0.0, climb=1.0):
    """Move a 2 x 5 x 2 character along XZ points, following the ground.

    Returns the final height of the feet and the boxes that obstructed it.
    """
    blocked = set()
    boxes = [spans(b) for b in data["collisions"]]
    for (x0, z0), (x1, z1) in zip(path, path[1:]):
        count = max(1, round(4 * max(abs(x1 - x0), abs(z1 - z0))))
        for i in range(count + 1):
            x, z = x0 + (x1 - x0) * i / count, z0 + (z1 - z0) * i / count
            feet = max(
                (
                    top
                    for (a, b), (_, top), (c, d) in boxes
                    if a < x + 0.999
                    and b > x - 0.999
                    and c < z + 0.999
                    and d > z - 0.999
                    and top <= feet + climb + 1e-6
                ),
                default=0.0,
            )
            blocked.update(
                hits(
                    data,
                    (x - 0.999, feet, z - 0.999),
                    (x + 0.999, feet + 5, z + 0.999),
                )
            )
    return feet, blocked


class CollisionTests(unittest.TestCase):
    def test_passages(self):
        data = build(
            parse("""building Tavern {
  inn high floors=2
  interior tavern
  furniture medieval
  bedrooms 3
  stairs automatic
  collisions automatic
  seed 42
}""")
        )
        boxes = data["collisions"]
        self.assertEqual(len(boxes), data["report"]["collision_boxes"])
        steps = [b for b in boxes if b["name"] == "step"]
        self.assertEqual(len(steps), 16)

        def clear(x, y, z):
            for b in boxes:
                a, h, d = b["center"]
                w, v, depth = b["size"]
                if abs(a - x) < w / 2 + 1 and abs(d - z) < depth / 2 + 0.3:
                    self.assertTrue(
                        h + v / 2 <= y + 0.001 or h - v / 2 >= y + 6, (x, y, z, b)
                    )

        clear(0, 0.25, 12.75)
        for x in (-11, -4, 3):
            clear(x, 12.25, -2.5)
        for i, b in enumerate(steps, 1):
            x, y, z = b["center"]
            top = y + b["size"][1] / 2
            self.assertEqual(top, 0.25 + i * 0.75)
            clear(x, top, z)
        clear(10.5, 12.25, 8)
        self.assertEqual(top, 12.25)

    def test_transforms(self):
        data = build(
            parse("""building Seats {
 collisions automatic
 group at 4 0 0 rotate 90 {
   table at 1 0 3 scale 2
 }
}""")
        )
        box = data["collisions"][0]
        self.assertEqual(box["size"], (5, 5.2, 8))
        for value, expected in zip(box["center"], (7, 2.6, -1), strict=True):
            self.assertAlmostEqual(value, expected)
        for line in ("table rotate 45", "radial 3 bench at 0 0 20"):
            with self.assertRaisesRegex(ValueError, "quarter turns"):
                build(parse("building Bad {\ncollisions automatic\n" + line + "\n}"))

    def test_opt_in(self):
        self.assertNotIn("collisions", build(parse("building Test {\nchair\n}")))
        with self.assertRaises(ValueError):
            parse("building Bad {\ncollisions sometimes\nchair\n}")

    def test_hall_entrances(self):
        for params in (
            {},
            dict(bays=3, depth=12, eaves=10, pitch=0.6, furnished=True),
            dict(bays=5, depth=20, floors=2, spire=True, furnished=True),
            dict(bays=7, depth=32, eaves=18, pitch=1.5, furnished=True),
        ):
            with self.subTest(params=params):
                data = scene(dict(model="hall", params=params))
                front = params.get("depth", 16) / 2
                for x in (-1.45, 0, 1.45):
                    self.assertEqual(
                        walk(data, (x, front + 3), (x, 0)), (0.25, set()), x
                    )
                self.assertIn("facade", walk(data, (2, front + 3), (2, 0))[1])
                half = 3 * params.get("bays", 3)
                for name, path in (
                    ("wall", [(0, 0), (half + 2, 0)]),
                    ("wall", [(0, 0), (-half - 2, 0)]),
                    ("rear", [(half - 4, 0), (half - 4, -front - 2)]),
                ):
                    self.assertIn(name, walk(data, *path, feet=0.25)[1])

    def test_balcony_doors(self):
        for depth, eaves in ((12, 10), (20, 14)):
            data = scene(
                dict(
                    model="hall",
                    params=dict(depth=depth, eaves=eaves, floors=3, balcony=True),
                )
            )
            self.assertEqual(names(data)["lintel"], 3)
            for level in (1, 2):
                feet = level * eaves + 0.25
                path = [(0, 0), (0, depth / 2 + 2)]
                self.assertEqual(walk(data, *path, feet=feet), (feet, set()))
                for end in ((0, depth / 2 + 5), (5, depth / 2 + 2)):
                    self.assertIn("balustrade", walk(data, path[1], end, feet=feet)[1])
        closed = scene(dict(model="hall", params=dict(floors=2)))
        self.assertIn("lintel", walk(closed, (0, 0), (0, 10), feet=12.25)[1])

    def test_windows_and_roof_are_solid(self):
        data = scene(dict(model="hall", params=dict(bays=5, floors=2, balcony=True)))
        for level in range(2):
            for x in (-12, -6, 6, 12):
                low = (x - 0.1, level * 12 + 5, 7.6)
                self.assertEqual(
                    hits(data, low, (x + 0.1, low[1] + 1, 7.9)), ["facade"]
                )
        for x in range(-14, 15, 2):
            for z in range(-7, 8, 2):
                self.assertIn(
                    "roof", hits(data, (x - 0.1, 24, z - 0.1), (x + 0.1, 60, z + 0.1))
                )
        # Layers stay within one roof step of the true slope.
        for box in data["collisions"]:
            if box["name"] == "roof":
                (_, right), (low, high), _ = spans(box)
                self.assertLessEqual(high - low, 4)
                self.assertLessEqual(low, 24 + 15 - right + 1e-6)

    def test_inn_route(self):
        """Enter, climb the flight, cross the gallery and reach the balcony."""
        flags = dict(awning=True, chimney=True, timber=True)
        route = [(0, 11), (0, 6.5), (5.6, 6.5), (5.6, -6), (1, -6), (1, 5), (0, 8.5)]
        data = scene(dict(model="inn", params=flags))
        self.assertEqual(walk(data, *route), (12.25, set()))
        self.assertEqual(names(data)["step"], 16)
        self.assertIn("balustrade", walk(data, (1, 0), (6, 0), feet=12.25)[1])
        self.assertIn("balustrade", walk(data, route[-1], (0, 11), feet=12.25)[1])

        def moved(part, place):
            copy = scene(dict(part, model="inn", params=flags))
            path = [place(x, z) for x, z in route]
            return walk(copy, *path)

        for part, place in (
            (dict(at=[30, 0, 5], rotate=90), lambda x, z: (30 + z, 5 - x)),
            (dict(at=[30, 0, 5], rotate=180), lambda x, z: (30 - x, 5 - z)),
            (dict(at=[30, 0, 5], rotate=-90), lambda x, z: (30 - z, 5 + x)),
            (dict(at=[30, 0, 5], mirror="x"), lambda x, z: (-30 - x, 5 + z)),
            (dict(at=[0, 0, 40], mirror="z"), lambda x, z: (x, -40 - z)),
            (
                dict(at=[0, 0, 0], repeat=3, step=[30, 0, 0]),
                lambda x, z: (60 + x, z),
            ),
            (dict(at=[0, 0, 40], radial=4), lambda x, z: (-40 - z, x)),
        ):
            with self.subTest(part=part):
                self.assertEqual(moved(part, place), (12.25, set()))

    def test_trade_entrances(self):
        pieces = dict(
            shop=("counter", "shelf"),
            forge=("anvil", "hearth"),
            tower=("brazier", "shaft", "crown", "spire"),
        )
        for model, interior in (
            ("shop", "retail"),
            ("forge", "workshop"),
            ("tower", "guard"),
        ):
            for params in ({}, dict(interior=interior, awning=True, chimney=True)):
                with self.subTest(model=model, params=params):
                    data = scene(dict(model=model, params=params))
                    self.assertEqual(walk(data, (0, 12), (0, 0)), (0.25, set()))
                    self.assertTrue(set(pieces[model]) <= set(names(data)))
                    self.assertEqual("awning" in names(data), bool(params))
                    self.assertIn("wall", walk(data, (0, 0), (0, 5), (11, 5))[1])

    def test_stair_flights(self):
        for params in (
            {},
            dict(width=3, steps=24, rise=0.7, tread=0.5),
            dict(width=32, steps=1, rise=1, tread=4),
        ):
            data = scene(dict(model="stairs", params=params))
            run = params.get("steps", 4) * params.get("tread", 1.5) / 2
            feet, blocked = walk(data, (0, -run - 1.5), (0, run), climb=1.4)
            self.assertAlmostEqual(
                feet, params.get("steps", 4) * params.get("rise", 0.5)
            )
            self.assertFalse(blocked)

    def test_arch_openings(self):
        for model, params, bays in (
            ("arch", {}, 1),
            ("arcade", {}, 2),
            *(("arcade", {"bays": n}, n) for n in (1, 5)),
        ):
            data = scene(dict(model=model, params=params))
            self.assertEqual(names(data), {"pier": bays + 1, "lintel": 1})
            for i in range(bays):
                x = (i - (bays - 1) / 2) * 4.6
                self.assertEqual(walk(data, (x, 3), (x, -3)), (0, set()))
                self.assertIn("pier", walk(data, (x + 2, 3), (x + 2, -3))[1])
            self.assertIn("lintel", hits(data, (-0.1, 5.4, -0.1), (0.1, 5.6, 0.1)))

    def test_simple_pieces_match_their_bounds(self):
        for model, params in (
            ("block", {}),
            ("road", dict(width=9, length=20)),
            ("plaza", dict(width=12)),
            ("bench", dict(width=7)),
            ("streetlamp", dict(height=6, pane="frost")),
            ("column", {}),
            ("window", {}),
            ("solid", dict(w=3, bevel=0.2, segments=2, y=4)),
        ):
            data = scene(dict(model=model, params=params, at=[3, 1, 2], rotate=90))
            self.assertEqual(names(data), {model: 1})
            for (a, b), low, high in zip(
                spans(data["collisions"][0]), *data["report"]["bounds"], strict=True
            ):
                self.assertAlmostEqual(a, low)
                self.assertAlmostEqual(b, high)

    def test_boxes_stay_inside_geometry_bounds(self):
        flags = dict(awning=True, chimney=True)
        for detail in ("low", "max"):
            for model, params in (
                ("hall", dict(floors=2, balcony=True, spire=True, furnished=True)),
                ("hall", dict(bays=7, pitch=0.6)),
                *((trade, flags) for trade in ("inn", "forge", "shop", "tower")),
                ("forge", dict(pitch=0.6)),
                ("tower", dict(pitch=1.5)),
                ("stairs", {}),
                ("arch", {}),
                ("arcade", dict(bays=3)),
                ("market", dict(inn=1, forge=1, shop=1, tower=1)),
                ("adobe", dict(storeys=3, width=20, shade=True)),
                ("adobe", dict(storeys=1, stairs=False, shade=True)),
                *(("dome", dict(rise=rise)) for rise in (0.6, 1, 1.4)),
                *(("windtower", dict(height=height)) for height in (24, 44)),
                *(("stall", dict(width=width)) for width in (6, 14)),
            ):
                data = scene(dict(model=model, params=params, rotate=90), detail=detail)
                low, high = data["report"]["bounds"]
                for box in data["collisions"]:
                    self.assertGreater(min(box["size"]), 0)
                    for (a, b), y, z in zip(spans(box), low, high, strict=True):
                        self.assertTrue(
                            y - 1e-6 <= a and b <= z + 1e-6, (model, params, box)
                        )

    def test_detail_does_not_change_boxes(self):
        for part in (
            dict(model="hall", params=dict(spire=True, furnished=True)),
            dict(model="market", params=dict(inn=1, forge=1, shop=1, tower=1)),
        ):
            low, high = (scene(part, detail=d)["collisions"] for d in ("low", "max"))
            self.assertEqual(len(low), len(high))
            for a, b in zip(low, high, strict=True):
                self.assertEqual(a["name"], b["name"])
                for x, y in zip(
                    a["center"] + a["size"], b["center"] + b["size"], strict=True
                ):
                    self.assertAlmostEqual(x, y)

    def test_district_blocks(self):
        text = """district Port {
  seed 17
  inn 1
  forge 1
  shop 3
  tower 1
  detail low
  collisions automatic
}"""
        spec = parse(text)
        data = build(spec)
        self.assertEqual(data, build(json.loads(json.dumps(spec))))
        self.assertEqual(data["report"]["collision_boxes"], 116)
        found = names(data)
        self.assertEqual(found["floor"], 6)
        self.assertEqual(found["lintel"], 7)
        self.assertEqual(found["road"], 3)
        self.assertEqual(found["streetlamp"], 6)
        plain = build(parse(text.replace("  collisions automatic\n", "")))
        self.assertNotIn("collisions", plain)
        self.assertEqual(plain["groups"], data["groups"])
        for line in ("collisions sometimes", "collisions automatic"):
            with self.assertRaisesRegex(ValueError, "line 9: expected one collisions"):
                parse(text[:-1] + line + "\n}")

    def test_district_lots_open_onto_the_road(self):
        data = scene(dict(model="district", params=dict(pairs=2)))
        self.assertEqual(names(data)["floor"], 6)
        self.assertEqual(names(data)["road"], 3)
        for z in (-14, 14):
            for side in (-1, 1):
                feet, blocked = walk(data, (0, z), (side * 20, z))
                self.assertEqual((feet, blocked), (0.25, set()))
                self.assertIn(
                    "rear", walk(data, (0, z), (0, z + 5), (0, z), (side * 32, z))[1]
                )

    def test_box_counts(self):
        for model, params, count in (
            ("hall", {}, 10),
            ("hall", dict(floors=3, balcony=True), 22),
            ("hall", dict(bays=7, pitch=1.5), 15),
            ("inn", {}, 40),
            ("forge", {}, 10),
            ("shop", {}, 13),
            ("tower", {}, 12),
            ("shop", dict(awning=True, chimney=True), 15),
            ("adobe", {}, 45),
            ("adobe", dict(storeys=3, width=20, shade=True), 58),
            ("dome", {}, 31),
            ("windtower", {}, 13),
            ("stall", {}, 8),
        ):
            with self.subTest(model=model, params=params):
                data = scene(dict(model=model, params=params))
                self.assertEqual(data["report"]["collision_boxes"], count)

    def test_replaced_model_has_no_built_in_boxes(self):
        cases = (
            ("hall", dict(model="hall")),
            ("bench", dict(model="bench")),
            ("table", dict(model="table")),
            ("shop", dict(model="shop", params={"interior": "retail"})),
            ("shelf", dict(model="shop", params={"interior": "retail"})),
            ("shop", dict(model="market", params={"shop": 1})),
            ("hall", dict(model="district", params={"pairs": 1})),
            ("bench", dict(parts=[dict(model="hall"), dict(model="bench")])),
        )
        with tempfile.TemporaryDirectory() as folder:
            pack = Path(folder) / "pack.py"
            for name, part in cases:
                pack.write_text(
                    "def cube(b, detail, **options):\n"
                    "    b.box('slate', (0, 1, 0), (2, 2, 2))\n"
                    f"MODELS = {{{name!r}: cube}}\n",
                    encoding="utf-8",
                )
                spec = dict(name="Test", detail="low", parts=[part])
                spec["require"] = {"triangles": 40000}
                with self.subTest(name=name, part=part):
                    self.assertNotIn("collisions", build(spec, pack))
                    with self.assertRaisesRegex(
                        ValueError, f"unavailable for {name} from a pack"
                    ):
                        build({**spec, "collisions": "automatic"}, pack)

    def test_pack_keeps_boxes_of_built_in_models(self):
        spec = dict(
            name="Test",
            detail="low",
            collisions="automatic",
            parts=[dict(model="hall"), dict(model="bench", at=[30, 0, 0])],
        )
        with tempfile.TemporaryDirectory() as folder:
            pack = Path(folder) / "pack.py"
            pack.write_text(
                "from studkit.hall import hall\n"
                "def cube(b, detail):\n"
                "    b.box('slate', (0, 1, 0), (2, 2, 2))\n"
                "MODELS = {'cube': cube, 'hall': hall}\n",
                encoding="utf-8",
            )
            self.assertEqual(build(spec, pack), build(spec))

    def test_desert_entrances(self):
        cases = [
            *(
                ("adobe", dict(storeys=n, width=w, stairs=s), 8)
                for n in (1, 2, 3)
                for w in range(18, 27)
                for s in (True, False)
                if n < 3 or w >= 20 or not s
            ),
            *(("dome", dict(width=w), 8) for w in range(18, 29)),
            *(("windtower", dict(height=h), 5.5) for h in (24, 32, 44)),
        ]
        for model, params, front in cases:
            with self.subTest(model=model, params=params):
                data = scene(dict(model=model, params=params))
                for x in (-1.49, 0, 1.49):
                    path = [(x, front + 4), (x, front - 4.5)]
                    self.assertEqual(walk(data, *path), (0.25, set()))
                blocked = walk(data, (3.6, front + 4), (3.6, front - 2))[1]
                self.assertTrue(blocked & {"facade", "portal"}, blocked)
                # The room reaches every wall and has the head room of a hall.
                self.assertEqual(hits(data, (-2, 0.25, 0.5), (2, 7.75, 3))[1:], [])

    def test_adobe_route(self):
        """Climb outside, cross the terrace and enter the upper room."""
        for storeys in (1, 2, 3):
            for width in range(20 if storeys == 3 else 18, 27):
                for shade in (False, True):
                    params = dict(storeys=storeys, width=width, shade=shade)
                    with self.subTest(params):
                        data = scene(dict(model="adobe", params=params))
                        self.assertEqual(names(data)["step"], 14)
                        run = width / 2 - 2.3
                        edge = width / 2 - 6.6
                        route = [(run, 11), (run, -5), (edge, -5)]
                        self.assertEqual(walk(data, *route), (10.5, set()))
                        path = [(run, 11), (run, 0), (width / 2 + 2, 0)]
                        self.assertIn("balustrade", walk(data, *path)[1])
                        # The parapet closes the rest of that side.
                        path = [(edge, 0), (width / 2 - 2, 0)]
                        found = walk(data, *path, feet=10.5)[1]
                        self.assertIn("parapet", found)
                        if storeys == 1:
                            continue
                        size = 0.6 * (width - 4)
                        door = -width / 2 + 0.9 + size / 2
                        route = [(edge, -5), (edge, 5.4), (door, 5.4), (door, 0)]
                        self.assertEqual(walk(data, *route, feet=10.5), (10.5, set()))

    def test_cloth_posts_leave_the_landing_free(self):
        """Posts have no boxes, so compare them with the way off the flight."""
        for storeys in (1, 2, 3):
            for width in range(20 if storeys == 3 else 18, 27):
                shade = adobe_shade(adobe_blocks(storeys, width, True))
                posts = list(awning_posts(shade, awning_line(0, shade)))
                self.assertEqual(len(posts), 4 if storeys == 1 else 2)
                for (_, _, z), (_, _, depth) in posts:
                    with self.subTest(storeys=storeys, width=width):
                        self.assertGreater(z - depth / 2, -4)

    def test_upper_adobe_doors(self):
        for stairs in (True, False):
            for width in range(20, 27):
                params = dict(storeys=3, width=width, stairs=stairs, shade=True)
                data = scene(dict(model="adobe", params=params))
                left = -width / 2 + 1.8
                size = max(7.8, 0.42 * (width - 4 * stairs))
                door = left + size / 2
                path = [(door, 1.3), (door, -3)]
                with self.subTest(params):
                    self.assertEqual(walk(data, *path, feet=20), (20, set()))

    def test_way_up_the_ladder(self):
        """Stand on a truss in front of the wall and walk to the upper room."""
        for stairs in (True, False):
            for width in range(20 if stairs else 18, 27):
                for shade in (False, True):
                    params = dict(storeys=3, width=width, stairs=stairs, shade=shade)
                    with self.subTest(params):
                        data = scene(dict(model="adobe", params=params))
                        (ladder,) = data["ladders"]
                        front, floor, z = ladder["foot"]
                        top = ladder["head"][1]
                        self.assertEqual((floor, top), (10.5, 20))
                        # A climber needs free space in front of the truss.
                        low, high = (front, 10.5, z - 1), (front + 2, 25, z + 1)
                        self.assertEqual(hits(data, low, high), [])
                        truss = dict(
                            name="ladder",
                            center=(front - 1, 15, z),
                            size=(2, 10, 2),
                        )
                        data["collisions"].append(truss)
                        size = max(7.8, 0.42 * (width - 4 * stairs))
                        door = -width / 2 + 1.8 + size / 2
                        route = [(front - 0.5, z), (door, z), (door, -3)]
                        self.assertEqual(walk(data, *route, feet=20), (20, set()))
        plain = scene(dict(model="adobe", params=dict(storeys=2)))
        self.assertNotIn("ladders", plain)

    def test_dome_stays_open(self):
        for width in (18, 23, 28):
            for rise in (0.6, 1, 1.4):
                with self.subTest(width=width, rise=rise):
                    params = dict(width=width, rise=rise)
                    data = scene(dict(model="dome", params=params))
                    self.assertEqual(
                        hits(data, (-3, 4.5, -3), (3, 14.4, 3)), [], params
                    )
                    top = max(spans(b)[1][1] for b in data["collisions"])
                    self.assertIn(
                        "dome", hits(data, (-0.1, top - 0.1, -0.1), (0.1, top, 0.1))
                    )
                    # The fountain leaves a way around it.
                    route = [(0, 4), (4, 4), (4, -4), (-4, -4), (-4, 4)]
                    self.assertEqual(walk(data, *route, feet=0.25), (0.25, set()))

    def test_stall_keeper(self):
        for width in range(6, 15):
            with self.subTest(width=width):
                data = scene(dict(model="stall", params=dict(width=width)))
                side = width / 2 - 1.6
                route = [(0, -6), (0, -0.6), (side, -0.6), (-side, -0.6)]
                self.assertEqual(walk(data, *route), (0, set()))
                self.assertIn("counter", walk(data, (0, 6), (0, 0))[1])
                self.assertIn("rail", walk(data, (0, -0.6), (width, -0.6))[1])

    def test_bazaar_entrances(self):
        with Path("examples/desert/bazaar.stud").open(encoding="utf-8") as file:
            data = build(parse(file.read()))
        for path in (
            [(0, -14), (0, -24)],
            [(-12, -14), (-12, -22.8), (-20, -22.8), (-20, -30)],
            [(12, -14), (12, -17.5), (21, -17.5), (21, -25)],
            [(-12.5, -11), (-23, -11)],
            [(-12.5, 10), (-23, 10)],
            [(12.5, -7), (23, -7)],
            [(12.5, 12), (23, 12)],
        ):
            with self.subTest(path=path):
                feet, blocked = walk(data, *path)
                self.assertFalse(blocked)
                self.assertLess(feet, 0.6)

    def test_unsupported(self):
        for op in ("union", "difference"):
            with self.assertRaisesRegex(ValueError, "solid with op"):
                list(proxies("solid", {"op": op}, None))
        with self.assertRaisesRegex(ValueError, "unavailable for windmill"):
            list(proxies("windmill", {}, None))
