"""Compare complete recipes and existing Python calls without generator costs."""

import inspect
from pathlib import Path

from studkit.architecture import arcade
from studkit.geometry import Build
from studkit.pipeline import build, load_recipe
from studkit.registry import COLORS, GLOW

from .courtyard import court


def measurements():
    for path, fn, bays, detail, pack in [
        ("examples/arcade", arcade, 2, 1, None),
        ("examples/gallery", arcade, 5, 2, None),
        ("benchmarks/court", court, 5, 2, Path("benchmarks/courtyard.py")),
    ]:
        json_path = Path(path + ".json")
        script = Path(path + ".stud")
        spec = load_recipe(json_path)
        data = build(spec, pack)
        other = build(load_recipe(script), pack)
        b = Build(spec["model"], GLOW)
        fn(b, detail, bays)
        b.validate(COLORS, spec.get("budget", 5000))
        if data != other or b.groups != data["groups"]:
            raise ValueError(f"{path}: geometry, palette or output mismatch")
        call = f"{fn.__name__}(b,{detail},{bays})\n"
        yield (
            path,
            data["triangles"],
            {
                "JSON": json_path.read_text(encoding="utf-8"),
                "StudScript": script.read_text(encoding="utf-8"),
                "Python call": call,
                "Python + validation": call
                + f"b.validate(COLORS,{spec.get('budget', 5000)})\n",
            },
        )


if __name__ == "__main__":
    import tiktoken

    encode = tiktoken.get_encoding("o200k_base").encode
    print("New court function only", len(encode(inspect.getsource(court))))
    for name, triangles, values in measurements():
        print(
            name, triangles, {key: len(encode(value)) for key, value in values.items()}
        )
