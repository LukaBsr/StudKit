"""Measure offline packaging and optionally smoke-test a local Chromium browser."""

import argparse
import statistics
import tempfile
import time
from pathlib import Path

from studkit.pipeline import build, load_recipe
from studkit.preview import preview


def measure(stem, output, pack=None):
    data = build(load_recipe(stem), pack)
    path = preview(data, output, open_browser=False)
    times = []
    for _ in range(5):
        start = time.perf_counter()
        preview(data, output, open_browser=False)
        times.append((time.perf_counter() - start) * 1000)
    print(
        path.stem,
        path.stat().st_size,
        "bytes",
        round(statistics.median(times), 2),
        "ms packaging",
    )
    return path


def inspect_page(browser, path, output):
    page = browser.new_page(offline=True, accept_downloads=True)
    times = []
    for _ in range(3):
        page.goto(path.resolve().as_uri())
        page.wait_for_function("document.body.dataset.ready")
        if page.locator("#error").inner_text():
            raise RuntimeError(page.locator("#error").inner_text())
        times.append(
            page.evaluate("performance.getEntriesByName('studkit-drawn')[0].startTime")
        )
    print(
        path.stem,
        page.locator("#stats").inner_text(),
        round(statistics.median(times), 2),
        "ms first draw submitted",
    )
    page.mouse.move(400, 300)
    page.mouse.down()
    page.mouse.move(450, 330)
    page.mouse.up()
    page.mouse.wheel(0, -120)
    for key in ["wire", "grid", "collisions", "glow"]:
        control = page.locator("#" + key)
        if control.is_enabled():
            control.click()
            control.click()
    for light in ["unlit", "daylight", "studio"]:
        page.select_option("#lighting", light)
    for preset in ["side", "back", "top", "front", "iso"]:
        page.click(f'[data-view="{preset}"]')
    target = output / (path.stem + ".png")
    first = None
    for _ in range(2):
        with page.expect_download() as download:
            page.click("#png")
        download.value.save_as(target)
        data = target.read_bytes()
        if data[16:24] != bytes.fromhex("00000640000004b0") or (
            first and first != data
        ):
            raise ValueError("unexpected PNG dimensions or unstable output")
        first = data
    page.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        output = Path(temp)
        paths = [
            measure(Path(p), output)
            for p in ("examples/arcade.stud", "examples/inns/wayfarer.stud")
        ]
        if args.browser:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as runtime:
                browser = runtime.chromium.launch(
                    executable_path=str(args.browser),
                    args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
                )
                for path in paths:
                    inspect_page(browser, path, output)
                browser.close()


if __name__ == "__main__":
    main()
