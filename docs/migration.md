# Migration guide

This page lists the changes that can affect a project, newest first. Start at the version
you have and read upward. Your recipes keep working: every recipe that an earlier version
since 0.13 accepted was still accepted by the next one, with one exception for
[packs](#from-013-or-014-to-015).

| You have | Read |
| --- | --- |
| 0.18 | [To 1.0](#from-018-to-10) |
| 0.17 | Also [to 0.18](#from-017-to-018), which changes mesh names |
| 0.16 | Also [to 0.17](#from-016-to-017) |
| 0.15 | Also [to 0.16](#from-015-to-016) |
| 0.13 or 0.14 | Also [to 0.15](#from-013-or-014-to-015), which changes every scene |

Version 0.14 had no release of its own. Its changes came with 0.15.

## For every update

1. Export your recipes again into a new folder.
2. Import the new GLB in Studio, next to the old model.
3. Run the Studio script of the same export on the new model.
4. Move the game scripts that depend on the model, then delete the old model.

You can keep a model that is already in your game. It does not change until you replace it.

## From 0.18 to 1.0

Exported files do not change, except for recipes with a boolean `op`. Those keep their
shape, but their triangles can come in another order and some counts can differ slightly.

- Install the `solids` extra again. It now needs manifold3d 4.0.0.
- Import the [Python API](python.md) directly from `studkit`. Earlier import paths still
  work.
- From 1.0.0, the [compatibility policy](compatibility.md) says what stays the same.

## From 0.17 to 0.18

**Glow meshes with several colors have new names.** This affects halls, inns, shops,
forges, markets and districts. Meshes with one glow color and all Stone meshes keep their
names.

| Before | After |
| --- | --- |
| `Hall_1Glow` | `Hall_1AmberGlow` and `Hall_1VioletGlow` |
| `HallMesh1Glow` | `HallMesh1AmberGlow` and `HallMesh1VioletGlow` |
| `hallGlow`, for a single model | `hallAmberGlow` and `hallVioletGlow` |

A script that looks for the ending works before and after:

```lua
for _, item in workspace.Market.Hall_1:GetDescendants() do
	if item:IsA("MeshPart") and string.match(item.Name, "Glow$") then
		item.Material = Enum.Material.SmoothPlastic
	end
end
```

Models that were uploaded with `studkit-publish` arrived with a gray glow. To repair one:

- With one glow color per mesh, run the new Studio script on the uploaded model.
- With several, export and upload it again, then run the new script.

## From 0.16 to 0.17

Three-storey `adobe` houses changed. The ladder moved by 0.3 studs and the gap in the
parapet above it is wider. The new Studio script adds a part that characters can climb.

Export and import these houses again. The new script also accepts the old model, but the
old gap is too narrow for a character.

## From 0.15 to 0.16

- **Boxes of symmetric models could face the wrong way**, for example on `stairs`. Run the
  new Studio script again on the model in your game. It replaces the old boxes.
- The script no longer warns about the half turn of a normal import.
- On one-storey `adobe` houses with `shade=true`, the cloth moved forward by 2.5 studs to clear
  the top of the stairs. Export and import them again if you use them.
- `adobe`, `dome`, `windtower` and `stall` accept `collisions automatic`. Remove the boxes
  that you made by hand before you run the script.

## From 0.13 or 0.14 to 0.15

**A scene is no longer one large mesh.** Each instance has its own node and meshes, so you
can move or hide a single chair. The geometry did not change.

| Before | After |
| --- | --- |
| `MarketStone` | `Hall_1Stone`, `Bench_1Stone`, `Bench_2Stone` and so on |
| `MarketGlow` | `Hall_1Glow`, `Streetlamp_1Glow` and so on |

- Change game scripts that use the two old meshes. The [guide to names](files.md) describes
  the new ones. Files with a single model outside a block keep their names.
- A scene now gives more MeshParts. Wayfarer went from 2 to 20.
- Recipes with `collisions automatic` also write a Studio script. It replaces code of your
  own that reads Collisions.json. It works on a model that was exported by 0.13 as well.
- Most models accept `collisions automatic` since then.
- If a [pack](python.md#packs) replaces a built-in model, such as `lodge`, automatic
  collisions are refused. Before, the model got the boxes of the original, which did not
  match.
- Exporting without `collisions automatic` removes Collisions.json of an earlier export.
  Earlier versions left the old file in place.
- In Python, `studkit.__main__` no longer has `MODELS`, `TRADES`, `FURNITURE` and other
  internal names. Use the [public API](python.md).

## How this was checked

The reference recipes, the examples and every model at the limits of its parameters were
built with versions 0.13, 0.15, 0.16, 0.17 and 0.18 and with the code for 1.0. The results
were compared for names, files, geometry and boxes. The Studio scripts of every version
were run on the models of every other version, outside Studio. Only the steps in the
[Studio check](studio.md#studio-check) were tried in Studio itself.
