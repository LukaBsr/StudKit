"""Pure geometry. Y is up, Z points toward the viewer. Units are studs."""

import math
from math import cos, sin, tau


class Build:
    def __init__(self, name, glow=()):
        self.glow = set(glow)
        self.name = name
        self.collisions = []
        self.ladders = []
        self.instances = []
        self.groups = [([], [], []) for _ in range(2)]

    def add(self, m, verts, faces):
        if not isinstance(m, str):
            raise ValueError(f"expected a palette key, got {m!r}")
        v, f, c = self.groups[int(m in self.glow)]
        off = len(v)
        v.extend(verts)
        f.extend([tuple(off + j for j in face) for face in faces])
        c.extend([m] * len(faces))

    def poly(self, m, p, z, d):
        n = len(p)
        v = [(x, y, h) for h in [z - d / 2, z + d / 2] for x, y in p]
        self.add(
            m,
            v,
            [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
            + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)],
        )

    def box(self, m, p, s):
        x, y, z = p
        w, h, d = s
        self.poly(
            m,
            [
                (x + i * w / 2, y + j * h / 2)
                for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ],
            z,
            d,
        )

    def rod(self, m, p, q, w, d):
        x, y, z = p
        u, v, _ = q
        L = math.hypot(u - x, v - y)
        if L == 0:
            raise ValueError("Rod needs distinct XY endpoints")
        i = (y - v) * w / 2 / L
        j = (u - x) * w / 2 / L
        self.poly(
            m, [(x + i, y + j), (u + i, v + j), (u - i, v - j), (x - i, y - j)], z, d
        )

    def lathe(self, m, p, rings, n=8, depth=1, angle=0):
        x, y, z = p
        pts = [
            (
                x + r * cos(a * tau / n + angle),
                y + h,
                z + depth * r * sin(a * tau / n + angle),
            )
            for h, r in rings
            for a in range(n)
        ]
        k = len(pts) - n
        self.add(
            m,
            pts,
            [tuple(range(n)), tuple(reversed(range(k, k + n)))]
            + [
                (i, i + n, j + n, j)
                for i in range(k)
                for j in [i - i % n + (i + 1) % n]
            ],
        )

    def spire(self, m, p, r, h):
        self.lathe(m, p, [(0, r), (h, 0.015)], 6)

    def gem(self, m, p, r, h):
        self.lathe(
            m, p, [(-h, 0.02), (-0.13 * h, r), (0.18 * h, r * 0.92), (h, 0.02)], 5
        )

    def arc(self, m, p, r, w, d, a=0, b=tau, n=32):
        x, y, z = p
        for i in range(n):
            u = a + (b - a) * i / n
            t = a + (b - a) * (i + 1) / n
            self.poly(
                m,
                [
                    (x + R * cos(A), y + R * sin(A))
                    for R, A in [(r, u), (r, t), (r - w, t), (r - w, u)]
                ],
                z,
                d,
            )

    def beam(self, m, p, q, w, d):
        self.rod(m, p, q, w, d)

    def triangles(self):
        return sum(len(face) - 2 for _, faces, _ in self.groups for face in faces)

    def validate(self, colors, budget):
        if not 1 <= len(colors) <= 16:
            raise ValueError("Use 1 to 16 palette entries")
        for v, f, c in self.groups:
            if not set(c) <= colors.keys():
                raise ValueError("Unknown materials: " + str(set(c) - colors.keys()))
            if not all(math.isfinite(x) for p in v for x in p):
                raise ValueError("Nonfinite point")
            if any(len(set(t)) < 3 or min(t) < 0 or max(t) >= len(v) for t in f):
                raise ValueError("Invalid polygon")
        if not 0 < self.triangles() <= budget:
            raise ValueError(f"{self.triangles()} triangles outside budget 1..{budget}")
