"""Text recipes to low-poly geometry for Roblox.

The names in __all__ are the public API of docs/python.md. They load on first use, so
that importing the package stays fast.
"""

from importlib import import_module
from typing import TYPE_CHECKING

from .geometry import Build as Build

if TYPE_CHECKING:
    from .native import artifacts as artifacts
    from .native import model_glb as model_glb
    from .pipeline import build as build
    from .pipeline import load_recipe as load_recipe
    from .studio import studio_script as studio_script

_LAZY = {
    "load_recipe": "pipeline",
    "build": "pipeline",
    "artifacts": "native",
    "model_glb": "native",
    "studio_script": "studio",
}
__all__ = ["Build", *_LAZY]


def __getattr__(name):
    if name not in _LAZY:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{_LAZY[name]}", __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted({*globals(), *__all__})
