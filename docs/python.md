# Python API and packs

This page is part of the [compatibility policy](compatibility.md). Everything that it does
not name can change, even if it can be imported.

## Build and export

```python
from pathlib import Path

from studkit import artifacts, build, load_recipe

recipe = load_recipe("yard.stud")
result = build(recipe)
folder = Path("build/Yard")
folder.mkdir(parents=True, exist_ok=True)
for name, content in artifacts(result).items():
    (folder / name).write_bytes(content)
```

A recipe is the same dictionary as its JSON form, so you can also write it in Python:

```python
from studkit import build, model_glb

result = build({"model": "hall", "params": {"bays": 5}, "budget": 8000})
glb = model_glb(result)
```

| Function | Result |
| --- | --- |
| `load_recipe(path)` | The recipe of a `.stud` or JSON file, as a dictionary |
| `build(recipe, pack=None, *, variant=None)` | An opaque result. `pack` is the path of a [pack](#packs), `variant` the name of a [family](families.md) member |
| `artifacts(result, *, trim_hidden=False)` | The [files of a native export](files.md), as names and bytes. Nothing is written |
| `model_glb(result, *, trim_hidden=False)` | The bytes of the GLB |
| `studio_script(result)` | The text of the [Studio script](studio.md). It needs `collisions automatic` |

Pass the result of `build` to the other functions, but do not read or change it. To read
the geometry, use the [exported files](files.md).

A recipe that is refused raises `ValueError` with an explanation. A file that cannot be
read raises `OSError`. An error in the code of a pack is raised unchanged, except that a
`TypeError` or `KeyError` from a model becomes a `ValueError`.

`studkit.solids` also has `box`, `boolean` and `emit` for [solid modeling](solids.md).

## Packs

A pack is a Python file with your own models. **It runs as code on your machine, even
during a check, so only load files that you trust.**

```python
def crate(b, detail, size=2, color="tile"):
    """A wooden crate with iron edges."""
    half = size / 2
    b.box(color, (0, half, 0), (size, size, size))
    if detail:
        for x in (-half, half):
            b.box("iron", (x, half, half), (0.2, size, 0.2))


MODELS = {"crate": crate}
COLORS = {"rope": "b89b6a"}
```

```sh
studkit yard.stud --pack pack.py --mode native
```

| Name | Meaning |
| --- | --- |
| `MODELS` | Required. Model names and their functions. A built-in name replaces that model |
| `COLORS` | Optional. Palette keys and RGB colors with six hex digits. A built-in key gets a new default color |

A model function receives:

1. A `Build` object to draw in.
2. The detail level, 0 for `low`, 1 for `high` and 2 for `max`.
3. The parameters of the recipe, by name. A parameter without a default is required.

Its return value is ignored. The first line of its docstring appears in `studkit --models`.
Model and parameter names use letters, digits and underscores and do not start with a
digit.

The palette holds 16 colors and 15 are built in, so a pack can add one new key. New keys do
not glow. Models of a pack have no [automatic collisions](interiors.md#pieces-and-collisions).

## Drawing

Lengths are in studs, angles in radians. Y is up and +Z is the front. Put the base of a
model at Y = 0. `material` is a palette key. Keys that glow, such as `amber`, go to the
glow layer.

Pass the arguments by position. The ones with a default can also be given by name.

| Method | Draws |
| --- | --- |
| `b.box(material, center, size)` | A box |
| `b.poly(material, outline, z, depth)` | A flat shape pulled along Z. `outline` holds X and Y pairs, counterclockwise from the front. `z` is the middle |
| `b.rod(material, start, end, width, depth)` | A straight bar in the XY plane, at the Z of `start` |
| `b.beam(material, start, end, width, depth)` | The same as `rod` |
| `b.arc(material, center, radius, width, depth, a=0, b=tau, n=32)` | A ring in the XY plane from angle `a` to `b`, in `n` pieces. `radius` is the outer one |
| `b.lathe(material, base, rings, n=8, depth=1, angle=0)` | A turned shape around Y with `n` sides. `rings` holds height and radius pairs from bottom to top. `depth` stretches it along Z |
| `b.spire(material, base, radius, height)` | A six-sided point |
| `b.gem(material, center, radius, height)` | A five-sided gem that reaches `height` above and below its center |
| `b.add(material, points, faces)` | Your own faces. Each face lists point numbers from 0 |

Every method adds to the model and returns nothing. Faces must be flat. The export turns
the faces of a closed piece outward. For an open surface, list the corners counterclockwise
as seen from its visible side. The pieces can overlap, and [hidden faces](native.md#leave-out-hidden-faces) can be left out later.
