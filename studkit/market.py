"""Seeded placement of trades in the standard avenue footprint."""

from random import Random

from .district import layout
from .parameters import SEEDS, limits, within

THEMES = {
    "dark_fantasy": (("red", "purple", "tile", "brass"), ("amber", "violet", "ember")),
    "harbor": (("slate", "edge", "iron", "brass"), ("frost", "white", "amber")),
    "autumn": (("red", "brass", "tile", "gold"), ("amber", "ember", "white")),
}


@limits(
    seed=SEEDS,
    theme=THEMES,
    variation=["low", "high"],
    gap=layout.limits["gap"],
    width=layout.limits["width"],
)
def market(
    *,
    inn=0,
    forge=0,
    shop=0,
    tower=0,
    seed=0,
    theme="dark_fantasy",
    variation="high",
    gap=6,
    width=20,
):
    """A seeded avenue of 1 to 8 trades: give a count per trade."""
    counts = dict(inn=inn, forge=forge, shop=shop, tower=tower)
    if (
        any(type(n) is not int or n < 0 for n in counts.values())
        or not 1 <= sum(counts.values()) <= 8
    ):
        raise ValueError("use nonnegative trade counts totaling 1..8")
    within(market, seed=seed, theme=theme, variation=variation)
    rng = Random(seed)
    trades = [key for key, n in counts.items() for _ in range(n)]
    # Random.random has a stable seeded sequence across Python releases.
    trades.sort(key=lambda _: rng.random())
    accents, panes = THEMES[theme]
    offset = int(rng.random() * 12)
    plots = layout(pairs=(len(trades) + 1) // 2, gap=gap, width=width)
    result = []
    for part in plots:
        if part["model"] == "hall":
            if not trades:
                continue
            trade = trades.pop()
            i = offset + len(trades) if variation == "high" else offset
            part["model"] = trade
            part["params"] = dict(
                accent=accents[i % 4],
                pane=panes[i % 3],
                pitch=(0.8, 0.9, 1, 1.1)[(i // 2) % 4],
                awning=trade == "shop",
                chimney=trade in ("forge", "inn"),
                timber=trade == "inn" or (trade == "shop" and i % 2 == 0),
            )
        elif part["model"] == "streetlamp":
            part["params"] = {"pane": panes[0]}
        result.append(part)
    return result
