# Recipe reference

Run `python -m studkit examples/block.json` in the repository with Python 3.10+. Install with `python -m pip install .` for the studkit command from other directories.

| Field | Meaning |
| --- | --- |
| model | Required component key |
| name | Output directory stem, ASCII letter followed by up to 47 letters, numbers or underscores |
| detail | low, high (default), max |
| budget | Maximum triangles across both mesh layers, default 5000 |
| palette | Map material keys to six-digit RGB hex strings without # |
| params | Named arguments for this component |

Run `python -m studkit --models` to [list the models](catalog.md) and `--models NAME` for the arguments of one.

The built-in block is a two-stud cube. Geometry uses Y up and +Z forward. Validation runs before Blender. Set BLENDER to a Blender 5.3 executable or pass --blender. Choose --mode render, export or all. Use a fresh --out directory if you want to keep earlier builds.

Inspect the PNG and .blend, then import the FBX in Studio. Keep Palette.png nearby. Verify the scale, colors and orientation, configure simple collisions, and check emissive parts manually. Shapes.json holds one-based triangles for custom consumers.

## Local packs

Only run trusted code. Even check mode executes the file passed to --pack. Define MODELS mapping names to functions taking a Build instance, a detail index (0, 1, 2) and optional keyword parameters. Optional COLORS maps material names to hex colors. Built-in and custom colors share a 16-entry limit. Packs can override built-ins. Keep these files outside the checkout.
