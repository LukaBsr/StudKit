import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from studkit.__main__ import main


class NativeCLI(unittest.TestCase):
    def test_blender_free(self):
        with tempfile.TemporaryDirectory() as out:
            args = [
                "studkit",
                "examples/inns/wayfarer.stud",
                "--out",
                out,
                "--mode",
                "native",
            ]
            with (
                patch("sys.argv", args),
                patch("subprocess.run", side_effect=AssertionError),
                patch("shutil.which", side_effect=AssertionError),
                redirect_stdout(io.StringIO()) as output,
            ):
                main()
            folder = Path(out) / "Wayfarer"
            self.assertEqual(
                {p.name for p in folder.iterdir()},
                {
                    "Wayfarer.glb",
                    "Shapes.json",
                    "Palette.png",
                    "Collisions.json",
                    "Wayfarer.studio.luau",
                },
            )
            lines = output.getvalue().splitlines()
            self.assertEqual(lines[0], "Wayfarer 10748 triangles")
            self.assertEqual(
                lines[2], "15 meshes placed 20 times, largest 6236 triangles"
            )
            self.assertEqual((folder / "Wayfarer.glb").read_bytes()[:4], b"glTF")
            self.assertEqual(
                len(json.loads((folder / "Collisions.json").read_bytes())), 59
            )

    def test_export_without_collisions_removes_the_earlier_boxes(self):
        scene = dict(name="Room", detail="low", parts=[dict(model="table")])
        boxed = {**scene, "collisions": "automatic"}
        extra = {"Collisions.json", "Room.studio.luau"}
        with tempfile.TemporaryDirectory() as out:
            recipe, folder = Path(out) / "room.json", Path(out) / "Room"

            def export(spec, *options):
                recipe.write_text(json.dumps(spec), encoding="utf-8")
                args = ["studkit", str(recipe), "--out", out, *options]
                with (
                    patch("sys.argv", args),
                    patch("subprocess.run"),
                    redirect_stdout(io.StringIO()),
                ):
                    main()
                return {p.name for p in folder.iterdir()}

            native = ("--mode", "native")
            files = export(boxed, *native)
            self.assertLessEqual(extra, files)
            (folder / "notes.txt").write_text("mine", encoding="utf-8")
            (folder / "Other.studio.luau").write_text("mine", encoding="utf-8")
            kept = {"notes.txt", "Other.studio.luau"}
            export(scene, "--mode", "preview", "--no-open")
            export(scene, "--mode", "check")
            self.assertEqual(
                export(scene, *native), files - extra | kept | {"Room.html"}
            )
            self.assertLessEqual(extra, export(boxed, *native))
            blender = ("--mode", "export", "--blender", "blender")
            self.assertIn("Collisions.json", export(boxed, *blender))
            self.assertNotIn("Collisions.json", export(scene, *blender))

    def test_blender_receives_flat_geometry(self):
        with tempfile.TemporaryDirectory() as out:
            args = ["studkit", "examples/cloister.stud", "--out", out]
            args += ["--mode", "export", "--blender", "blender"]
            with (
                patch("sys.argv", args),
                patch("subprocess.run") as run,
                redirect_stdout(io.StringIO()),
            ):
                main()
            run.assert_called_once()
            path = Path(out) / "Cloister" / "mesh.json"
            data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(
            set(data), {"name", "palette", "glow", "groups", "triangles", "report"}
        )
