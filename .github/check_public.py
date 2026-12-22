"""Block accidental inclusion of local asset packs in tracked files."""

import subprocess
from pathlib import Path

files = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
for name in filter(None, files):
    path = Path(name.lower())
    if "private" in path.parts or path.suffix in {
        ".blend",
        ".fbx",
        ".glb",
        ".rbxl",
        ".rbxlx",
        ".rbxm",
        ".rbxmx",
    }:
        raise SystemExit(f"Remove private or generated file {name}")
