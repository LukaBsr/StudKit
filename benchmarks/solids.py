"""Compare recipe text and warm construction cost for a public solid."""

import argparse
import json
import statistics
import time
from pathlib import Path

import tiktoken

from studkit.capture import capture
from studkit.native import artifacts
from studkit.pipeline import build
from studkit.preview import preview
from studkit.studscript import parse


def measure(path, output=None, browser=None):
    text = path.read_text(encoding="utf-8").strip()
    spec = parse(text)
    compact = json.dumps(spec, separators=(",", ":"))
    encode = tiktoken.get_encoding("o200k_base").encode
    data = build(spec)
    files = artifacts(data)
    if files != artifacts(build(json.loads(compact))):
        raise ValueError("JSON and StudScript exports differ")
    samples = []
    for _ in range(5):
        start = time.perf_counter()
        build(spec)
        samples.append((time.perf_counter() - start) * 1000)
    if output:
        html = preview(data, output, open_browser=False)
        if browser:
            html.with_suffix(".png").write_bytes(capture(html, browser))
    return dict(
        name=data["name"],
        triangles=data["triangles"],
        glb_bytes=len(files[data["name"] + ".glb"]),
        stud_tokens=len(encode(text)),
        json_tokens=len(encode(compact)),
        build_ms=round(statistics.median(samples), 3),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--browser", type=Path)
    args = parser.parse_args()
    if args.browser and not args.out:
        parser.error("--browser requires --out")
    for case in ("plain", "carved"):
        result = measure(
            Path("examples/solids") / (case + ".stud"), args.out, args.browser
        )
        print(json.dumps(result))


if __name__ == "__main__":
    main()
