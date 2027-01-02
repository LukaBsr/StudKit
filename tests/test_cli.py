"""The command line contract of docs/cli.md."""

import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from studkit.__main__ import _parser, main
from studkit.glb import mesh_summary
from studkit.pipeline import sources

GUIDE = Path("docs/cli.md")
# Options and modes that every 1.x version keeps. Add new ones, never remove one.
OPTIONS = {
    *("--help", "--mode", "--out", "--variant", "--pack", "--trim-hidden"),
    *("--no-open", "--models", "--blender", "--rust-worker"),
}
MODES = {"check", "native", "preview", "render", "export", "all"}
HALL = "hall low\nname Hall\n"
BOXES = "building Yard {\n  collisions automatic\n  bench\n}\n"
PLAIN = "building Yard {\n  bench\n}\n"
FAMILY = "building Gate {\n  arch\n}\nvariant Low extends Gate {\n  detail low\n}\n"
PACK = (
    "def cube(b, detail):\n"
    "    b.box('slate', (0, 1, 0), (2, 2, 2))\n"
    "MODELS = {'cube': cube}\n"
)


def options():
    return {o: a for a in _parser()._actions for o in a.option_strings if o != "-h"}


class CommandCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "out"

    def write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def studkit(self, *arguments):
        """Run the command in this process. Return its code and both outputs."""
        out, err, code = io.StringIO(), io.StringIO(), 0
        arguments = [*map(str, arguments)]
        if "--models" not in arguments:
            arguments += ["--out", str(self.out)]
        with (
            patch("sys.argv", ["studkit", *arguments]),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            try:
                main()
            except SystemExit as stop:
                code = stop.code or 0
        return code, out.getvalue(), err.getvalue()

    def succeeds(self, *arguments):
        code, out, err = self.studkit(*arguments)
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.strip())
        return out

    def refused(self, *arguments):
        before = self.files()
        code, _, err = self.studkit(*arguments)
        self.assertEqual(code, 2, arguments)
        self.assertIn("error: ", err)
        self.assertEqual(self.files(), before, "a refusal changed files")
        return err

    def files(self):
        return {
            path.relative_to(self.out).as_posix(): path.read_bytes()
            for path in self.out.rglob("*")
            if path.is_file()
        }


class GuideTests(unittest.TestCase):
    def test_options_and_modes_stay(self):
        self.assertLessEqual(OPTIONS, set(options()))
        self.assertLessEqual(MODES, set(options()["--mode"].choices))
        self.assertEqual(options()["--mode"].default, "check")
        self.assertEqual(options()["--out"].default, Path("build"))

    def test_guide_lists_every_option_and_mode(self):
        text = GUIDE.read_text(encoding="utf-8")
        table = text[text.index("## Options") : text.index("## Files")]
        self.assertEqual(
            set(re.findall(r"^\| `(--[a-z-]+)", table, re.M)), {*options()}
        )
        files = text[text.index("## Files") : text.index("## Exit codes")]
        rows = " ".join(re.findall(r"^\| (`.*?) \|", files, re.M))
        listed = set(re.findall(r"`([a-z]+)`", rows))
        self.assertEqual(listed, set(options()["--mode"].choices))

    def test_new_options_join_the_contract(self):
        self.assertEqual(set(options()), OPTIONS)
        self.assertEqual(set(options()["--mode"].choices), MODES)


class FileTests(CommandCase):
    def test_check_writes_nothing(self):
        for text in (HALL, BOXES):
            self.succeeds(self.write("recipe.stud", text))
        self.assertFalse(self.out.exists())

    def test_native(self):
        base = {"Hall/Hall.glb", "Hall/Shapes.json", "Hall/Palette.png"}
        recipe = self.write("recipe.stud", HALL)
        self.succeeds(recipe, "--mode", "native")
        self.assertEqual(set(self.files()), base)
        full = self.files()
        self.succeeds(recipe, "--mode", "native", "--trim-hidden")
        trimmed = self.files()
        self.assertEqual(set(trimmed), base)
        count = [
            mesh_summary(found["Hall/Hall.glb"])["triangles"]
            for found in (trimmed, full)
        ]
        self.assertLess(*count)
        for name in base - {"Hall/Hall.glb"}:
            self.assertEqual(trimmed[name], full[name])

    def test_name_falls_back_to_the_model(self):
        self.succeeds(self.write("other.stud", "bench\n"), "--mode", "native")
        self.assertIn("bench/bench.glb", self.files())

    def test_collision_files_follow_the_recipe(self):
        base = {"Yard/Yard.glb", "Yard/Shapes.json", "Yard/Palette.png"}
        extra = {"Yard/Collisions.json", "Yard/Yard.studio.luau"}
        self.succeeds(self.write("a.stud", BOXES), "--mode", "native")
        self.assertEqual(set(self.files()), base | extra)
        (self.out / "Yard/notes.txt").write_text("mine", encoding="utf-8")
        plain = self.write("b.stud", PLAIN)
        for mode in (["check"], ["preview", "--no-open"]):
            self.succeeds(plain, "--mode", *mode)
            self.assertLessEqual(extra, set(self.files()), mode)
        self.succeeds(plain, "--mode", "native")
        kept = {"Yard/notes.txt", "Yard/Yard.html"}
        self.assertEqual(set(self.files()), base | kept)

    def test_preview(self):
        recipe = self.write("recipe.stud", HALL)
        for extra in ([], ["--trim-hidden"]):
            self.succeeds(recipe, "--mode", "preview", "--no-open", *extra)
            self.assertEqual(set(self.files()), {"Hall/Hall.html"})
        self.succeeds(recipe, "--mode", "native")
        glb = self.root / "Renamed.glb"
        glb.write_bytes(self.files()["Hall/Hall.glb"])
        self.succeeds(glb, "--mode", "preview", "--no-open")
        self.assertIn("Renamed/Renamed.html", self.files())

    def test_browser(self):
        recipe = self.write("recipe.stud", HALL)
        for extra, count in ([], 1), (["--no-open"], 0):
            with patch("webbrowser.open") as opened:
                self.succeeds(recipe, "--mode", "preview", *extra)
            self.assertEqual(opened.call_count, count)

    def test_variant(self):
        for source in ("family.stud", "family.json"):
            recipe = self.write("family.stud", FAMILY)
            if source.endswith("json"):
                from studkit.pipeline import load_recipe

                text = json.dumps(load_recipe(Path(recipe)))
                recipe = self.write(source, text)
            self.succeeds(recipe, "--mode", "native")
            self.succeeds(recipe, "--mode", "native", "--variant", "Low")
            self.succeeds(recipe, "--variant", "Gate")
            found = self.files()
            self.assertEqual({name.split("/")[0] for name in found}, {"Gate", "Low"})
            self.assertIn("Low/Low.glb", found)
            self.assertNotEqual(found["Low/Shapes.json"], found["Gate/Shapes.json"])
            self.refused(recipe, "--mode", "native", "--variant", "Tall")

    def test_pack(self):
        pack = self.write("pack.py", PACK)
        recipe = self.write("cube.stud", "cube\n")
        self.succeeds(recipe, "--pack", pack)
        self.succeeds(recipe, "--pack", pack, "--mode", "native")
        self.assertIn("cube/cube.glb", self.files())
        self.refused(recipe, "--mode", "native")


class ModelsTests(CommandCase):
    def test_listing(self):
        listing = self.succeeds("--models")
        for model in sources()[0]:
            self.assertRegex(listing, rf"\b{model}\b")
        self.assertIn("bays", self.succeeds("--models", "hall"))
        pack = self.write("pack.py", PACK)
        self.assertRegex(self.succeeds("--models", "--pack", pack), r"\bcube\b")
        self.succeeds("--models", "cube", "--pack", pack)

    def test_refusals(self):
        recipe = self.write("recipe.stud", HALL)
        self.refused("--models", "cube")
        self.refused(recipe, "--models")
        self.refused("--models", "--pack", self.root / "missing.py")


class ExitTests(CommandCase):
    def test_refused_requests_change_nothing(self):
        good = self.write("recipe.stud", HALL)
        self.succeeds(good, "--mode", "native")
        (self.root / "folder.stud").mkdir()
        (self.root / "bytes.stud").write_bytes(b"\xff\xfe\x00")
        empty = self.write("empty.py", "X = 1\n")
        recipes = (
            self.root / "missing.stud",
            self.root / "folder.stud",
            self.root / "bytes.stud",
            self.write("empty.stud", ""),
            self.write("broken.json", "{"),
            self.write("deep.json", "[" * 100_000),
            self.write("model.stud", "hal\nname Hall\n"),
            self.write("value.stud", "hall bays=4\nname Hall\n"),
            self.write("budget.stud", "hall\nname Hall\nbudget 10\n"),
        )
        for recipe in recipes:
            for mode in MODES - {"render", "export", "all"}:
                with self.subTest(recipe=Path(recipe).name, mode=mode):
                    extra = ["--no-open"] if mode == "preview" else []
                    self.refused(recipe, "--mode", mode, *extra)
        for arguments in (
            (),
            (good, "--nope"),
            (good, "--mode", "nope"),
            (good, "--trim-hidden"),
            (good, "--no-open"),
            (good, "--mode", "native", "--no-open"),
            (good, "--variant", "Low"),
            (good, "--pack", self.root / "missing.py"),
            (good, "--pack", empty),
            (good, "--rust-worker", "missing"),
        ):
            with self.subTest(arguments=arguments):
                self.refused(*arguments)

    def test_output_that_cannot_be_written(self):
        recipe = self.write("recipe.stud", HALL)
        self.out.write_text("a file, not a folder", encoding="utf-8")
        for mode in (["native"], ["preview", "--no-open"]):
            code, _, err = self.studkit(recipe, "--mode", *mode)
            self.assertEqual(code, 2)
            self.assertIn("error: ", err)
        self.assertEqual(self.out.read_text(encoding="utf-8"), "a file, not a folder")

    def test_process_codes(self):
        """Check the three codes that a shell sees."""
        good = self.write("recipe.stud", HALL)
        cube = self.write("cube.stud", "cube\n")
        crash = self.write("crash.py", PACK.replace("b.box", "1 / 0; b.box"))
        broken = self.write("syntax.py", "def")
        for arguments, code in (
            ([good], 0),
            (["--models"], 0),
            (["--help"], 0),
            ([self.root / "missing.stud"], 2),
            ([cube, "--pack", crash], 1),
            ([cube, "--pack", broken], 1),
            ([good, "--mode", "render", "--blender", sys.executable], 1),
        ):
            command = [sys.executable, "-m", "studkit", *map(str, arguments)]
            if "--models" not in arguments:
                command += ["--out", str(self.out)]
            done = subprocess.run(command, capture_output=True, text=True, timeout=60)
            with self.subTest(arguments=arguments):
                self.assertEqual(done.returncode, code, done.stderr)
                self.assertEqual(bool(done.stderr), code != 0)


if __name__ == "__main__":
    unittest.main()
