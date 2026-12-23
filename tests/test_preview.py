import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studkit.__main__ import main
from studkit.native import artifacts
from studkit.pipeline import build
from studkit.preview import page, preview


class PreviewTests(unittest.TestCase):
    def test_self_contained(self):
        data = build({"model": "block"})
        glb = artifacts(data)["block.glb"]
        with tempfile.TemporaryDirectory() as out, patch("webbrowser.open") as opener:
            path = preview(data, Path(out))
            opener.assert_called_once_with(path.as_uri())
            html = path.read_text(encoding="utf-8")
            self.assertIn(base64.b64encode(glb).decode(), html)
            self.assertNotIn("@@MODEL@@", html)
            self.assertNotIn("<script src", html)
            self.assertIn("default-src 'none'", html)
            self.assertNotIn(
                "</script><script>", page(glb, [{"name": "</script><script>"}])
            )

    def test_cli_no_open(self):
        with tempfile.TemporaryDirectory() as out, patch("webbrowser.open") as opener:
            path = Path(out) / "fixture.glb"
            path.write_bytes(artifacts(build({"model": "block"}))["block.glb"])
            with patch(
                "sys.argv",
                ["studkit", str(path), "--mode", "preview", "--no-open", "--out", out],
            ):
                main()
            opener.assert_not_called()
            self.assertTrue((Path(out) / "fixture" / "fixture.html").is_file())
            with self.assertRaises(ValueError):
                page(b"invalid")
