"""Build, inspect, and export a recipe without modifying its source."""

import argparse
import json
import os
import re
import runpy
import shutil
import struct
import subprocess
from pathlib import Path

from .constraints import inspect_mesh
from .families import select
from .geometry import Build
from .native import artifacts
from .preview import preview
from .registry import BUDGETS, COLORS, DEFAULT_BUDGET, GLOW, expansion, generators
from .registry import block as block
from .scene import compose
from .studscript import parse
from .variables import resolve


def build(spec, pack=None, *, variant=None):
    spec = select(spec, variant)
    if "parts" in spec:
        spec = resolve(spec)
    scene = "parts" in spec
    allowed = {"name", "detail", "palette"} | (
        {"parts", "require", "collisions"} if scene else {"model", "params", "budget"}
    )
    if set(spec) - allowed:
        raise ValueError("Unknown recipe field")
    model = None if scene else spec["model"]
    name = spec["name"] if scene else spec.get("name", model)
    if not re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,47}", name):
        raise ValueError("Invalid model name")
    colors = COLORS.copy()
    registry = generators()
    if pack:
        plugin = runpy.run_path(str(pack))
        registry.update(plugin["MODELS"])
        colors.update(plugin.get("COLORS", {}))
    colors.update(spec.get("palette", {}))
    if not all(re.fullmatch("[0-9a-fA-F]{6}", s) for s in colors.values()):
        raise ValueError("Expected RGB hex")
    detail = ["low", "high", "max"].index(spec.get("detail", "high"))
    b = Build(name, GLOW)
    report = {}
    if scene:
        req = spec.get("require", {})
        if not isinstance(req, dict):
            raise ValueError("expected requirements object")
        budget = req.get("triangles", DEFAULT_BUDGET)
        if type(budget) is not int or budget < 1:
            raise ValueError("invalid triangle budget")
        if "collisions" in spec and spec["collisions"] != "automatic":
            raise ValueError("expected automatic collisions")
        instances = compose(
            b,
            spec["parts"],
            registry,
            colors,
            budget,
            spec.get("detail", "high"),
            collisions="collisions" in spec,
        )
        report["report"] = {**inspect_mesh(b, req), "instances": instances}
        if b.collisions:
            report["collisions"] = [
                dict(name=n, center=c, size=s) for n, c, s in b.collisions
            ]
            report["report"]["collision_boxes"] = len(b.collisions)
    else:
        if expansion(model) is None and model not in registry:
            raise ValueError(f"Unknown model {model}")
        budget = spec.get("budget", BUDGETS.get(model, DEFAULT_BUDGET))
        if type(budget) is not int:
            raise ValueError("Budget must be an integer")
        if expansion(model):
            compose(
                b,
                [dict(model=model, params=spec.get("params", {}))],
                registry,
                colors,
                budget,
                spec.get("detail", "high"),
            )
        else:
            registry[model](b, detail, **spec.get("params", {}))
        b.validate(colors, budget)
    return dict(
        name=name,
        palette=colors,
        glow=sorted(GLOW),
        groups=b.groups,
        triangles=b.triangles(),
        **report,
    )


def load_recipe(path: Path):
    """Preserve v0.1 JSON handling for every suffix except .stud."""
    text = path.read_text(encoding="utf-8-sig")
    return parse(text) if path.suffix.lower() == ".stud" else json.loads(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "recipe",
        type=Path,
        help="StudScript or JSON recipe, or a StudKit GLB for preview",
    )
    parser.add_argument(
        "--no-open", action="store_true", help="write preview without opening a browser"
    )
    parser.add_argument("--pack", type=Path, help="Local trusted Python plugin")
    parser.add_argument("--variant", help="Named member of a building family")
    parser.add_argument("--out", type=Path, default=Path("build"))
    parser.add_argument("--blender", default=os.getenv("BLENDER"))
    parser.add_argument(
        "--mode",
        choices=["check", "native", "preview", "render", "export", "all"],
        default="check",
        help="native writes GLB, Shapes.json, palette and optional collisions without Blender",
    )
    parser.add_argument(
        "--rust-worker",
        type=Path,
        help="Trusted experimental executable for recipe native or preview mode",
    )
    a = parser.parse_args()
    if a.no_open and a.mode != "preview":
        parser.error("--no-open requires --mode preview")
    try:
        worker = None
        if a.rust_worker:
            if a.mode not in ("native", "preview") or a.recipe.suffix.lower() == ".glb":
                parser.error(
                    "--rust-worker requires a recipe with native or preview mode"
                )
            from .worker import RustWorker

            worker = RustWorker(a.rust_worker)
        if a.mode == "preview":
            if a.recipe.suffix.lower() == ".glb":
                if a.pack or a.variant:
                    parser.error("packs and variants require recipes")
                source = a.recipe
            else:
                source = build(load_recipe(a.recipe), a.pack, variant=a.variant)
            print(preview(source, a.out, open_browser=not a.no_open, worker=worker))
            return
        data = build(load_recipe(a.recipe), a.pack, variant=a.variant)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"{a.recipe}: {exc}")
    print(data["name"], data["triangles"], "triangles", flush=True)
    if "report" in data:
        print(json.dumps(data["report"], sort_keys=True))
    if a.mode == "check":
        return
    target = (a.out / data["name"]).resolve()
    if a.mode == "native":
        try:
            files = artifacts(data, worker=worker)
            target.mkdir(exist_ok=True, parents=True)
            for filename, content in files.items():
                (target / filename).write_bytes(content)
        except (ValueError, OSError, OverflowError, struct.error) as exc:
            parser.error(f"{a.recipe}: {exc}")
        return
    if not a.blender:
        a.blender = shutil.which("blender")
    if not a.blender:
        parser.error("Set BLENDER or --blender to the Blender executable")
    target.mkdir(exist_ok=True, parents=True)
    if "collisions" in data:
        (target / "Collisions.json").write_text(
            json.dumps(data["collisions"], separators=(",", ":")), encoding="utf-8"
        )
    path = target / "mesh.json"
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    subprocess.run(
        [
            a.blender,
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(Path(__file__).with_name("export.py")),
            "--",
            str(path),
            a.mode,
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
