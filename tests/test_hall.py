import unittest

from studkit.__main__ import build
from studkit.studscript import parse


class CompleteHall(unittest.TestCase):
    def test_clear_path(self):
        for bays, depth, h, pitch in (
            (3, 12, 10, 0.6),
            (3, 16, 13, 1.15),
            (5, 20, 12, 1),
            (7, 32, 18, 1.5),
        ):
            data = build(
                {
                    "name": "Example",
                    "parts": [
                        {
                            "model": "hall",
                            "detail": "max",
                            "params": dict(
                                bays=bays,
                                depth=depth,
                                eaves=h,
                                pitch=pitch,
                                spire=True,
                                furnished=True,
                            ),
                        }
                    ],
                    "require": {"triangles": 20000, "no_degenerate_faces": True},
                }
            )
            self.assertTrue(all(f for _, f, _ in data["groups"]))
            for vertices, faces, _ in data["groups"]:
                for face in faces:
                    x, y, z = zip(*(vertices[i] for i in face))
                    self.assertFalse(
                        max(z) > 0
                        and max(y) > 0.250001
                        and min(y) < 7.749999
                        and min(x) < 2.49999
                        and max(x) > -2.49999,
                        (bays, face, x, y, z),
                    )

    def test_modes(self):
        counts = [
            build({"model": "hall", "detail": d, "budget": 10000})["triangles"]
            for d in ("low", "high", "max")
        ]
        self.assertLess(counts[0], counts[1])
        self.assertLess(counts[1], counts[2])
        self.assertLessEqual(counts[1], 5000)
        data = build(parse("hall"))
        self.assertEqual(data, build({"model": "hall"}))
        for kw in (dict(pane="slate"), dict(spire=1), dict(furnished="no")):
            with self.assertRaises(ValueError):
                build({"model": "hall", "params": kw})

    def test_inheritance_and_placement(self):
        doc = parse("""building Small {
  let n=3
  hall bays=$n at 5 0 0 rotate 90
  require triangles <= 16000
}
variant Wide extends Small {
  let n=5
}""")
        self.assertGreater(
            build(doc, variant="Wide")["triangles"], build(doc)["triangles"]
        )
        with self.assertRaises(ValueError):
            build({"model": "hall", "budget": 12})
