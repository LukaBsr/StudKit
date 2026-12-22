"""Measure warm native generation and export with separate memory tracing."""

import gc
import json
import platform
import statistics
import tempfile
import time
import tracemalloc
from pathlib import Path

from studkit.__main__ import build, load_recipe
from studkit.native import artifacts


def measure(stem, pack=None, repeats=5):
    import tiktoken

    script = stem.with_suffix(".stud")
    equivalent = stem.with_suffix(".json")

    def generate():
        return build(load_recipe(script), pack)

    model = generate()
    reference = artifacts(model)
    if artifacts(build(load_recipe(equivalent), pack)) != reference:
        raise ValueError("JSON and StudScript native files differ")
    samples = []
    with tempfile.TemporaryDirectory() as output:

        def run():
            start = time.perf_counter()
            data = generate()
            generated = time.perf_counter()
            files = artifacts(data)
            for name, content in files.items():
                (Path(output) / name).write_bytes(content)
            end = time.perf_counter()
            if files != reference:
                raise ValueError("native output is not deterministic")
            return generated - start, end - generated, end - start

        run()
        for _ in range(repeats):
            gc.collect()
            samples.append(run())
        gc.collect()
        tracemalloc.start()
        try:
            run()
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()

    encode = tiktoken.get_encoding("o200k_base").encode
    return {
        "name": model["name"],
        "python": platform.python_version(),
        "runs": repeats,
        "triangles": model["triangles"],
        "collisions": len(model.get("collisions", [])),
        "median_ms": dict(
            zip(
                ("generate", "export", "total"),
                [round(statistics.median(col) * 1000, 2) for col in zip(*samples)],
                strict=True,
            )
        ),
        "traced_peak_bytes": peak,
        "file_bytes": {name: len(blob) for name, blob in reference.items()},
        "source_tokens": {
            p.suffix: len(encode(p.read_text(encoding="utf-8")))
            for p in (script, equivalent)
        },
    }


if __name__ == "__main__":
    for stem in ("examples/arcade", "examples/inns/wayfarer"):
        print(json.dumps(measure(Path(stem))))
