import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from studkit import export
from studkit.__main__ import COLORS, build, load_recipe, main
from studkit.export import linear, palette_pixels, palette_uv, rgb
from studkit.native import artifacts, palette_png, triangle_uv

BLOCK = "examples/block.json"
INN = "examples/inns/wayfarer.stud"
BLENDER = os.getenv("BLENDER")
run_process = subprocess.run


def run_cli(*args):
    with (
        patch("sys.argv", ["studkit", *map(str, args)]),
        redirect_stdout(io.StringIO()),
    ):
        main()


def read_png(content):
    """Decode a non-interlaced 8-bit RGB or RGBA file to size and pixel rows."""
    offset, packed = 8, b""
    while offset < len(content):
        (size,) = struct.unpack_from(">I", content, offset)
        kind = content[offset + 4 : offset + 8]
        payload = content[offset + 8 : offset + 8 + size]
        if kind == b"IHDR":
            width, height, depth, color, *_ = struct.unpack(">IIBBBBB", payload)
        elif kind == b"IDAT":
            packed += payload
        offset += size + 12
    assert depth == 8 and color in (2, 6)
    channels = 3 if color == 2 else 4
    raw, stride = zlib.decompress(packed), width * channels
    rows, above = [], bytearray(stride)
    for start in range(0, len(raw), stride + 1):
        kind, row = raw[start], bytearray(raw[start + 1 : start + 1 + stride])
        for i in range(stride):
            left = row[i - channels] if i >= channels else 0
            up = above[i]
            corner = above[i - channels] if i >= channels else 0
            if kind == 4:
                guess = left + up - corner
                near = min((left, up, corner), key=lambda v: abs(guess - v))
            else:
                near = (0, left, up, (left + up) // 2)[kind]
            row[i] = (row[i] + near) & 255
        rows.append(row)
        above = row
    return (width, height), [
        [tuple(row[i : i + 3]) for i in range(0, stride, channels)] for row in rows
    ]


class ExportHelpers(unittest.TestCase):
    def test_colors(self):
        self.assertEqual(rgb("a1b5B6"), [161, 181, 182])
        self.assertEqual(linear("00ff00"), [0, 1, 0])
        self.assertAlmostEqual(linear("808080")[0], 0.2195, places=4)

    def test_palette_matches_native(self):
        for colors in (["ff0080"], list(COLORS.values())):
            with self.subTest(colors=len(colors)):
                size, rows = read_png(palette_png([rgb(c) for c in colors]))
                pixels = palette_pixels(colors)
                self.assertEqual(size, (128, 128))
                self.assertEqual(len(pixels), 128 * 128 * 4)
                self.assertEqual(set(pixels[3::4]), {1})
                # Compare without a diff: listing 49,152 values takes minutes.
                # Blender images start at the bottom, PNG files at the top.
                expected = [v / 255 for row in reversed(rows) for p in row for v in p]
                del pixels[3::4]
                self.assertTrue(pixels == expected, "palette pixels differ")

    def test_uv_matches_native(self):
        for index in range(16):
            for corner, (u, v) in enumerate(triangle_uv(index)):
                actual = palette_uv(index, corner)
                self.assertAlmostEqual(actual[0], u)
                self.assertAlmostEqual(actual[1], 1 - v)


class BlenderCLI(unittest.TestCase):
    """Check the command without Blender."""

    def test_command_and_inputs(self):
        for mode in ("render", "export", "all"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as out:
                with patch("studkit.__main__.subprocess.run") as run:
                    run_cli(
                        INN, "--mode", mode, "--out", out, "--blender", "my blender"
                    )
                folder = (Path(out) / "Wayfarer").resolve()
                script = Path(export.__file__).resolve()
                run.assert_called_once()
                (command,), options = run.call_args
                self.assertEqual(options, {"check": True})
                self.assertEqual(
                    command[:6],
                    [
                        "my blender",
                        "--background",
                        "--factory-startup",
                        "--python-exit-code",
                        "1",
                        "--python",
                    ],
                )
                self.assertEqual(Path(command[6]).resolve(), script)
                self.assertEqual(command[7:], ["--", str(folder / "mesh.json"), mode])
                self.assertEqual(
                    {p.name for p in folder.iterdir()}, {"mesh.json", "Collisions.json"}
                )
                data = json.loads(json.dumps(build(load_recipe(Path(INN)))))
                del data["scene"]  # Blender gets the flat geometry only.
                written = json.loads((folder / "mesh.json").read_bytes())
                self.assertTrue(written == data, "mesh.json differs from the recipe")
                self.assertEqual(
                    json.loads((folder / "Collisions.json").read_bytes()),
                    data["collisions"],
                )

    def test_executable_lookup(self):
        cases = [
            (["--blender", "option"], {"BLENDER": "variable"}, "option"),
            ([], {"BLENDER": "variable"}, "variable"),
            ([], {}, "found"),
        ]
        for args, variables, expected in cases:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as out:
                with (
                    patch.dict(os.environ, variables),
                    patch("studkit.__main__.shutil.which", return_value="found"),
                    patch("studkit.__main__.subprocess.run") as run,
                ):
                    if not variables:
                        os.environ.pop("BLENDER", None)
                    run_cli(BLOCK, "--mode", "export", "--out", out, *args)
                self.assertEqual(run.call_args.args[0][0], expected)
                self.assertEqual(
                    [p.name for p in (Path(out) / "block").iterdir()], ["mesh.json"]
                )

    def test_missing_blender(self):
        errors = io.StringIO()
        with (
            tempfile.TemporaryDirectory() as out,
            patch.dict(os.environ),
            patch("studkit.__main__.shutil.which", return_value=None),
            patch("studkit.__main__.subprocess.run") as run,
            redirect_stderr(errors),
        ):
            os.environ.pop("BLENDER", None)
            with self.assertRaises(SystemExit) as stopped:
                run_cli(BLOCK, "--mode", "render", "--out", out)
            self.assertEqual(list(Path(out).iterdir()), [])
        self.assertEqual(stopped.exception.code, 2)
        self.assertIn("Set BLENDER or --blender", errors.getvalue())
        run.assert_not_called()

    def test_failure_is_reported(self):
        failure = subprocess.CalledProcessError(1, "blender")
        with (
            tempfile.TemporaryDirectory() as out,
            patch("studkit.__main__.subprocess.run", side_effect=failure),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            run_cli(BLOCK, "--mode", "all", "--out", out, "--blender", "blender")


def run_blender(command, check):
    """Run the CLI command in Blender, or the same script with the bpy module."""
    if not BLENDER:
        script = command[command.index("--python") + 1]
        command = [sys.executable, script, *command[command.index("--") :]]
    result = run_process(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    if result.returncode:
        raise AssertionError(result.stdout)


@unittest.skipUnless(
    BLENDER or importlib.util.find_spec("bpy"),
    "set BLENDER or install the bpy module",
)
class BlenderExport(unittest.TestCase):
    def run_mode(self, recipe, mode):
        """Return the recipe data and every written file."""
        with tempfile.TemporaryDirectory() as out:
            with patch("studkit.__main__.subprocess.run", side_effect=run_blender):
                run_cli(
                    recipe, "--mode", mode, "--out", out, "--blender", BLENDER or "bpy"
                )
            (folder,) = Path(out).iterdir()
            files = {p.name: p.read_bytes() for p in folder.iterdir()}
        return json.loads(files.pop("mesh.json")), files

    def check_shapes(self, data, content):
        """Compare with native output. Face order and diagonals may differ."""
        shapes = json.loads(content)
        native = json.loads(artifacts(data)["Shapes.json"])
        name = data["name"]
        self.assertEqual(shapes["colors"], native["colors"])
        self.assertEqual(list(shapes["models"]), [name])
        layers, expected = shapes["models"][name], native["models"][name]
        self.assertEqual(len(layers), 2)
        self.assertEqual(sum(len(f) for _, f in layers), data["triangles"])
        for (points, faces), (native_points, native_faces) in zip(layers, expected):
            self.assertEqual(len(points), len(native_points))
            self.assertEqual(
                Counter(f[3] for f in faces), Counter(f[3] for f in native_faces)
            )
            if not faces:
                continue
            used = {i for f in faces for i in f[:3]}
            self.assertEqual((min(used), max(used)), (1, len(points)))
            self.assertTrue(all(len(set(f[:3])) == 3 for f in faces))
            self.assertTrue(all(1 <= f[3] <= len(shapes["colors"]) for f in faces))
            for axis, native_axis in zip(zip(*points), zip(*native_points)):
                self.assertAlmostEqual(min(axis), min(native_axis), places=3)
                self.assertAlmostEqual(max(axis), max(native_axis), places=3)

    def check_render(self, content):
        size, rows = read_png(content)
        self.assertEqual(size, (1100, 900))
        self.assertGreater(len({p for row in rows[::50] for p in row[::50]}), 20)

    def test_export(self):
        for recipe in (BLOCK, "examples/arcade.stud", INN):
            with self.subTest(recipe=recipe):
                data, files = self.run_mode(recipe, "export")
                name = data["name"]
                expected = {
                    "Shapes.json",
                    "Palette.png",
                    name + ".blend",
                    name + ".fbx",
                }
                if "collisions" in data:
                    expected.add("Collisions.json")
                self.assertEqual(set(files), expected)
                self.check_shapes(data, files["Shapes.json"])
                native = read_png(artifacts(data)["Palette.png"])
                self.assertTrue(
                    read_png(files["Palette.png"]) == native, "palette files differ"
                )
                fbx = files[name + ".fbx"]
                self.assertTrue(fbx.startswith(b"Kaydara FBX Binary"))
                self.assertTrue(files["Palette.png"] in fbx, "palette is not embedded")
                for suffix, (_, faces, _) in zip(("Stone", "Glow"), data["groups"]):
                    self.assertEqual((name + suffix).encode() in fbx, bool(faces))

    def test_glow_only(self):
        recipe = {"name": "Lamp", "model": "solid", "params": {"material": "amber"}}
        with tempfile.TemporaryDirectory() as source:
            path = Path(source) / "lamp.json"
            path.write_text(json.dumps(recipe), encoding="utf-8")
            data, files = self.run_mode(path, "export")
        self.assertEqual([bool(f) for _, f, _ in data["groups"]], [False, True])
        self.check_shapes(data, files["Shapes.json"])
        self.assertTrue(b"LampGlow" in files["Lamp.fbx"])

    def test_render(self):
        data, files = self.run_mode(BLOCK, "render")
        self.assertEqual(set(files), {"Shapes.json", "block.blend", "block.png"})
        self.check_shapes(data, files["Shapes.json"])
        self.check_render(files["block.png"])

    def test_all(self):
        data, files = self.run_mode(BLOCK, "all")
        self.assertEqual(
            set(files),
            {"Shapes.json", "Palette.png", "block.blend", "block.fbx", "block.png"},
        )
        self.check_shapes(data, files["Shapes.json"])
        self.check_render(files["block.png"])


if __name__ == "__main__":
    unittest.main()
