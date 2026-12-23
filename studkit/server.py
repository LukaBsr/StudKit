"""Local MCP entry point. The operator chooses the project at startup."""

import argparse
import asyncio
import contextlib
import json
import sys
import tempfile
from collections import deque
from itertools import islice
from pathlib import Path
from typing import Literal

from .capture import capture
from .catalog import catalog as describe_models
from .native import artifacts, outdated
from .pipeline import build, load_recipe, sources
from .preview import preview

MAX_RECIPES = 100
MAX_FOLDERS = 1000


class Project:
    def __init__(self, root, pack=None):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Expected a project directory")

        self.pack = self.source(pack, (".py",)) if pack else None

    def model(self, recipe, variant):
        with contextlib.redirect_stdout(sys.stderr):
            return build(load_recipe(self.source(recipe)), self.pack, variant=variant)

    def catalog(self, model):
        with contextlib.redirect_stdout(sys.stderr):
            return describe_models(*sources(self.pack), model)

    def recipes(self):
        """Yield candidates level by level, without entering links or output."""
        folders = deque([self.root])
        for _ in range(MAX_FOLDERS):
            if not folders:
                return
            folder = folders.popleft()
            try:
                for path in sorted(folder.iterdir(), key=lambda p: p.name):
                    name = path.name.lower()
                    if path.is_dir():
                        hidden = name == "build" or name.startswith(".")
                        if not hidden and path.resolve() == path:
                            folders.append(path)
                    elif (
                        path.suffix.lower() in (".stud", ".json")
                        and path.is_file()
                        and path.resolve().is_relative_to(self.root)
                    ):
                        yield path.relative_to(self.root).as_posix()
            except OSError:
                continue

    def save(self, name, files, remove=()):
        folder = self.root / "build" / name
        for path in (folder.parent, folder):
            if path.resolve() != path:
                raise ValueError("Linked output directory")
            path.mkdir(exist_ok=True)
        for filename in remove:
            (folder / filename).unlink(missing_ok=True)
        for filename, data in files.items():
            dest = folder / filename
            if dest.parent != folder or dest.resolve() != dest:
                raise ValueError("Invalid output file")
            with tempfile.TemporaryDirectory(dir=folder) as temp:
                staged = Path(temp) / "asset"
                staged.write_bytes(data)
                staged.replace(dest)
        return folder.relative_to(self.root).as_posix()

    def source(self, name, extensions=(".stud", ".json")):
        path = Path(name)
        if path.anchor or ".." in path.parts or ":" in name:
            raise ValueError("Use a project-relative path")
        resolved = (self.root / path).resolve(strict=True)
        if (
            not resolved.is_relative_to(self.root)
            or not resolved.is_file()
            or resolved.suffix.lower() not in extensions
        ):
            raise ValueError("Unsupported file or outside project")
        return resolved


def create_server(project, browser=None):
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("StudKit", log_level="WARNING")

    @server.tool()
    def recipes() -> list[str]:
        """List up to 100 StudScript and JSON candidates."""
        return list(islice(project.recipes(), MAX_RECIPES))

    @server.tool(structured_output=False)
    def catalog(model: str | None = None) -> str:
        """List models, or the parameters of one."""
        return project.catalog(model)

    @server.tool(structured_output=False)
    def validate(recipe: str, variant: str | None = None) -> str:
        """Check a project recipe and triangle budget."""
        data = project.model(recipe, variant)
        return f"{data['name']} {data['triangles']} triangles"

    @server.tool(structured_output=False)
    def export_native(recipe: str, variant: str | None = None) -> str:
        """Write GLB, shapes, palette and available collision files."""
        data = project.model(recipe, variant)
        files = artifacts(data)
        name = data["name"]
        folder = project.save(name, files, outdated(name, files))
        return f"{folder}/{name}.glb"

    @server.tool(structured_output=False)
    def inspect_model(recipe: str, variant: str | None = None) -> str:
        """Report bounds, triangle count, materials and collision count."""
        data = project.model(recipe, variant)
        groups = data["groups"]
        axes = list(zip(*(point for points, _, _ in groups for point in points)))
        bounds = (
            [[round(fn(axis), 4) for axis in axes] for fn in (min, max)]
            if axes
            else [[0, 0, 0]] * 2
        )
        return json.dumps(
            dict(
                bounds=bounds,
                triangles=data["triangles"],
                materials=sorted({m for _, _, paint in groups for m in paint}),
                collisions=len(data.get("collisions", [])),
            ),
            separators=(",", ":"),
        )

    @server.tool(structured_output=False)
    async def preview_model(
        recipe: str,
        variant: str | None = None,
        view: Literal["iso", "front", "side", "top", "back"] | None = None,
    ) -> str:
        """Save offline HTML. Supply a view for PNG when Chromium is configured."""
        if view and not browser:
            raise ValueError("PNG requires --browser at server startup")
        data = project.model(recipe, variant)
        name = data["name"]
        with tempfile.TemporaryDirectory() as temp:
            path = preview(data, Path(temp), open_browser=False)
            files = {path.name: path.read_bytes()}
            if view:
                files[f"{name}-{view}.png"] = await asyncio.to_thread(
                    capture, path, browser, view
                )
        folder = project.save(name, files)
        return " ".join(f"{folder}/{file}" for file in files)

    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--pack", help="Trusted Python pack relative to the project")
    parser.add_argument(
        "--browser", type=Path, help="Local Chromium executable for PNG capture"
    )
    args = parser.parse_args()
    try:
        project = Project(args.root, args.pack)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    create_server(project, args.browser).run(transport="stdio")


if __name__ == "__main__":
    main()
