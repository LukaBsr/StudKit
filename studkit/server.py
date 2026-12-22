"""Local MCP entry point. The operator chooses the project at startup."""

import argparse
from pathlib import Path


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Expected a project directory")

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


def create_server(project):
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("StudKit", log_level="WARNING")

    @server.tool()
    def recipes() -> list[str]:
        """List up to 100 top-level StudScript and JSON candidates."""
        return sorted(
            p.name
            for p in project.root.iterdir()
            if p.suffix.lower() in {".stud", ".json"}
            and p.is_file()
            and p.resolve().is_relative_to(project.root)
        )[:100]

    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    try:
        project = Project(args.root)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    create_server(project).run(transport="stdio")


if __name__ == "__main__":
    main()
