"""Measure a family against separate, verified single-building recipes."""

import json
import re
from pathlib import Path

from studkit.families import select
from studkit.pipeline import build
from studkit.studscript import parse
from studkit.variables import resolve

EXAMPLE = Path("examples/families/pavilion.stud")


def compact(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n"


def placement(part, indent):
    tokens = []
    if "repeat" in part:
        tokens += ["repeat", part["repeat"], "step", *part["step"]]
    for key in ("mirror", "radial"):
        if key in part:
            tokens += [key, part[key]]
    tokens.append(part.get("model", "group"))
    for key, value in part.get("params", {}).items():
        if key == "bays" and part.get("model") == "arcade":
            tokens.append(value)
        else:
            tokens.append(key + "=" + json.dumps(value))
    if "detail" in part:
        tokens.append(part["detail"])
    for key in ("at", "rotate", "scale"):
        if key in part:
            tokens.append(key)
            tokens.extend(part[key] if key == "at" else [part[key]])
    line = indent + " ".join(map(str, tokens))
    if "parts" in part:
        return (
            line
            + " {\n"
            + "".join(placement(item, indent + "  ") for item in part["parts"])
            + indent
            + "}\n"
        )
    return line + "\n"


def standalone(spec):
    lines = ["building " + spec["name"] + " {"]
    if "detail" in spec:
        lines.append("  detail " + spec["detail"])
    if "palette" in spec:
        lines.append(
            "  palette " + " ".join(f"{k}={v}" for k, v in spec["palette"].items())
        )
    lines.extend(placement(part, "  ").rstrip() for part in spec["parts"])
    for key, value in spec.get("require", {}).items():
        suffix = {"symmetry": f" {value}", "no_degenerate_faces": ""}.get(
            key, f" <= {value}"
        )
        lines.append(f"  require {key}" + suffix)
    return "\n".join([*lines, "}", ""])


def compare(path=EXAMPLE, pack=None):
    text = path.read_text(encoding="utf-8-sig")
    doc = parse(text)
    family_json = compact(doc)
    chunks = re.split(r"(?m)(?=^variant[ \t])", text)
    members = [doc["base"], *doc["variants"]]
    results = []
    for member, chunk in zip(members, chunks, strict=True):
        name = member["name"]
        data = build(doc, pack, variant=name)
        spec = resolve(select(doc, name))
        stud = standalone(spec)
        raw = compact(spec)
        if (
            data != build(parse(stud), pack)
            or data != build(json.loads(raw), pack)
            or data != build(json.loads(family_json), pack, variant=name)
        ):
            raise ValueError(f"{name}: output mismatch")
        results.append((name, data["report"], chunk, stud, raw))
    return text, family_json, results


def measure(path=EXAMPLE, pack=None):
    import tiktoken

    encode = tiktoken.get_encoding("o200k_base").encode

    def size(text):
        return len(encode(text, disallowed_special=()))

    source, family, rows = compare(path, pack)
    totals = {
        "family_stud": size(source),
        "family_json": size(family),
        "standalone_stud": sum(size(r[3]) for r in rows),
        "standalone_json": sum(size(r[4]) for r in rows),
    }
    return {
        "totals": totals,
        "members": [
            dict(
                name=name,
                triangles=report["triangles"],
                instances=report["instances"],
                chunk=size(chunk),
                standalone=size(stud),
                json=size(raw),
            )
            for name, report, chunk, stud, raw in rows
        ],
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
