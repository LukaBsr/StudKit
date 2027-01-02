# Names and files

This page describes what a game or a tool can read from a native export. It is part of the
[compatibility policy](compatibility.md). The [command line guide](cli.md#files) lists the
files of each mode.

## Names in the GLB

The examples use this recipe, a lamp with one glow color and a hall with two.

```studscript
building Yard {
  collisions automatic
  hall low
  repeat 2 step 9 0 0 streetlamp low at 14 0 0
}
```

```text
Hall_1
  Hall_1Stone          mesh HallMesh1Stone
  Hall_1AmberGlow      mesh HallMesh1AmberGlow
  Hall_1VioletGlow     mesh HallMesh1VioletGlow
Streetlamp_1
  Streetlamp_1Stone    mesh StreetlampMesh1Stone
  Streetlamp_1Glow     mesh StreetlampMesh1Glow
Streetlamp_2
  Streetlamp_2Stone    mesh StreetlampMesh1Stone
  Streetlamp_2Glow     mesh StreetlampMesh1Glow
```

Each instance is a node without a mesh. It holds the position, the turn around Y and the
scale. Its children show the meshes:

| Ending | Content |
| --- | --- |
| `Stone` | Every color that does not glow |
| `Glow` | The only glow color |
| `AmberGlow`, `EmberGlow`, `FrostGlow`, `VioletGlow`, `WhiteGlow` | One glow color of a mesh with several |

A layer without triangles has no node. Instances with equal geometry and colors share
their meshes, so both lamps show `StreetlampMesh1Stone`.

A recipe with a single model outside a block has no instance. Its nodes and meshes start
with the name of the recipe, as in `hallStone`, `hallAmberGlow` and `hallVioletGlow`.

In the checks with Studio 0.751, each instance became a Model with the name of its node,
and each MeshPart took the name of its mesh. Several MeshParts can therefore have the same
name. Look for the instance first:

```lua
local lamp = workspace.Yard:FindFirstChild("Streetlamp_2", true)
```

## How instances are numbered

Each model has its own count, which starts at 1 and follows the order of the recipe.

| Recipe | Instances |
| --- | --- |
| `chair`, `table`, `chair` | `Chair_1`, `Table_1`, `Chair_2` |
| `repeat 3 step X Y Z chair` | `Chair_1` is the first position, then along the step |
| `radial 4 chair` | `Chair_1` is the original, then by a quarter turn from +Z toward +X |
| `mirror x chair` | `Chair_1` is the original, `Chair_2` the reflection |
| A group | Its content in order, as if the group were not there |
| A repeated group | The whole first copy, then the whole second copy |

Some models place other models:

| Recipe | Instances |
| --- | --- |
| `inn` with `interior tavern` | `Lodge_1`, then its furniture. There is no `Inn_1` |
| `shop`, `forge` or `tower` with an interior | The trade, such as `Shop_1`, then its furniture |
| `market` and `district` | Roads, plaza, benches, lamps and buildings, such as `Shop_1`. A building keeps the name of its model |

Mesh numbers count the different meshes of a model in the same order. A reflection has its
own mesh. Another detail level, parameter or color gives a new mesh when the result
differs.

If you add a part, later instances of the same model move up by one, and mesh numbers can
change too. Parts at the end leave all earlier names alone.

## Shapes.json

The whole model as plain data, in studs, with Y up and +Z at the front. Instances are
already in place.

```json
{"colors": [[62, 82, 101], [161, 181, 182]],
 "models": {"Yard": [[[[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[1, 2, 3, 1]]], [[], []]]}}
```

| Field | Meaning |
| --- | --- |
| `colors` | The palette, as red, green and blue from 0 to 255 |
| `models` | One entry, with the name of the recipe |
| `models.NAME[0]` | The Stone layer |
| `models.NAME[1]` | The Glow layer, with all glow colors |
| First item of a layer | Points, as X, Y and Z |
| Second item of a layer | Triangles, as three point numbers and a color number |

Point and color numbers start at 1, as in Luau. Points belong to their layer. Seen from
outside, the corners of a triangle run counterclockwise. An empty layer is `[[], []]`.

`--trim-hidden` does not change this file. The number of triangles equals the count that
StudKit reports.

## Collisions.json

A list of boxes, for recipes with `collisions automatic`.

```json
[{"name": "bench", "center": [0, 1.44, 0.0125], "size": [5, 2.88, 1.775]}]
```

| Field | Meaning |
| --- | --- |
| `name` | A hint about the part, such as `floor` or `step`. Several boxes share a name |
| `center` | The middle of the box, in the same space as Shapes.json |
| `size` | The full length along X, Y and Z, always above 0 |

Boxes are never turned. Their number, order, names and sizes can change in a minor version.
Ladders are not in the list. The [Studio script](studio.md#ladders) adds them.

## Palette.png

A square image with four by four tiles, in the order of `colors`. The first color is in the
lower left, the next one to its right. Tiles without a color repeat the last one. The same
image is inside the GLB.
