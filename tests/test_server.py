import asyncio
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

from studkit.server import Project


class ProjectTests(unittest.TestCase):
    def test_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            project = Project(root)
            (root / "scene.stud").touch()
            self.assertEqual(
                project.source("scene.stud"), root.resolve() / "scene.stud"
            )
            for name in (
                "../scene.stud",
                str(root.resolve() / "scene.stud"),
                "file:stream.stud",
            ):
                with self.assertRaises(ValueError):
                    project.source(name)


@unittest.skipUnless(importlib.util.find_spec("mcp"), "install the mcp extra")
class ServerTests(unittest.TestCase):
    def test_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def connect(root):
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "studkit.server", "--root", str(root)],
            )
            async with (
                stdio_client(params) as streams,
                ClientSession(*streams) as client,
            ):
                await client.initialize()
                names = {t.name for t in (await client.list_tools()).tools}
                self.assertIn("recipes", names)
                result = await client.call_tool("recipes", {})
                self.assertFalse(result.isError)
                self.assertIn("item.json", str(result.content))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "item.json").write_text('{"model":"block"}')
            asyncio.run(connect(root))
