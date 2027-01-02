# StudKit

[![CI](https://github.com/LukaBsr/StudKit/actions/workflows/ci.yml/badge.svg)](https://github.com/LukaBsr/StudKit/actions/workflows/ci.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-385573)](LICENSE)

StudKit turns short text recipes into low-poly buildings, streets and props for Roblox, exported as GLB files.

![A desert market square with stepped houses, a domed hall and a wind tower](docs/desert.png)

## Install

You need Python 3.10 or later and Git. StudKit has no other required dependencies. It is not on PyPI, so install it from a checkout.

```sh
git clone https://github.com/LukaBsr/StudKit.git
cd StudKit
python -m venv .venv
. .venv/bin/activate
python -m pip install .
```

On Windows, activate with `.venv\Scripts\activate` instead. If your system has no `python` command, create the environment with `python3`. You can also skip the last three lines, stay in the checkout and write `python -m studkit` wherever this page says `studkit`.

## Build the scene above

```sh
studkit examples/desert/bazaar.stud --mode preview
```

This opens a 3D view in your browser. Drag to orbit and scroll to zoom. The page is saved as `build/Bazaar/Bazaar.html` and works offline.

## Get a model into Roblox Studio

Export a furnished two-storey inn.

```sh
studkit examples/inns/wayfarer.stud --mode native
```

`build/Wayfarer/` now holds these files.

| File | Use |
| --- | --- |
| `Wayfarer.glb` | The model with its colors, ready to import |
| `Wayfarer.studio.luau` | Script that adds the collision boxes in Studio |
| `Collisions.json` | The same boxes as data |
| `Palette.png` | The color texture, already embedded in the GLB |
| `Shapes.json` | Vertices and triangles for your own tools |

1. In Studio, choose File > Import and select the GLB. Set Scale Unit to Studs and leave Merge Meshes off.
2. Select the imported Model.
3. Open Window > Script > Command Bar, paste the content of `Wayfarer.studio.luau` and run it.

The script adds invisible boxes for floors, walls, stairs and furniture and leaves the doorways open. It then turns off collisions on the visual meshes. The [Studio guide](docs/studio.md) lists all import settings and a checklist.

The import and the script were [checked in Studio 0.751](docs/studio.md#studio-check) with Wayfarer, the desert models and a flight of stairs. Other models have not been tried. The default camera [does not stay inside buildings](docs/studio.md#camera). Reports with your Studio version are welcome in the [issues](https://github.com/LukaBsr/StudKit/issues).

## Write your own recipe

Save this as `potions.stud`.

```text
building Potions {
  shop awning=true timber=true accent=purple pane=frost
  collisions automatic
  require triangles <= 10000
}
```

```sh
studkit potions.stud
studkit potions.stud --mode preview
studkit potions.stud --mode native
```

The first command checks the recipe and prints its size, 4,468 triangles, without writing files. Change `purple` to `red`, add `chimney=true` or put `low` after `shop` for fewer triangles, then run it again.

The `collisions automatic` line adds the boxes and the Studio script. Without it, an export has neither.

List every model, or the parameters of one.

```sh
studkit --models
studkit --models shop
```

Recipes can also be written in JSON. [Scenes](docs/scenes.md) place and repeat several models, and [families](docs/families.md) keep variants of one design in one file.

## Use with a coding agent

The optional MCP server lets an agent find recipes and models, check and export them, and save previews. It runs locally and only reads recipes below the folder you choose.

```sh
python -m pip install ".[mcp]"
codex mcp add studkit -- studkit-mcp --root "/absolute/path/to/models"
```

The second line registers it with Codex. In other clients, use `studkit-mcp` with the same arguments as a stdio server. See the [MCP guide](docs/mcp.md).

## Guides

| Topic | Pages |
| --- | --- |
| Recipes | [StudScript](docs/studscript.md), [JSON fields and Python packs](docs/recipes.md), [models and parameters](docs/catalog.md) |
| Composition | [Scenes](docs/scenes.md), [families and variants](docs/families.md) |
| Buildings | [Halls](docs/halls.md), [inns and furniture](docs/interiors.md), [shops, forges, towers and markets](docs/markets.md), [districts and streets](docs/districts.md), [desert buildings](docs/desert.md) |
| Python | [API and packs](docs/python.md) |
| Shapes | [Bevels and boolean operations](docs/solids.md) |
| Output | [Command line](docs/cli.md), [names and files](docs/files.md), [native export and Blender modes](docs/native.md), [offline preview](docs/preview.md), [collisions in Studio](docs/studio.md), [upload to Roblox](docs/publish.md) |
| Tools and measurements | [MCP server](docs/mcp.md), [Rust worker](docs/rust.md), [recipe length in tokens](docs/tokens.md) |
| Project | [Changelog](CHANGELOG.md), [migration guide](docs/migration.md), [compatibility](docs/compatibility.md), [releases](docs/releasing.md), [contributing](CONTRIBUTING.md), [security](SECURITY.md) |

## Requirements and limits

- StudKit is in early development. Automated checks run on Linux and Windows with Python 3.10 and 3.13.
- The preview needs a browser with WebGL 2. Blender 5.3 is only needed for editable scenes, FBX and rendered images.
- Boolean operations need the `solids` extra. The Rust worker is optional, and Python remains the default.
- A recipe may use 5,000 triangles unless it sets its own limit. Some buildings have a higher default. Check performance on your target devices.
- Models from your own packs have no automatic collisions.
- StudKit makes scenery, not scripts, NPCs or working seats.
- Python packs run as code on your machine, even during a check. Only load packs you trust, and keep production art in separate packs.

Nothing is published automatically and no Roblox login is needed. The optional [upload command](docs/publish.md) sends one GLB with your own API key, only when you run it. Two small models were [uploaded to the live service](docs/publish.md#live-check), and glow colors need the Studio script afterwards.

## Development

```sh
python -m pip install -e ".[dev]"
python -m unittest discover -s tests
python -m ruff check .
```

Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## License

[MIT](LICENSE)
