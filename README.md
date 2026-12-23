# StudKit

[![CI](https://github.com/LukaBsr/StudKit/actions/workflows/ci.yml/badge.svg)](https://github.com/LukaBsr/StudKit/actions/workflows/ci.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-385573)](LICENSE)

Build modular low-poly scenery for Roblox from StudScript or JSON recipes. Check geometry and export GLB, shape data, a palette and optional collisions with Python alone. Blender remains an optional route for editable scenes, FBX and rendered previews.

![A two-bay stone arcade with brass inlays rendered by StudKit](docs/arcade.png)

## Shape solids

Use [chamfers, rounded edges and boolean operations](docs/solids.md) with StudScript, JSON or a Python pack. Install `.[solids]` for union, difference and intersection. A [carved example](examples/solids/carved.stud) demonstrates brass walls cut into iron.

## Try the Rust prototype

The [optional Rust worker](docs/rust.md) accelerates mesh preparation for native exports and recipe previews. Python remains the default. The public benchmark checks artifact parity and includes a streamed 1,048,576-triangle workload.

## Use with Codex

Install `.[mcp]` for the optional [local MCP server](docs/mcp.md). Discover recipes, validate and export models, inspect geometry and save offline previews. The [token benchmark](docs/mcp.md#token-comparison) compares equivalent CLI and MCP tasks.

## Preview offline

```sh
studkit examples/inns/wayfarer.stud --mode preview --out build
```

Open a [standalone 3D preview](docs/preview.md) with camera controls, lighting, collision overlays and PNG capture. Add `--no-open` to skip launching the browser.

## Furnish a two-storey inn

[Generate a tavern](docs/interiors.md) with a bar, seating, stairs, guest rooms and
simple collision boxes. Validate with `python -m studkit examples/inns/wayfarer.stud`.

## Design a market

[Build a port](docs/markets.md) with a repeatable mix of inns, shops, forges and towers.
Run `python -m studkit examples/markets/port.stud` to check the full scene.

## Generate a district

Run `python -m studkit examples/districts/market.stud` to validate four halls, two sidewalks, lamps, benches and a square. See the [district guide](docs/districts.md) for sizing, budgets and source measurements.

## Build your first arcade

Use Python 3.10+ from the repository root. Geometry checks need no third-party packages.

```sh
python -m studkit examples/arcade.stud
# Equivalent JSON input
python -m studkit examples/arcade.json
# arcade 1620 triangles
python -m studkit examples/arcade.stud --mode native
```

Open `build/arcade/arcade.glb` in a glTF viewer. The [native export guide](docs/native.md)
covers scale, color, collision files, benchmarks and optional Blender workflows.

## StudScript

Save this as `gallery.stud` for five bays at maximum detail.

```text
arcade 5 max
```

Run `python -m studkit gallery.stud` to validate all 4,956 triangles. The JSON example below also names the output and changes the palette.

## Generate a complete hall

![Five-bay library generated in Blender](docs/library.png)

    python -m studkit examples/hall.stud

A single `hall` recipe builds a floor, walls, a clear entrance, pointed windows and a pitched roof. Add furniture, a spire or a different footprint. See the [hall guide](docs/halls.md) for all parameters and collision setup.

## Compose a scene

Place multiple models, repeat them in a line and enforce a global budget. A [12-instance cloister](examples/cloister.stud) demonstrates placement and rotation. See the [scene reference](docs/scenes.md) for the equivalent JSON fields, measurement units and validation limits.

## Reuse a building design

Build the base pavilion or select a named variation. Variables change placements inherited from the parent, and groups can be repeated around a center or reflected across an axis.

    python -m studkit examples/families/pavilion.stud --variant Winter

The [building family guide](docs/families.md) covers nested transforms and the matching JSON format. The [benchmark](docs/tokens.md) compares one shared design with four independent recipes.

## Component catalogue

| Recipe | Low | High | Max |
| --- | ---: | ---: | ---: |
| [Column](examples/column.json) | 116 | 156 | 196 |
| [Arch](examples/arch.json) | 400 | 708 | 932 |
| [Window](examples/window.json) | 408 | 756 | 960 |
| [Arcade, two bays](examples/arcade.json) | 876 | 1,620 | 2,136 |

Counts are triangles. Each detail level is a separate build. Set `bays` from 1 to 5 to share piers across openings. Try this five-bay version with a warmer stone palette.

```json
{"model":"arcade","name":"Gallery","detail":"max","budget":5000,"params":{"bays":5},"palette":{"slate":"806954"}}
```

## Project

- [StudScript reference](docs/studscript.md) Ã‚· [Token measurements](docs/tokens.md) Ã‚· [Changelog](CHANGELOG.md)
- [Recipes, private packs and export](docs/recipes.md)
- [Open issues](https://github.com/LukaBsr/StudKit/issues) Ãƒâ€šÃ‚· [Contributing](CONTRIBUTING.md) Ãƒâ€šÃ‚· [Security](SECURITY.md)
- [MIT license](LICENSE)

StudKit is in early development. Keep production art in separate packs. Only load Python packs you trust. No Roblox login or automatic publishing is involved.
