"""Compare full inn recipes, including their collision output."""

import json
from pathlib import Path

from studkit.pipeline import build
from studkit.studscript import parse

WAYFARER = Path("examples/inns/wayfarer")


def compare(stem=WAYFARER):
    forms = {
        name: stem.with_suffix(ext).read_text(encoding="utf-8")
        for name, ext in (
            ("StudScript", ".stud"),
            ("Compact JSON", ".json"),
            ("Explicit StudScript", ".explicit.stud"),
        )
    }
    result = build(parse(forms["StudScript"]))
    for label, spec in (
        ("Compact JSON", json.loads(forms["Compact JSON"])),
        ("Explicit StudScript", parse(forms["Explicit StudScript"])),
    ):
        if build(spec) != result:
            raise ValueError(
                f"{label} produces different geometry, materials, collisions or report"
            )
    vertices = sum(len(points) for points, _, _ in result["groups"])
    # Packed XYZ float32, triangle uint32 indices, AABB center/size float32.
    payload = 12 * (vertices + result["triangles"]) + 24 * len(result["collisions"])
    return dict(**result["report"], vertices=vertices, packed_bytes=payload), forms


def measure(stem=WAYFARER):
    import tiktoken

    report, forms = compare(stem)
    encode = tiktoken.get_encoding("o200k_base").encode
    return dict(report=report, tokens={k: len(encode(v)) for k, v in forms.items()})


if __name__ == "__main__":
    print(json.dumps(measure()))
