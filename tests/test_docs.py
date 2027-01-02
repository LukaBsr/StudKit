"""Links between the guides, and the statements of the migration guide."""

import json
import re
import struct
import unittest
from pathlib import Path

from studkit import build, model_glb

GUIDES = [
    *(Path(name) for name in ("README.md", "CHANGELOG.md", "CONTRIBUTING.md")),
    *sorted(Path("docs").glob("*.md")),
]
CHECKOUT = Path(".github/workflows").is_dir()
MIGRATION = Path("docs/migration.md").read_text(encoding="utf-8")


def anchors(path):
    """Return the heading anchors that GitHub gives a page."""
    found = set()
    for title in re.findall(r"^#+ (.*)", path.read_text(encoding="utf-8"), re.M):
        kept = "".join(c for c in title.lower() if c.isalnum() or c in " -_")
        found.add(re.sub(r"\s", "-", kept.strip()))
    return found


def names(data):
    glb = model_glb(data)
    length = struct.unpack_from("<I", glb, 12)[0]
    asset = json.loads(glb[20 : 20 + length])
    return {item["name"] for kind in ("nodes", "meshes") for item in asset[kind]}


def section(title):
    text = MIGRATION[MIGRATION.index(f"## {title}\n") :]
    return text[: text.index("\n## ", 4)]


class LinkTests(unittest.TestCase):
    def test_local_links(self):
        count = 0
        for page in GUIDES:
            text = re.sub(
                r"```.*?```", "", page.read_text(encoding="utf-8"), flags=re.S
            )
            for link in re.findall(r"\]\(([^)\s]+)\)", text):
                if link.startswith("http"):
                    continue
                count += 1
                path, _, anchor = link.partition("#")
                target = page.parent / path if path else page
                with self.subTest(page=str(page), link=link):
                    # The source archive leaves out images and workflows.
                    left_out = target.suffix in (".png", ".yml") and not CHECKOUT
                    self.assertTrue(target.exists() or left_out)
                    if anchor:
                        self.assertIn(anchor, anchors(target))
        self.assertGreater(count, 100)


class MigrationTests(unittest.TestCase):
    def test_glow_names(self):
        scene = {"name": "Market", "parts": [{"model": "hall", "detail": "low"}]}
        found = names(build(scene)) | names(build({"model": "hall", "detail": "low"}))
        rows = re.findall(r"^\| (`.*?) \| (`.*) \|", section("From 0.17 to 0.18"), re.M)
        self.assertEqual(len(rows), 3)
        for before, after in rows:
            (old,), new = (re.findall(r"`(\w+)`", cell) for cell in (before, after))
            self.assertNotIn(old, found)
            self.assertEqual(len(new), 2)
            self.assertLessEqual(set(new), found)

    def test_scene_names(self):
        bench = {"model": "bench", "repeat": 2, "step": [0, 0, 9], "at": [30, 0, 0]}
        lamp = {"model": "streetlamp", "at": [20, 0, 0]}
        parts = [{"model": "hall", "detail": "low"}, bench, lamp]
        found = names(build({"name": "Market", "parts": parts}))
        rows = re.findall(
            r"^\| `(\w+)` \| (.*?) and so on",
            section("From 0.13 or 0.14 to 0.15"),
            re.M,
        )
        self.assertEqual([old for old, _ in rows], ["MarketStone", "MarketGlow"])
        self.assertFalse({old for old, _ in rows} & found)
        stone = re.findall(r"`(\w+)`", rows[0][1])
        self.assertLessEqual({*stone, "Streetlamp_1Glow"}, found)

    def test_every_version_has_a_step(self):
        changelog = Path("CHANGELOG.md").read_text(encoding="utf-8")
        versions = re.findall(r"^## 0\.(\d+)\.\d+", changelog, re.M)
        text = " ".join(re.findall(r"^\| ([\d. or]+) \|", MIGRATION, re.M))
        for minor in versions:
            if int(minor) >= 13:
                self.assertRegex(text, rf"\b0\.{minor}\b")


if __name__ == "__main__":
    unittest.main()
