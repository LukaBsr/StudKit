"""Built-in models, palette and default triangle budgets."""

from functools import cache

from .architecture import MODELS
from .desert import DESERT
from .district import layout
from .facade import decorated
from .furniture import FURNITURE
from .hall import hall
from .interior import lodge
from .market import market
from .parameters import shown, unknown
from .solids import solid_model
from .street import bench, plaza, road, stairs, streetlamp
from .trades import TRADES

COLORS = dict(
    slate="3e5265",
    edge="a1b5b6",
    iron="263045",
    ink="141526",
    brass="a86138",
    gold="f4c476",
    light="fff1bb",
    red="a32747",
    tile="512735",
    purple="604890",
    amber="ffcb62",
    ember="f46b45",
    violet="b779ff",
    frost="61dcea",
    white="fffbe9",
)
GLOW = {"amber", "ember", "violet", "frost", "white"}

DEFAULT_BUDGET = 5000
BUDGETS = {"lodge": 40000, "market": 100000, **dict.fromkeys(TRADES, 10000)}

# These return scene parts instead of drawing into a Build.
EXPANSIONS = {"district": layout, "market": market}


def block(b, detail):
    """A two-stud cube."""
    b.box("slate", (0, 1, 0), (2, 2, 2))


@cache
def _built_in():
    return {
        "block": block,
        "solid": solid_model,
        "lodge": lodge,
        "hall": hall,
        "road": road,
        "plaza": plaza,
        "stairs": stairs,
        "bench": bench,
        "streetlamp": streetlamp,
        **MODELS,
        **FURNITURE,
        **DESERT,
        **{key: decorated(key, fn) for key, fn in TRADES.items()},
    }


def generators():
    """Return a new name to generator mapping that a pack may extend."""
    return dict(_built_in())


def built_in(model, registry):
    """Tell whether a name still draws the built-in model, not one from a pack."""
    return model in _built_in() and registry.get(model) is _built_in()[model]


def expansion(model):
    """Return the function that expands a model into parts, or None."""
    return EXPANSIONS.get(model) if isinstance(model, str) else None


def named_model(holder, registry):
    """Return the model key of a recipe or part once it is known to exist."""
    if "model" not in holder:
        raise ValueError("expected a model or parts")
    model = holder["model"]
    if not isinstance(model, str):
        raise ValueError(f"model must be a string, got {shown(model)}")
    known = {**registry, **EXPANSIONS}
    if model not in known:
        raise ValueError(unknown("Unknown model", model, sorted(known)))
    return model
