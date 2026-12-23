import contextlib
import io
import runpy
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

CHECK = runpy.run_path(".github/release_check.py")
CHANGELOG = """# Changelog

## 1.2.0 — Unreleased

- Next thing.

## 1.1.0 — 2026-01-31

- First line.
- Second line.

### Notes

Kept.

## 1.0.1 — Merged

- Old.

## 1.0.0
"""


class VersionTests(unittest.TestCase):
    def test_reads_only_the_requested_table(self):
        text = '[other]\nversion = "9"\n\n[project]\nname = "a"\nversion = "1.1.0"\n'
        self.assertEqual(CHECK["table_version"](text, "project"), "1.1.0")
        with self.assertRaisesRegex(ValueError, r"\[package\]"):
            CHECK["table_version"](text, "package")
        text = '[package]\nname = "a"\n[dependencies]\nversion = "2"\n'
        with self.assertRaisesRegex(ValueError, r"\[package\]"):
            CHECK["table_version"](text, "package")

    def test_tag_must_match(self):
        CHECK["check_tag"]("v1.1.0", "1.1.0")
        for tag in ("1.1.0", "v1.1", "v1.1.0-rc1", "v1.1.00", "v1.2.0"):
            with self.assertRaisesRegex(ValueError, "does not match"):
                CHECK["check_tag"](tag, "1.1.0")
        with self.assertRaisesRegex(ValueError, "final"):
            CHECK["check_tag"]("v1.1.0rc1", "1.1.0rc1")


class ChangelogTests(unittest.TestCase):
    def test_extracts_one_section(self):
        body = CHECK["release_notes"](CHANGELOG, "1.1.0", tagged=True)
        self.assertTrue(body.startswith("- First line."))
        self.assertTrue(body.endswith("Kept."))
        section = CHECK["changelog_section"]
        self.assertEqual(section(CHANGELOG, "1.1.0")[0], "2026-01-31")
        self.assertEqual(section(CHANGELOG, "1.0.1"), ("Merged", "- Old."))

    def test_unreleased_blocks_only_tags(self):
        notes = CHECK["release_notes"]
        self.assertEqual(notes(CHANGELOG, "1.2.0", tagged=False), "- Next thing.")
        with self.assertRaisesRegex(ValueError, "still marked Unreleased"):
            notes(CHANGELOG, "1.2.0", tagged=True)

    def test_missing_empty_and_repeated_sections(self):
        section = CHECK["changelog_section"]
        for version in ("1.0", "1.1", "1.3.0"):
            with self.assertRaisesRegex(ValueError, "Expected one"):
                section(CHANGELOG, version)
        with self.assertRaisesRegex(ValueError, "Expected one"):
            section(CHANGELOG + "- a\n## 1.0.1\n- b\n", "1.0.1")
        with self.assertRaisesRegex(ValueError, "empty"):
            section(CHANGELOG, "1.0.0")


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.package = ["studkit/__init__.py", "studkit/view_app.js"]
        self.package.append("studkit/viewer.html")
        self.sources = [*self.package, "tests/test_a.py", "examples/a.stud"]
        self.sources += ["benchmarks/a.py", "README.md", "LICENSE"]
        for name in [*self.sources, "studkit/__pycache__/a.pyc"]:
            self.write(name, "x")
        self.write("pyproject.toml", '[project]\nversion = "1.1.0"\n')
        self.write("rust/Cargo.toml", '[package]\nversion = "1.0.1"\n')
        self.write("CHANGELOG.md", CHANGELOG)
        self.sources += ["pyproject.toml", "CHANGELOG.md"]
        info = "studkit-1.1.0.dist-info/"
        self.info = [
            info + name for name in ("METADATA", "entry_points.txt", "licenses/LICENSE")
        ]
        self.dist = self.root / "dist"
        self.dist.mkdir()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def archive(self, wheel, sdist, prefix="studkit-1.1.0/"):
        path = self.dist / "studkit-1.1.0-py3-none-any.whl"
        with zipfile.ZipFile(path, "w") as archive:
            for name in wheel:
                archive.writestr(name, "x")
        with tarfile.open(self.dist / "studkit-1.1.0.tar.gz", "w:gz") as archive:
            for name in sdist:
                archive.addfile(tarfile.TarInfo(prefix + name))

    def check(self):
        CHECK["check_archives"](self.dist, self.root, "1.1.0")

    def test_complete_archives(self):
        self.archive(self.package + self.info, self.sources)
        self.check()

    def test_wheel_contents(self):
        self.archive(self.package[:-1] + self.info, self.sources)
        with self.assertRaisesRegex(ValueError, "whl is missing studkit/viewer.html"):
            self.check()
        extra = [*self.package, *self.info, "tests/test_a.py"]
        self.archive(extra, self.sources)
        with self.assertRaisesRegex(ValueError, "unexpected files tests/test_a.py"):
            self.check()

    def test_sdist_contents(self):
        wheel = self.package + self.info
        self.archive(wheel, [n for n in self.sources if n != "examples/a.stud"])
        with self.assertRaisesRegex(ValueError, "missing examples/a.stud"):
            self.check()
        for name in ("tests/Out.GLB", "Private/a.py", "examples/a.rbxl"):
            self.archive(wheel, [*self.sources, name])
            with self.assertRaisesRegex(ValueError, "private or generated"):
                self.check()
        self.archive(wheel, self.sources, prefix="other/")
        with self.assertRaisesRegex(ValueError, "outside"):
            self.check()

    def test_stale_archive_is_rejected(self):
        self.archive(self.package + self.info, self.sources)
        (self.dist / "studkit-1.0.1.tar.gz").touch()
        with self.assertRaisesRegex(ValueError, "Expected studkit-1.1.0"):
            self.check()

    def test_command(self):
        self.archive(self.package + self.info, self.sources)
        notes = self.root / "notes.md"
        args = ["--root", str(self.root), "--dist", str(self.dist)]
        args += ["--notes", str(notes)]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            CHECK["main"]([*args, "--tag", "v1.1.0"])
        self.assertIn("Rust worker is 1.0.1", output.getvalue())
        self.assertIn("- Second line.", notes.read_text(encoding="utf-8"))
        with self.assertRaisesRegex(SystemExit, "does not match"):
            CHECK["main"]([*args, "--tag", "v1.2.0"])


if __name__ == "__main__":
    unittest.main()
