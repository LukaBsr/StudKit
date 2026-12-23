"""Package an offline viewer. Model data is never interpolated as executable text."""

import base64
import json
import webbrowser
from pathlib import Path

from .native import model_glb


def page(glb, boxes=()):
    if not glb.startswith(b"glTF\x02\0\0\0"):
        raise ValueError("expected a binary glTF 2.0 file")
    assets = Path(__file__).parent
    template = (assets / "viewer.html").read_text(encoding="utf-8")
    scripts = "\n".join(
        (assets / name).read_text(encoding="utf-8")
        for name in (
            "view_decode.js",
            "view_render.js",
            "view_camera.js",
            "view_app.js",
        )
    )
    payload = json.dumps(boxes, allow_nan=False).encode()
    return (
        template.replace("/*SCRIPTS*/", scripts)
        .replace("@@MODEL@@", base64.b64encode(glb).decode("ascii"))
        .replace("@@BOXES@@", base64.b64encode(payload).decode("ascii"))
    )


def preview(source, out, *, open_browser=True, worker=None, glb=None):
    """Write the viewer for a build result or a GLB path and return its path.

    A build result can come with its finished GLB, such as a trimmed one.
    """
    if isinstance(source, Path):
        name = source.stem
        if name in (".", ".."):
            raise ValueError("invalid model filename")
        glb = source.read_bytes()
        boxes = []
    else:
        name = source["name"]
        glb = glb or model_glb(source, worker=worker)
        boxes = source.get("collisions", [])
    html = page(glb, boxes)
    target = out.resolve() / name / (name + ".html")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")
    if open_browser:
        webbrowser.open(target.as_uri())
    return target
