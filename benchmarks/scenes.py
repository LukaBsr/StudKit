"""Source comparison for explicit and repeated scenes."""

import json
from pathlib import Path

from studkit.__main__ import build, load_recipe


def compare(path=Path("examples/cloister.stud"), pack=None):
    spec = load_recipe(path)
    compiled = build(spec, pack)
    parts = []
    for part in spec["parts"]:
        item = part.copy()
        count = item.pop("repeat", 1)
        step = item.pop("step", [0, 0, 0])
        base = item.get("at", [0, 0, 0])
        for i in range(count):
            placement = item.copy()
            if count > 1:
                placement["at"] = [v + i * d for v, d in zip(base, step, strict=True)]
            parts.append(placement)
    expanded = {**spec, "parts": parts}
    source = path.read_text(encoding="utf-8")
    compact = json.dumps(spec, separators=(",", ":")) + "\n"
    explicit = json.dumps(expanded, separators=(",", ":")) + "\n"
    for text in (compact, explicit):
        if build(json.loads(text), pack) != compiled:
            raise ValueError("Repeated and explicit outputs differ")
    return compiled["report"], {
        "StudScript": source,
        "JSON repeated": compact,
        "JSON expanded": explicit,
    }


if __name__ == "__main__":
    import tiktoken

    count = tiktoken.get_encoding("o200k_base").encode
    report, files = compare()
    print(report)
    print({name: len(count(text)) for name, text in files.items()})
