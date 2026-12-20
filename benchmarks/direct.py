"""Two bays using the same pier, ring and trim components as the recipe."""

from studkit.architecture import _arch_ring, _pier, _trim


def direct(b):
    width = 4.6 * 2
    spring = 3.45
    crown = spring + 2.3
    for index in range(3):
        _pier(b, 1, -width / 2 + index * 4.6, spring)
    for index in range(2):
        x = -width / 2 + (index + 0.5) * 4.6
        _arch_ring(b, 1, x, spring, 2.3, 0.45, 0.94, spandrel=True)
    y = crown - 0.58
    for x in (-width / 2 + 0.38, width / 2 - 0.38, 0):
        for z in (-0.38, 0.38):
            b.poly(
                "brass",
                [(x, y - 0.17), (x + 0.14, y), (x, y + 0.17), (x - 0.14, y)],
                z,
                0.09,
            )
    _trim(b, "slate", 0, crown + 0.13, width + 0.23, 0.20, 1.08)
    _trim(b, "edge", 0, crown + 0.33, width + 0.44, 0.13, 1.23)
