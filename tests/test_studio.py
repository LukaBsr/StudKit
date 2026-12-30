import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from studkit import studio
from studkit.__main__ import build, load_recipe
from studkit.glb import mesh_summary
from studkit.native import artifacts, model_glb
from studkit.studio import studio_script

LUAU = os.getenv("STUDKIT_TEST_LUAU") or shutil.which("luau")
WAYFARER = Path("examples/inns/wayfarer.stud")
IDENTITY = (1, 0, 0, 0, 1, 0, 0, 0, 1)
# Studio 0.751 turns the vertices of a GLB and leaves the CFrame alone.
HALF_TURN = (-1, 0, 0, 0, 1, 0, 0, 0, -1)


def small(**changes):
    """An L-shaped layout whose layers fit only one orientation."""
    points = [(-2, 0, -3), (4, 0, -3), (4, 5, 1), (9, 9, 9)]
    glow = [(1, 1, 0), (2, 1, 0), (2, 3, 1)]
    data = dict(
        name="Small",
        groups=[
            (points, [(0, 1, 2)], ["slate"]),
            (glow, [(0, 1, 2)], ["amber"]),
        ],
        collisions=[dict(name="wall", center=(1, 2.5, -1), size=(6, 5, 4))],
    )
    return {**data, **changes}


class ScriptTests(unittest.TestCase):
    def test_embedded_data(self):
        script = studio_script(small())
        self.assertIn('name="Small"', script)
        # The unused fourth point must not enlarge the bounds.
        self.assertIn("layers={Stone={-2,0,-3,4,5,1},Glow={1,1,0,2,3,1}}", script)
        self.assertIn('{"wall",1,2.5,-1,6,5,4}', script)
        self.assertNotIn("@@DATA@@", script)
        self.assertEqual(script, studio_script(small()))

    def test_glow_colors(self):
        def rows(*parts):
            spec = dict(name="G", collisions="automatic", parts=list(parts))
            script = studio_script(build({**spec, "require": {"triangles": 40000}}))
            return re.search(r"glow=(.*),\n", script)[1]

        lamp = dict(model="streetlamp")
        violet = dict(model="streetlamp", params={"pane": "violet"})
        self.assertEqual(rows(dict(model="stairs")), "{}")
        self.assertEqual(rows(lamp, dict(model="stairs")), '{{"",255,203,98}}')
        mixed = rows(lamp, violet)
        self.assertIn('{"StreetlampMesh1",255,203,98}', mixed)
        self.assertIn('{"StreetlampMesh2",183,121,255}', mixed)
        self.assertIn('{"Streetlamp\\0952",183,121,255}', mixed)
        hall = rows(dict(model="hall"), lamp)
        for name in ("HallMesh1", "Hall\\0951"):
            self.assertIn(f'{{"{name}Amber",255,203,98}}', hall)
            self.assertIn(f'{{"{name}Violet",183,121,255}}', hall)

    def test_empty_layer(self):
        stone = small()["groups"][0]
        script = studio_script(small(groups=[stone, ([], [], [])]))
        self.assertIn("layers={Stone={-2,0,-3,4,5,1}}", script)

    def test_strings_cannot_escape(self):
        hostile = 'a"]]\n\\" .. error() --[[ é @@DATA@@'
        box = dict(name=hostile, center=(0, 0, 0), size=(1, 1, 1))
        script = studio_script(small(name=hostile, collisions=[box]))
        literals = re.findall(r'"((?:[A-Za-z0-9]|\\[0-9]{3})+)"', script)
        decoded = [
            re.sub(
                rb"\\([0-9]{3})",
                lambda m: bytes([int(m[1])]),
                text.encode(),
            ).decode()
            for text in literals
        ]
        self.assertEqual(decoded.count(hostile), 2)
        self.assertNotIn("error() --", script)

    def test_rejections(self):
        box = small()["collisions"][0]
        bad = [
            dict(collisions=[]),
            dict(groups=[([], [], []), ([], [], [])]),
            dict(name=""),
            dict(collisions=[{**box, "name": 3}]),
            dict(collisions=[{**box, "size": (1, 0, 1)}]),
            dict(collisions=[{**box, "size": (1, math.nan, 1)}]),
            dict(collisions=[{**box, "size": (1, 1)}]),
            dict(collisions=[{**box, "center": (math.inf, 0, 0)}]),
            dict(collisions=[{**box, "center": (True, 0, 0)}]),
            dict(collisions=[{**box, "center": ("1", 0, 0)}]),
        ]
        for changes in bad:
            with self.subTest(changes), self.assertRaises(ValueError):
                studio_script(small(**changes))
        data = small()
        del data["collisions"]
        with self.assertRaises(ValueError):
            studio_script(data)

    def test_template_allows_a_single_line(self):
        template = Path(studio.__file__).with_name("attach.luau")
        text = template.read_text(encoding="utf-8")
        self.assertEqual(text.count('"@@DATA@@"'), 1)
        self.assertIsNone(re.search(r"--(?!\[\[)", text))

    def test_command(self):
        with tempfile.TemporaryDirectory() as out:
            args = ["studio", str(WAYFARER), "--out", out]
            with patch("sys.argv", args), redirect_stdout(io.StringIO()):
                studio.main()
            written = Path(out) / "Wayfarer" / "Wayfarer.studio.luau"
            expected = studio_script(build(load_recipe(WAYFARER)))
            self.assertEqual(written.read_bytes(), expected.encode("utf-8"))
            args[1] = "examples/arch.json"
            with patch("sys.argv", args), redirect_stderr(io.StringIO()) as error:
                with self.assertRaises(SystemExit):
                    studio.main()
            self.assertIn("collisions automatic", error.getvalue())


def rotation(axis, degrees):
    """Row-major matrix for a turn around any axis."""
    norm = math.hypot(*axis)
    x, y, z = (value / norm for value in axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    t = 1 - c
    return (
        *(t * x * x + c, t * x * y - s * z, t * x * z + s * y),
        *(t * x * y + s * z, t * y * y + c, t * y * z - s * x),
        *(t * x * z - s * y, t * y * z + s * x, t * z * z + c),
    )


def turned(m, point):
    return [sum(m[row * 3 + k] * point[k] for k in range(3)) for row in range(3)]


def glb_meshes(content):
    """Return (name, minimum, maximum, instance node) for each mesh node of a scene."""
    length = struct.unpack_from("<I", content, 12)[0]
    asset = json.loads(content[20 : 20 + length])
    result = []
    for root in asset["scenes"][0]["nodes"]:
        instance = asset["nodes"][root]
        for child in instance["children"]:
            node = asset["nodes"][child]
            (primitive,) = asset["meshes"][node["mesh"]]["primitives"]
            accessor = asset["accessors"][primitive["attributes"]["POSITION"]]
            result.append((node["name"], accessor["min"], accessor["max"], instance))
    return result


def layer_meshes(data):
    return [
        (data["name"] + suffix, *bounds(points, faces))
        for suffix, (points, faces, _) in zip(("Stone", "Glow"), data["groups"])
        if faces
    ]


def bounds(points, faces):
    used = [points[index] for face in faces for index in face]
    return [[fn(p[axis] for p in used) for axis in range(3)] for fn in (min, max)]


def imported(meshes, frame=IDENTITY, position=(0, 0, 0), scale=1, baked=HALF_TURN):
    """Place meshes like Studio. The baked turn does not show in the CFrame."""
    rows = []
    for name, low, high, *instance in meshes:
        center = [(a + b) / 2 for a, b in zip(low, high)]
        size = [b - a for a, b in zip(low, high)]
        axes, group = frame, ""
        for node in instance:
            _, y, _, w = node.get("rotation", (0, 0, 0, 1))
            local = rotation((0, 1, 0), math.degrees(2 * math.atan2(y, w)))
            factor = node.get("scale", [1])[0]
            offset = node.get("translation", (0, 0, 0))
            center = [a * factor + b for a, b in zip(turned(local, center), offset)]
            size = [value * factor for value in size]
            columns = [turned(frame, local[axis::3]) for axis in range(3)]
            axes = [value for row in zip(*columns) for value in row]
            group = f",group={json.dumps(node['name'])}"
        center = turned(baked, [value * scale for value in center])
        size = [abs(value * scale) for value in turned(baked, size)]
        world = [a + b for a, b in zip(turned(frame, center), position)]
        values = ",".join(repr(value) for value in (*size, *world, *axes))
        rows.append(f"{{{json.dumps(name)},{values}{group}}}")
    return "{" + ",".join(rows) + "}"


@unittest.skipUnless(LUAU, "set STUDKIT_TEST_LUAU to a luau executable")
class LuauTests(unittest.TestCase):
    def run_script(self, script, meshes, before="", after="", runs=1, name="Import"):
        mock = Path(__file__).with_name("studio_mock.luau")
        source = "\n".join(
            (
                mock.read_text(encoding="utf-8"),
                f"local ROOT = import({json.dumps(name)}, {meshes})",
                before,
                *([f"do\n{script}\nend"] * runs),
                after,
                "dump(ROOT)",
            )
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.luau"
            path.write_text(source, encoding="utf-8")
            result = subprocess.run(
                [LUAU, str(path)], capture_output=True, encoding="utf-8", timeout=30
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = [line.split("\t") for line in result.stdout.splitlines()]
        boxes = [line for line in lines if line[0] == "box"]
        visuals = [line for line in lines if line[0] == "mesh"]
        messages = [line for line in lines if line[0] not in ("box", "mesh", "truss")]
        self.trusses = [line for line in lines if line[0] == "truss"]
        return boxes, visuals, messages

    def check(
        self,
        data,
        boxes,
        frame=IDENTITY,
        position=(0, 0, 0),
        scale=1,
        baked=HALF_TURN,
    ):
        self.assertEqual(len(boxes), len(data["collisions"]))
        columns = [turned(frame, baked[axis::3]) for axis in range(3)]
        frame = [value for row in zip(*columns) for value in row]
        for line, box in zip(boxes, data["collisions"]):
            self.assertEqual(line[1:3], [box["name"], "Collisions"])
            values = list(map(float, line[3].split()))
            center = turned(frame, [value * scale for value in box["center"]])
            expected = (
                *(value * scale for value in box["size"]),
                *(a + b for a, b in zip(center, position)),
                *frame,
            )
            for value, target in zip(values, expected, strict=True):
                self.assertAlmostEqual(value, target, places=3)
            self.assertEqual(line[4:6], ["true", "true"])
            self.assertEqual(line[8], "1")

    def refused(self, script, meshes, text, **options):
        boxes, visuals, messages = self.run_script(script, meshes, **options)
        self.assertEqual(boxes, [])
        self.assertTrue(all(line[4] == "nil" for line in visuals))
        self.assertEqual(len(messages), 1, messages)
        self.assertEqual(messages[0][0], "warn")
        self.assertIn(text, messages[0][1])

    def test_native_import(self):
        data = build(load_recipe(WAYFARER))
        files = artifacts(data)
        meshes = glb_meshes(files["Wayfarer.glb"])
        self.assertEqual(len({name for name, *_ in meshes}), 22)
        script = files["Wayfarer.studio.luau"].decode("utf-8")
        self.assertEqual(script, studio_script(data))
        for frame, position, scale in (
            (IDENTITY, (0, 0, 0), 1),
            (IDENTITY, (120, -7.5, 33), 1),
            (rotation((0, 1, 0), 180), (4, 0, 8), 1),
            (rotation((1, 2, -0.5), 37), (-80, 12, 5), 0.28),
            (rotation((0, 1, 0), 90), (0, 3, 0), 3.571),
        ):
            with self.subTest(position=position, scale=scale):
                boxes, visuals, messages = self.run_script(
                    script, imported(meshes, frame, position, scale)
                )
                self.check(data, boxes, frame, position, scale)
                warnings = [m[1] for m in messages if m[0] == "warn"]
                self.assertEqual(len(warnings), int(scale != 1), warnings)
                for line in visuals:
                    self.assertEqual(line[4:8], ["true", "false", "false", "false"])
                    glow = "Neon" if line[1].endswith("Glow") else "Plastic"
                    self.assertEqual(line[9], "Material." + glow)

    def test_trimmed_import(self):
        """Hidden glow keeps its mesh and bounds, so the script stays the same."""
        with tempfile.TemporaryDirectory() as folder:
            pack = Path(folder) / "pack.py"
            pack.write_text(
                "def niche(b, detail):\n"
                "    b.box('slate', (0, 2, 0), (6, 4, 5))\n"
                "    b.lathe('amber', (1, 1, -1), [(0, 0.5), (2, 1)], 16)\n"
                "MODELS = {'niche': niche}\n",
                encoding="utf-8",
            )
            parts = [
                {"model": "niche", "rotate": 90},
                {"model": "bed", "at": [9, 0, 0]},
            ]
            room = build(dict(name="Room", parts=parts), pack)
        room["collisions"] = small()["collisions"]
        for data in (room, build(load_recipe(WAYFARER))):
            files = artifacts(data, trim_hidden=True)
            glb = files[data["name"] + ".glb"]
            self.assertLess(mesh_summary(glb)["triangles"], data["triangles"])
            meshes = glb_meshes(glb)
            self.assertEqual(meshes, glb_meshes(model_glb(data)))
            script = files[data["name"] + ".studio.luau"].decode("utf-8")
            self.assertEqual(script, studio_script(data))
            frame = rotation((1, 2, -0.5), 37)
            boxes, _, messages = self.run_script(
                script, imported(meshes, frame, (3, 4, 5))
            )
            self.check(data, boxes, frame, (3, 4, 5))
            self.assertNotIn("warn", [m[0] for m in messages])

    def test_scene_that_starts_with_a_turned_mesh(self):
        table = {"model": "table", "params": {"accent": "gold"}}
        scenes = [
            [dict(table, at=[6, 0, 1], rotate=90), dict(model="bed", at=[0, 1, -9])],
            [dict(table, rotate=90, repeat=3, step=[5, 0, 0]), dict(table, rotate=90)],
            [dict(table, mirror="x", at=[9, 0, 2], rotate=270, scale=1.5)],
        ]
        for parts in scenes:
            data = build(dict(name="Room", collisions="automatic", parts=parts))
            files = artifacts(data)
            meshes = glb_meshes(files["Room.glb"])
            script = files["Room.studio.luau"].decode("utf-8")
            for frame in (IDENTITY, rotation((1, 2, -0.5), 37)):
                boxes, _, messages = self.run_script(
                    script, imported(meshes, frame, (3, 4, 5))
                )
                self.check(data, boxes, frame, (3, 4, 5))
                self.assertNotIn("import turned", str(messages))

    def test_split_meshes(self):
        data = small()
        (stone, low, high), glow = layer_meshes(data)
        meshes = [
            ("Small_1Stone", low, [1, 5, 1]),
            ("Small_2Stone", [1, 0, -3], high),
            glow,
        ]
        boxes, _, messages = self.run_script(studio_script(data), imported(meshes))
        self.check(data, boxes)
        self.assertEqual(len(messages), 3)
        self.assertIn("attached 1 box(es) to Import", messages[-1][0])

    def test_rerun_replaces_boxes_in_one_step_each(self):
        data = small()
        boxes, _, messages = self.run_script(
            studio_script(data), imported(layer_meshes(data)), runs=3
        )
        self.check(data, boxes)
        self.assertEqual(
            [m for m in messages if m[0] in ("begin", "finish")],
            [["begin", "StudKitCollisions"], ["finish", "Commit"]] * 3,
        )

    def test_single_line_script(self):
        data = small()
        boxes, _, _ = self.run_script(
            studio_script(data).replace("\n", " "), imported(layer_meshes(data))
        )
        self.check(data, boxes)

    def test_baked_turn(self):
        data = small()
        for axis, degrees, warnings in (
            ((0, 1, 0), 0, 0),
            ((0, 1, 0), 90, 1),
            ((0, 1, 0), 180, 0),
            ((0, 1, 0), 270, 1),
            ((1, 0, 0), 180, 1),
            ((0, 0, 1), 90, 1),
        ):
            with self.subTest(axis=axis, degrees=degrees):
                turn = tuple(round(v) for v in rotation(axis, degrees))
                meshes = imported(layer_meshes(data), baked=turn, position=(1, 2, 3))
                boxes, _, messages = self.run_script(studio_script(data), meshes)
                self.check(data, boxes, position=(1, 2, 3), baked=turn)
                found = [m[1] for m in messages if m[0] == "warn"]
                self.assertEqual(len(found), warnings, found)
                self.assertEqual("import turned" in str(found), bool(warnings))

    def test_ambiguous_turn(self):
        stone = ([(-2, 0, -2), (2, 0, -2), (2, 5, 2)], [(0, 1, 2)], ["slate"])
        data = small(groups=[stone, ([], [], [])])
        meshes = imported(layer_meshes(data))
        script = studio_script(data)
        boxes, _, messages = self.run_script(script, meshes)
        self.check(data, boxes)
        self.assertIn("another orientation", messages[-1][1])
        self.assertNotIn("import turned", str(messages))

        quarter = tuple(round(v) for v in rotation((0, 1, 0), 90))
        forced = script.replace("local YAW = nil", "local YAW = 90")
        boxes, _, messages = self.run_script(forced, meshes)
        self.check(data, boxes, baked=quarter)
        self.assertNotIn("warn", [m[0] for m in messages])
        self.refused(
            script.replace("local YAW = nil", "local YAW = 45"), meshes, "YAW must"
        )

        tipped = imported(
            layer_meshes(data),
            baked=tuple(round(v) for v in rotation((1, 0, 0), 90)),
        )
        self.refused(script, tipped, "several orientations")

    def test_symmetric_stairs_keep_their_direction(self):
        """Both ends of the stairs share their bounds, but the boxes climb one way."""
        parts = [{"model": "stairs"}]
        data = build(dict(name="Steps", collisions="automatic", parts=parts))
        files = artifacts(data)
        meshes = glb_meshes(files["Steps.glb"])
        script = files["Steps.studio.luau"].decode("utf-8")
        for frame in (IDENTITY, rotation((1, 2, -0.5), 37)):
            boxes, _, messages = self.run_script(
                script, imported(meshes, frame, (3, 4, 5))
            )
            self.check(data, boxes, frame, (3, 4, 5))
            self.assertIn("another orientation", messages[-1][1])

    def house(self, **part):
        part = dict(model="adobe", params=dict(storeys=3, width=20), **part)
        spec = dict(name="House", collisions="automatic", parts=[part])
        data = build({**spec, "require": {"triangles": 40000}})
        files = artifacts(data)
        script = files["House.studio.luau"].decode("utf-8")
        return data, script, glb_meshes(files["House.glb"])

    def check_trusses(self, data, frame, position, scale):
        self.assertEqual(len(self.trusses), len(data["ladders"]))
        columns = [turned(frame, HALF_TURN[axis::3]) for axis in range(3)]
        axes = [value for row in zip(*columns) for value in row]
        inverse = [value for axis in range(3) for value in axes[axis::3]]
        for line, ladder in zip(self.trusses, data["ladders"]):
            self.assertEqual(line[1:3], ["ladder", "Collisions"])
            self.assertEqual(line[4:6], ["true", "true"])
            self.assertEqual(line[8], "1")
            values = list(map(float, line[3].split()))
            width, length, depth = values[:3]
            for value, target in zip(values[6:], axes, strict=True):
                self.assertAlmostEqual(value, target, places=3)
            # Compare in the axes of the model, at the size it has in Studio.
            center = turned(inverse, [a - b for a, b in zip(values[3:6], position)])
            foot, head = (
                [value * scale for value in ladder[key]] for key in ("foot", "head")
            )
            self.assertEqual((width, depth), (2, 2))
            self.assertAlmostEqual(center[1] + length / 2, head[1], places=3)
            sunk = foot[1] - (center[1] - length / 2)
            self.assertGreater(sunk, -0.051)
            self.assertLess(sunk, 2)
            out = [foot[0] - head[0], foot[2] - head[2]]
            run = math.hypot(*out)
            offset = [center[0] - head[0], center[2] - head[2]]
            along = (offset[0] * out[0] + offset[1] * out[1]) / run
            across = (offset[0] * out[1] - offset[1] * out[0]) / run
            self.assertAlmostEqual(across, 0, places=3)
            # It touches the wall at the top and stays out of the room behind.
            self.assertLessEqual(along - 1, 1e-3)
            self.assertGreaterEqual(along - 1, run - ladder["depth"] * scale - 1e-3)
            if 1.3 <= run <= 2:
                self.assertAlmostEqual(along + 1, run, places=3)

    def test_ladders(self):
        for part in (
            {},
            dict(at=[30, 0, 5], rotate=90),
            dict(at=[30, 0, 5], rotate=180),
            dict(at=[30, 0, 5], mirror="x"),
            dict(at=[0, 0, 40], mirror="z", rotate=-90),
            dict(repeat=2, step=[40, 0, 0], scale=1.5),
        ):
            data, script, meshes = self.house(**part)
            count = 2 if part.keys() & {"mirror", "repeat"} else 1
            self.assertEqual(len(data["ladders"]), count)
            for frame, position, scale in (
                (IDENTITY, (0, 0, 0), 1),
                (rotation((0, 1, 0), 37), (12, 3, -40), 1),
                (rotation((0, 1, 0), 37), (12, 3, -40), 1.5),
                (rotation((1, 2, -0.5), 37), (-80, 12, 5), 0.6),
                (IDENTITY, (0, 0, 0), 3.571),
            ):
                with self.subTest(part=part, scale=scale):
                    boxes, _, messages = self.run_script(
                        script, imported(meshes, frame, position, scale), runs=2
                    )
                    self.check(data, boxes, frame, position, scale)
                    self.check_trusses(data, frame, position, scale)
                    text = f"box(es) and {count} ladder(s) to Import"
                    self.assertIn(text, str(messages))
                    recordings = [m for m in messages if m[0] in ("begin", "finish")]
                    self.assertEqual(len(recordings), 4)

    def test_ladder_limits(self):
        data, script, meshes = self.house()
        self.refused(script, imported(meshes, scale=54), "longer than 512")
        self.assertEqual(self.trusses, [])
        boxes, _, messages = self.run_script(
            script, imported(meshes), before='FAIL = "TrussPart.Size"'
        )
        self.assertEqual(boxes + self.trusses, [])
        self.assertIn(["finish", "Cancel"], messages)
        plain = small()
        self.assertIn("ladders={}", studio_script(plain))
        _, _, messages = self.run_script(
            studio_script(plain), imported(layer_meshes(plain))
        )
        self.assertNotIn("ladder", str(messages))

    def lamps(self, *panes):
        """Export one street lamp per pane color. Halls have two glow colors."""
        parts = [
            dict(model="hall", at=[0, 0, 9 * i])
            if pane == "hall"
            else dict(model="streetlamp", params={"pane": pane}, at=[0, 0, 9 * i])
            for i, pane in enumerate(panes)
        ]
        require = {"triangles": 40000}
        spec = dict(name="Lamps", collisions="automatic", parts=parts, require=require)
        data = build(spec)
        files = artifacts(data)
        script = files["Lamps.studio.luau"].decode("utf-8")
        return script, imported(glb_meshes(files["Lamps.glb"]))

    def glow(self, script, meshes, mask, before="", **options):
        before = f'add_surfaces(ROOT, "{mask}")\n{before}'
        boxes, visuals, messages = self.run_script(script, meshes, before, **options)
        glow = [line[9:13] for line in visuals if line[1].endswith("Glow")]
        self.assertTrue(all(line[12] == "false" for line in visuals if "Stone" in line))
        return boxes, glow, str(messages)

    def test_valid_glow_is_left_alone(self):
        for panes, count in ((("amber",), 1), (("amber", "violet"), 2), (("hall",), 2)):
            script, meshes = self.lamps(*panes)
            for mask in ("rbxassetid://123456789", "", "rbxasset://textures/7.png"):
                with self.subTest(panes=panes, mask=mask):
                    _, glow, messages = self.glow(script, meshes, mask)
                    same = ["Material.Neon", "", "gray", "true"]
                    self.assertEqual(glow, [same] * count)
                    self.assertNotIn("emissive", messages)
                    self.assertNotIn("light", messages)
        # A Studio version or an import without that property changes nothing.
        gone = "for _, item in ROOT:GetDescendants() do\nlocal s = item:IsA('MeshPart')"
        gone += " and item:FindFirstChildOfClass('SurfaceAppearance')\n"
        gone += "if s then s.EmissiveMaskContent = nil end\nend"
        _, glow, _ = self.glow(script, meshes, "rbxassetid://7", gone)
        self.assertEqual(glow, [["Material.Neon", "", "gray", "true"]] * 2)

    def test_broken_glow_with_one_color(self):
        amber, violet = "255,203,98", "183,121,255"
        for panes, colors in (
            (("amber", "amber"), [amber, amber]),
            (("amber", "violet"), [amber, violet]),
            (("hall",), [amber, violet]),
        ):
            script, meshes = self.lamps(*panes)
            for mask in ("rbxassetid://5", "rbxassetid://20"):
                for runs in (1, 2):
                    with self.subTest(panes=panes, mask=mask, runs=runs):
                        boxes, glow, messages = self.glow(
                            script, meshes, mask, runs=runs
                        )
                        self.assertEqual(
                            glow, [["Material.Neon", "", c, "false"] for c in colors]
                        )
                        self.assertGreaterEqual(len(boxes), len(panes))
                        self.assertEqual(messages.count("emissive texture of 2"), 1)
                        self.assertNotIn("light", messages)

    def test_broken_glow_without_a_known_color(self):
        """Meshes of an older export have no color of their own in the name."""
        script, meshes = self.lamps("hall", "amber")
        meshes = meshes.replace("AmberGlow", "Glow").replace("VioletGlow", "Glow")
        _, glow, messages = self.glow(script, meshes, "rbxassetid://7")
        self.assertEqual(
            glow,
            [
                ["Material.Neon", "rbxassetid://123456789", "gray", "false"],
                ["Material.Neon", "rbxassetid://123456789", "gray", "false"],
                ["Material.Neon", "", "255,203,98", "false"],
            ],
        )
        self.assertIn("2 glow mesh(es) lost their light", messages)
        self.assertIn("emissive texture of 1", messages)

    def test_glow_material_setting(self):
        script, meshes = self.lamps("amber")
        for setting, material in (
            ("nil", "Material.Plastic"),
            ("Enum.Material.SmoothPlastic", "Material.SmoothPlastic"),
        ):
            changed = script.replace(
                "GLOW_MATERIAL = Enum.Material.Neon", f"GLOW_MATERIAL = {setting}"
            )
            self.assertNotEqual(changed, script)
            _, glow, _ = self.glow(changed, meshes, "rbxassetid://7")
            self.assertEqual(glow, [[material, "", "255,203,98", "false"]])

    def test_failed_repair_is_cancelled(self):
        script, meshes = self.lamps("amber")
        boxes, _, messages = self.glow(
            script,
            meshes,
            "rbxassetid://7",
            'FAIL = "MeshPart.Color"',
            after="FAIL = nil",
        )
        self.assertEqual(boxes, [])
        self.assertIn("'finish', 'Cancel'", messages)
        self.assertNotIn("replaced the broken", messages)

    def test_unknown_names(self):
        data = small()
        meshes = [("Mesh", *corners) for _, *corners in layer_meshes(data)]
        boxes, visuals, messages = self.run_script(
            studio_script(data), imported(meshes), name="WayfarerGlow"
        )
        self.check(data, boxes)
        self.assertEqual({line[9] for line in visuals}, {"Material.Plastic"})
        self.assertIn("no glow material", messages[-1][1])

    def test_extra_mesh_is_left_alone(self):
        data = small()
        meshes = [("Prop", [50, 0, 0], [60, 9, 9]), *layer_meshes(data)]
        boxes, visuals, messages = self.run_script(
            studio_script(data), imported(meshes)
        )
        self.check(data, boxes)
        self.assertEqual(visuals[0][4], "nil")
        self.assertIn("1 other MeshParts", messages[-1][1])

    def test_refusals(self):
        data = small()
        script = studio_script(data)
        stone, glow = layer_meshes(data)
        good = imported([stone, glow])
        stretched = (stone[0], stone[1], [4, 6, 1])
        self.refused(script, imported([stretched, glow]), "do not match")
        shifted = (glow[0], [1, 2, 0], [2, 4, 1])
        self.refused(script, imported([stone, shifted]), "do not match")
        self.refused(script, imported([stone]), "same Glow meshes")
        self.refused(script, "{}", "no MeshPart")
        self.refused(script, good, "exactly one Model", before="select_items()")
        self.refused(
            script,
            good,
            "exactly one Model",
            before='select_items(Instance.new("Workspace"))',
        )
        self.refused(script, good, "stop the playtest", before="RUNNING = true")
        self.refused(script, imported([stone, glow], scale=1000), "size range")
        self.refused(
            script,
            good,
            "already has its own Collisions",
            before='local own = Instance.new("Folder")\n'
            'own.Name = "Collisions"\nown.Parent = ROOT',
        )

    def test_undo_recording(self):
        data = small()
        script, meshes = studio_script(data), imported(layer_meshes(data))
        boxes, _, messages = self.run_script(script, meshes, before="RECORDING = nil")
        self.check(data, boxes)
        self.assertNotIn("finish", [m[0] for m in messages])
        self.assertIn("Command Bar", messages[-1][0])

        boxes, _, messages = self.run_script(
            script, meshes, before='FAIL = "Transparency"', after="FAIL = nil"
        )
        self.assertEqual(boxes, [])
        self.assertIn(["finish", "Cancel"], messages)
        self.assertIn("simulated failure", messages[-1][1])

    def test_hostile_name(self):
        box = dict(name='x"\n]] é', center=(0, 0, 0), size=(1, 1, 1))
        data = small(collisions=[box])
        after = (
            "local box = ROOT:GetChildren()[3]:GetChildren()[1]\n"
            'assert(box.Name == "x\\"\\n]] \\195\\169")\nbox.Name = "checked"'
        )
        boxes, _, _ = self.run_script(
            studio_script(data), imported(layer_meshes(data)), after=after
        )
        self.assertEqual(boxes[0][1], "checked")


if __name__ == "__main__":
    unittest.main()
