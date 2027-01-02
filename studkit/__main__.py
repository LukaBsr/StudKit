"""Build, inspect, and export a recipe without modifying its source."""

import argparse
import json
import os
import shutil
import struct
import subprocess
from pathlib import Path

from .catalog import catalog
from .geometry import Build as Build
from .glb import mesh_summary
from .native import artifacts, model_glb, outdated
from .pipeline import build as build
from .pipeline import load_recipe as load_recipe
from .pipeline import sources
from .preview import preview
from .registry import COLORS as COLORS
from .registry import GLOW as GLOW
from .registry import block as block


def _trimmed(data, glb):
    left, total = mesh_summary(glb)["triangles"], data["triangles"]
    print(f"hidden faces removed, {left} of {total} triangles left")


def _parser():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "recipe",
        nargs="?",
        type=Path,
        help="StudScript or JSON recipe, or a StudKit GLB for preview",
    )
    parser.add_argument(
        "--models",
        nargs="?",
        const="",
        metavar="MODEL",
        help="list the available models, or the parameters of one, and exit",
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
        help="native writes GLB, Shapes.json, palette and optional collision files without Blender",
    )
    parser.add_argument(
        "--rust-worker",
        type=Path,
        help="Trusted experimental executable for recipe native or preview mode",
    )
    parser.add_argument(
        "--trim-hidden",
        action="store_true",
        help="leave faces enclosed by other parts out of the GLB in native or preview mode",
    )
    return parser


def main():
    parser = _parser()
    a = parser.parse_args()
    if a.models is not None:
        if a.recipe:
            parser.error("--models does not take a recipe")
        try:
            print(catalog(*sources(a.pack), a.models or None))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            parser.error(str(exc))
        return
    if a.recipe is None:
        parser.error("the following arguments are required: recipe")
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
        if a.trim_hidden and (
            a.mode not in ("native", "preview") or a.recipe.suffix.lower() == ".glb"
        ):
            parser.error("--trim-hidden requires a recipe with native or preview mode")
        if a.mode == "preview":
            glb = None
            if a.recipe.suffix.lower() == ".glb":
                if a.pack or a.variant:
                    parser.error("packs and variants require recipes")
                source = a.recipe
            else:
                source = build(load_recipe(a.recipe), a.pack, variant=a.variant)
                if a.trim_hidden:
                    glb = model_glb(source, worker=worker, trim_hidden=True)
                    _trimmed(source, glb)
            options = dict(open_browser=not a.no_open, worker=worker, glb=glb)
            print(preview(source, a.out, **options))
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
            files = artifacts(data, worker=worker, trim_hidden=a.trim_hidden)
            target.mkdir(exist_ok=True, parents=True)
            for filename in outdated(data["name"], files):
                (target / filename).unlink(missing_ok=True)
            for filename, content in files.items():
                (target / filename).write_bytes(content)
        except (ValueError, OSError, OverflowError, struct.error) as exc:
            parser.error(f"{a.recipe}: {exc}")
        glb = files[data["name"] + ".glb"]
        summary = mesh_summary(glb)
        if "scene" in data or summary["meshes"] > 2:
            print(
                "{meshes} meshes placed {placed} times, "
                "largest {largest} triangles".format(**summary)
            )
        if a.trim_hidden:
            _trimmed(data, glb)
        return
    # The Blender script joins everything and needs only the flat geometry.
    data.pop("scene", None)
    if not a.blender:
        a.blender = shutil.which("blender")
    if not a.blender:
        parser.error("Set BLENDER or --blender to the Blender executable")
    target.mkdir(exist_ok=True, parents=True)
    boxes = target / "Collisions.json"
    if "collisions" in data:
        boxes.write_text(
            json.dumps(data["collisions"], separators=(",", ":")), encoding="utf-8"
        )
    else:
        boxes.unlink(missing_ok=True)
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
