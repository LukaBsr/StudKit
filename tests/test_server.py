import asyncio
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studkit.server import Project


class ProjectTests(unittest.TestCase):
    def test_linked_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "other").mkdir()
            try:
                (root / "build").symlink_to(root / "other", target_is_directory=True)
            except OSError:
                self.skipTest("directory links unavailable")
            with self.assertRaises(ValueError):
                Project(root).save("block", {"Shapes.json": b"{}"})
            self.assertFalse((root / "other/block").exists())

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

    def test_recipes_are_bounded_and_stay_inside(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder).resolve()
            root = base / "project"
            for name in (
                "z.stud",
                "b/two.json",
                "a/one.stud",
                "a/deep/three.stud",
                "a/notes.txt",
                "build/block/Shapes.json",
                "a/build/skipped.json",
                ".cache/hidden.json",
                "../outside/secret.json",
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            expected = ["z.stud", "a/one.stud", "b/two.json", "a/deep/three.stud"]
            project = Project(root)
            self.assertEqual(list(project.recipes()), expected)
            for name in expected:
                self.assertTrue(project.source(name).is_file())
            with patch("studkit.server.MAX_FOLDERS", 2):
                self.assertEqual(list(project.recipes()), expected[:2])
            try:
                (root / "linked").symlink_to(base / "outside", target_is_directory=True)
                (root / "loop").symlink_to(root, target_is_directory=True)
                (root / "link.json").symlink_to(base / "outside/secret.json")
            except OSError:
                self.skipTest("links unavailable")
            self.assertEqual(list(project.recipes()), expected)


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
                self.assertIn("nested/part.stud", str(result.content))
                self.assertNotIn("extra99", str(result.content))
                models = await client.call_tool("catalog", {})
                self.assertIn("\nhall: ", models.content[0].text)
                hall = await client.call_tool("catalog", {"model": "hall"})
                self.assertIn("bays=3", hall.content[0].text)
                wrong = await client.call_tool("catalog", {"model": "hal"})
                self.assertTrue(wrong.isError)
                self.assertIn("did you mean 'hall'?", wrong.content[0].text)
                args = {"recipe": "item.json"}
                ok = await client.call_tool("validate", args)
                self.assertIn("triangles", ok.content[0].text)
                self.assertFalse((root / "build").exists())
                denied = await client.call_tool("validate", {"recipe": "../item.json"})
                self.assertTrue(denied.isError)
                files = await client.call_tool("export_native", args)
                self.assertFalse(files.isError)
                self.assertEqual(files.content[0].text, "build/block/block.glb")
                info = await client.call_tool("inspect_model", args)
                self.assertIn("bounds", info.content[0].text)
                html = await client.call_tool("preview_model", args)
                self.assertFalse(html.isError)
                self.assertTrue((root / "build/block/block.html").is_file())
                missing = await client.call_tool(
                    "preview_model", dict(args, view="iso")
                )
                self.assertTrue(missing.isError)
                self.assertEqual(
                    (root / "build/block/block.glb").read_bytes()[:4], b"glTF"
                )
                scene = {"name": "Room", "parts": [{"model": "table"}]}
                boxes = {"Collisions.json", "Room.studio.luau"}
                for extra in ({"collisions": "automatic"}, {}):
                    (root / "item.json").write_text(json.dumps({**scene, **extra}))
                    files = await client.call_tool("export_native", args)
                    self.assertFalse(files.isError)
                    saved = {path.name for path in (root / "build/Room").iterdir()}
                    self.assertEqual(saved & boxes, boxes if extra else set())

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "item.json").write_text('{"model":"block"}')
            (root / "nested/many").mkdir(parents=True)
            (root / "nested/part.stud").write_text("block")
            for i in range(100):
                (root / f"nested/many/extra{i:02}.stud").touch()
            asyncio.run(connect(root))
