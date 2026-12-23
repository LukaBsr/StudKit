# Offline viewer

Run `studkit examples/arcade.stud --mode preview --out build`. It opens the page in your default browser. Add `--no-open` to only write the file. The resulting HTML works on any computer with WebGL 2. It embeds the geometry, palette and viewer. Treat it as a copy of the source geometry when sharing.

- StudScript and JSON inputs retain collision boxes. An existing StudKit native GLB can be previewed directly without sidecar collisions, including files from earlier versions. Other glTF layouts are unsupported.
- Add `--trim-hidden` to inspect a recipe [without its hidden faces](native.md#leave-out-hidden-faces).
- Drag to rotate. Shift-drag or right-drag to pan. Scroll to zoom. Select Iso, Front, Side, Top or Back to fit the model again.
- Compare studio light, daylight and unlit colors. Toggle emission, wireframe, ground grid and available collision boxes. Lighting is an approximation of material appearance.
- Save PNG renders the current view at 1600 × 1200 with no interface. Framing adapts to 4:3. Reset a preset and use the same display settings and browser for repeatable images. GPU and browser differences can affect pixels.

## Measurements

Run `python -m benchmarks.preview` from the repository root. Packaging includes native generation from built geometry, HTML assembly and disk write. Results use the median of five warm runs.

For an optional offline browser check, install Playwright with `python -m pip install playwright` and pass `--browser PATH_TO_CHROMIUM` to the benchmark. It exercises controls and compares two PNG downloads byte for byte. Timing covers navigation through the first submitted draw, including decoding and shader setup. It excludes waiting for the GPU to finish.

| Example | HTML bytes | Packaging (ms) | First draw (ms) |
| --- | ---: | ---: | ---: |
| Arcade | 244434 | 58.53 | 285.6 |
| Wayfarer | 1419634 | 356.57 | 489.2 |

Example local Windows run using headless Edge with SwiftShader and three local page loads per model. Hardware and system load affect these numbers.
