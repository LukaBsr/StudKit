"""Compare single-building recipes against calls to shared building components."""

import inspect
import json
from pathlib import Path

from studkit.geometry import Build
from studkit.hall import facades, furnishings, hall
from studkit.pipeline import build
from studkit.registry import COLORS, GLOW
from studkit.roof import roof
from studkit.shell import Plan, shell
from studkit.studscript import parse


def assembled(b):
    plan = Plan(3, 18, 12, 0.9)
    shell(b, plan)
    facades(b, 1, plan, "amber")
    roof(b, 1, plan.width, plan.depth, plan.eaves, plan.pitch, True)
    furnishings(b, 1, plan)


def compare():
    stem = Path("examples/halls/study")
    script = stem.with_suffix(".stud").read_text(encoding="utf-8")
    raw = stem.with_suffix(".json").read_text(encoding="utf-8")
    result = build(parse(script))
    if result != build(json.loads(raw)):
        raise ValueError("JSON and StudScript differ")
    for run in (
        assembled,
        lambda b: hall(b, 1, depth=18, pitch=0.9, spire=True, furnished=True),
    ):
        b = Build("hall", GLOW)
        run(b)
        b.validate(COLORS, 8000)
        if b.groups != result["groups"]:
            raise ValueError("Component assembly differs from generated hall")
    return result["triangles"], {
        "StudScript": script,
        "JSON": raw,
        "Python call": "hall(b,1,depth=18,pitch=0.9,spire=True,furnished=True)\n",
        "Assembly function": inspect.getsource(assembled),
    }


if __name__ == "__main__":
    import tiktoken

    count = tiktoken.get_encoding("o200k_base").encode
    tris, forms = compare()
    print("Triangles", tris)
    print({name: len(count(text)) for name, text in forms.items()})
