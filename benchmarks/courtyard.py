"""Trusted benchmark fixture. Four separate galleries face into a square."""

from studkit.architecture import arcade


def court(b, detail, bays=5):
    for side in range(4):
        starts = [len(v) for v, _, _ in b.groups]
        arcade(b, detail, bays)
        for start, (verts, _, _) in zip(starts, b.groups, strict=True):
            for i in range(start, len(verts)):
                x, y, z = verts[i]
                z -= 13
                for _ in range(side):
                    x, z = -z, x
                verts[i] = (x, y, z)


MODELS = {"court": court}
