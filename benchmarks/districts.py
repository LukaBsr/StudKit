"""Check frozen district fixtures before comparing complete source files."""

import json
from pathlib import Path

from studkit.pipeline import build
from studkit.studscript import parse


def compare(stem=Path("examples/districts/market")):
    forms = {
        label: stem.with_suffix(ext).read_text(encoding="utf-8")
        for label, ext in (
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
            raise ValueError(f"{label} produces a different district")
    return result["report"], forms


def measure(stem=Path("examples/districts/market")):
    import tiktoken

    report, forms = compare(stem)
    encode = tiktoken.get_encoding("o200k_base").encode
    return dict(report=report, tokens={k: len(encode(v)) for k, v in forms.items()})


if __name__ == "__main__":
    print(json.dumps(measure()))
