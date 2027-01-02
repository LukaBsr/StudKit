# Compatibility

This policy applies from version 1.0.0. Before that, a minor version can still break
something, and the [changelog](../CHANGELOG.md) says so. The [migration guide](migration.md)
explains what to do.

## Version numbers

| Version | Can contain |
| --- | --- |
| Major, 2.0.0 | Changes that break a guarantee below |
| Minor, 1.1.0 | New features, new geometry and deprecations |
| Patch, 1.0.1 | Fixes. The same recipe keeps its triangle count unless the fix is about its geometry |

## What stays the same in version 1

### Recipes

- A valid recipe stays valid, in StudScript and in JSON. This covers the syntax, model
  names, parameters with their accepted values, detail levels and palette keys.
- A parameter keeps its meaning and its default value.
- `collisions automatic` keeps working for every model that supports it.

### Names in the GLB

The same recipe gives the same node and mesh names in every 1.x version.

- An instance is named after its model and its position in the recipe, such as `Hall_1`.
  Its meshes end in `Stone` or `Glow`, as in `Hall_1Stone`.
- Shared meshes have names such as `HallMesh1Stone`. A model with several glow colors
  adds the palette key, as in `HallMesh1AmberGlow`.
- New geometry therefore never adds or removes a layer, a glow color or an instance in an
  existing recipe.

The [guide to names and files](files.md) lists every rule. The numbers follow the order of the recipe. If you add a hall before another one, `Hall_1`
becomes `Hall_2`. Place new parts at the end when a game depends on the names.

Names with `Part1`, `Part2` and so on are not covered. They come from cutting a mesh above
the Roblox limit of 20,000 triangles, so they depend on the geometry.

### Files

| File | Guarantee |
| --- | --- |
| GLB | One unit is one stud, Y is up and +Z is the front |
| Shapes.json | The current fields keep their meaning. New fields can appear |
| Collisions.json | A list of boxes with `name`, `center` and `size` in studs |
| Palette.png | A grid of four by four colors that matches the texture coordinates of the GLB |
| Studio script | It creates one Collisions folder, replaces it on a second run and keeps the `GLOW_MATERIAL` and `YAW` settings |

Use a GLB and a Studio script from the same export. The script holds the boxes, names and
colors of that export.

The [guide to names and files](files.md) describes their fields.

The files have no format number. A change that breaks one of them needs a new major
version.

### Command line

The options and modes of `studkit`, the names of the files it writes and its exit codes
stay. The [command line guide](cli.md) lists them.

### Python

These names can be imported from `studkit`. The [Python guide](python.md) describes them.

| Name | Use |
| --- | --- |
| `load_recipe` | Read a StudScript or JSON file |
| `build` | Build a recipe |
| `artifacts` | Return every native file by name |
| `model_glb` | Return only the GLB |
| `studio_script` | Return the Studio script |
| `Build` | Draw the geometry of a pack |

`box`, `boolean` and `emit` stay in `studkit.solids`. The earlier import paths of the names
above keep working too, in `studkit.pipeline`, `studkit.native`, `studkit.studio` and
`studkit.geometry`.

The result of `build` is opaque. Pass it to `artifacts`, `model_glb` or `studio_script`,
but do not read or change its content.

A [pack](python.md#packs) keeps working. This covers the `MODELS` and `COLORS`
names, the arguments of a model function and the documented drawing methods of `Build`.

## Triangles and budgets

New geometry can change a triangle count. These rules keep recipes valid:

- A model stays within its default budget for every accepted parameter value that fits
  today. The [reference recipes](../CONTRIBUTING.md#reference-recipes) check this.
- Within version 1, new geometry adds at most 10% to the triangle count that the same
  recipe had in version 1.0.0, or in the version that introduced its models.
- **If you set your own budget, leave at least 10% above the count that StudKit reports.**
  This applies to `budget` and to `require triangles`. A tighter budget can fail after a
  minor version. The changelog then names the models and their new counts.

## What can change at any time

- The exact geometry, the order of triangles and the bytes of a file.
- Default colors, and the number, size and names of collision boxes.
- Messages, warnings and other printed text, including the text of the Studio script.
- Every Python name that is not listed above, even if it can be imported.

These parts have no guarantee at all in version 1:

- `studkit-mcp`, its tools and their answers.
- `studkit-publish`, because the Roblox service is in beta.
- `--rust-worker` and the worker itself.
- The content of the HTML page of the preview. Its file name stays.
- The files of the Blender modes `render`, `export` and `all`.

## Deprecations

A guaranteed feature is never removed within version 1. Before a major version removes
one, at least one minor version warns about it. The warning and the changelog name the
replacement.

## Exceptions

- A fix can change behavior that contradicts the guides. The changelog explains it.
- A security problem can require an immediate change.
- Changes in Roblox Studio or its importer are outside this policy. The
  [Studio guide](studio.md#studio-check) lists the versions that were checked.
- A minor version can drop a Python version that no longer receives security fixes. The
  changelog announces it.
