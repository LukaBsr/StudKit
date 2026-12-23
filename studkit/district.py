"""Expand a two-sided avenue into ordinary scene instances."""

from .parameters import LUMINOUS, limits, within


@limits(
    pairs=range(1, 5),
    gap=range(6, 15),
    width=range(12, 29),
    floors=range(1, 4),
    pane=LUMINOUS,
)
def layout(pairs=3, gap=10, width=20, floors=2, pane="frost"):
    """An avenue of facing halls with paving, benches and streetlamps.

    Reserve four studs of pavement between each facade and the road.
    """
    within(layout, pairs=pairs, gap=gap, width=width, floors=floors)
    stride = 18 + gap
    length = pairs * stride
    square = -length / 2 - 10
    parts = []

    def add(model, x, z, turn=0, **params):
        parts.append(dict(model=model, at=[x, 0, z], rotate=turn, params=params))

    add("road", 0, 0, width=width, length=length)
    add("plaza", 0, square, width=width + 36, depth=20)
    for side in (-1, 1):
        turn = -90 * side
        edge = side * width / 2
        add("road", edge + side * 2, 0, width=4, length=length)
        add("bench", edge + side * 4, square, turn)
        for i in range(pairs):
            z = (i - (pairs - 1) / 2) * stride
            tall = (i + (side == 1)) % 2 == 0
            add(
                "hall",
                edge + side * 12,
                z,
                turn,
                floors=floors if tall else 1,
                balcony=tall and floors > 1,
                pane=pane if tall else "amber",
                spire=i == 0,
                pitch=1.1 if tall else 0.8,
                furnished=i == 0,
            )
            add("streetlamp", edge + side * 1.5, z - stride / 2 + 2)
    return parts
