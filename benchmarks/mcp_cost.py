"""Compare visible requests and text results on identical isolated builds."""

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import tiktoken
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def compact(data):
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


async def measure(root, recipe, pack=None, browser=None, captures=None):
    encode = tiktoken.get_encoding("o200k_base").encode

    def cost(text):
        return len(encode(text, disallowed_special=()))

    plugin = ["--pack", pack] if pack else []
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "studkit.server",
            "--root",
            str(root),
            *plugin,
            *(["--browser", str(browser)] if browser else []),
        ],
    )

    def command(*args):
        paths = [str(root / a) if a in (recipe, pack) else a for a in args]
        return subprocess.check_output(
            [sys.executable, "-m", "studkit", *paths, "--out", str(root / "cli")],
            text=True,
        ).strip()

    stats = {}
    discovery = {}
    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()
        schemas = [
            t.model_dump(mode="json", by_alias=True, exclude_none=True)
            for t in (await client.list_tools()).tools
        ]
        schema = cost(compact(schemas))
        for mode, tool in [
            ("check", "validate"),
            ("native", "export_native"),
            ("preview", "preview_model"),
        ]:
            args = [recipe, "--mode", mode, *plugin]
            if mode == "preview":
                args.append("--no-open")
            cli = command(*args)
            if mode == "preview":
                cli = "build/" + Path(cli).relative_to(root / "cli").as_posix()
            request = {"name": tool, "arguments": {"recipe": recipe}}
            result = await client.call_tool(**request)
            if result.isError:
                raise ValueError(result.content[0].text)
            answer = result.content[0].text
            if mode == "check" and cli.splitlines()[0] != answer:
                raise ValueError("Validation mismatch")
            stats[mode] = dict(
                cli=[cost(subprocess.list2cmdline(["studkit", *args])), cost(cli)],
                mcp=[cost(compact(request)), cost(answer)],
            )
        for model in (None, "hall"):
            args = ["--models", *([model] if model else []), *plugin]
            cli = command(*args)
            request = {
                "name": "catalog",
                "arguments": {"model": model} if model else {},
            }
            result = await client.call_tool(**request)
            if result.isError:
                raise ValueError(result.content[0].text)
            answer = result.content[0].text
            if cli != answer:
                raise ValueError("Catalogue mismatch")
            discovery[model or "models"] = dict(
                cli=[cost(subprocess.list2cmdline(["studkit", *args])), cost(cli)],
                mcp=[cost(compact(request)), cost(answer)],
            )
        expected = {
            f.relative_to(root / "cli"): f.read_bytes()
            for f in (root / "cli").rglob("*")
            if f.is_file()
        }
        actual = {
            f.relative_to(root / "build"): f.read_bytes()
            for f in (root / "build").rglob("*")
            if f.is_file()
        }
        if not expected or actual != expected:
            raise ValueError("Native or HTML output mismatch")
        if browser:
            for name, args in [
                ("inspect_model", {}),
                ("preview_model", {"view": "iso"}),
            ]:
                result = await client.call_tool(name, {"recipe": recipe, **args})
                if result.isError:
                    raise ValueError(result.content[0].text)
                print(result.content[0].text)
            for ext in ("*.png", "*.html"):
                for file in (root / "build").rglob(ext):
                    if file.name != "Palette.png":
                        if not captures:
                            continue
                        target = captures
                        target.mkdir(exist_ok=True, parents=True)
                        shutil.copy2(file, target / file.name)
    return dict(
        tools=len(schemas),
        schema=schema,
        discovery=discovery,
        steps=stats,
        **{
            key: sum(sum(step[key]) for step in stats.values())
            for key in ("cli", "mcp")
        },
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "recipe", type=Path, nargs="?", default=Path("examples/arcade.stud")
    )
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--asset", type=Path, action="append", default=[])
    parser.add_argument("--browser", type=Path)
    parser.add_argument("--captures", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        for source in [args.recipe, *args.asset, *([args.pack] if args.pack else [])]:
            shutil.copy2(source, root / source.name)
        print(
            compact(
                asyncio.run(
                    measure(
                        root,
                        args.recipe.name,
                        args.pack.name if args.pack else None,
                        args.browser,
                        args.captures,
                    )
                )
            )
        )


if __name__ == "__main__":
    main()
