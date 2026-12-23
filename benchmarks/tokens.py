"""Run from the root with python -m benchmarks.tokens."""

import inspect
import json
from pathlib import Path

from studkit.architecture import arcade
from studkit.geometry import Build
from studkit.pipeline import build
from studkit.registry import GLOW

from .direct import direct


def compare():
    recipe = Path("examples/arcade.json").read_text(encoding="utf-8")
    result = build(json.loads(recipe))
    for fn in (direct, lambda b: arcade(b, 1, bays=2)):
        b = Build("arcade", GLOW)
        fn(b)
        if b.groups != result["groups"]:
            raise ValueError("Vertex, polygon or material mismatch")
    return result["triangles"], {
        "direct": inspect.getsource(direct),
        "generator": inspect.getsource(arcade),
        "recipe": recipe,
        "call": "arcade(b, 1, bays=2)\n",
    }


if __name__ == "__main__":
    import tiktoken

    count = tiktoken.get_encoding("o200k_base").encode
    triangles, texts = compare()
    print("Triangles", triangles)
    for name, value in texts.items():
        print(name, len(count(value)))
