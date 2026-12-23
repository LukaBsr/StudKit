# Native exports

Use Python 3.10+ and the standard library. Run from the repository root.

```sh
python -m studkit examples/inns/wayfarer.stud --mode native --out build
```

This command writes the following files under `build/Wayfarer/`.

| File | Contents |
| --- | --- |
| Wayfarer.glb | glTF 2.0 binary, flat normals, per-corner UVs and embedded PNG |
| Shapes.json | Y-up positions, triangles and RGB palette in the existing shape schema |
| Palette.png | 128 by 128 RGB texture, four columns and four rows |
| Collisions.json | Local boxes for recipes that request automatic collisions |
| Wayfarer.studio.luau | [Studio script](studio.md) that attaches those boxes |

A single model has one mesh per occupied layer. A scene keeps its instances
apart, as described below. Glow uses an emissive texture. Shapes hold the
whole model in world coordinates. They retain the two layer slots even when one is empty. Shape triangles
store three one-based vertex indices and a one-based palette index.
Palette entries start in the lower left. Native shape positions retain
Python precision. Exact face order and diagonals may differ from Blender.

The GLB preserves the numeric coordinates of a stud. Viewers may interpret
one unit as a meter. Check import scale before attaching collision boxes.
The GLB contains visual layers only. Collision boxes remain in the companion
files. Attach them in Studio with the generated script, which checks scale and
alignment. Exporting a recipe again without `collisions automatic` removes both
files of the earlier export. Other files in the folder stay, so use fresh output
directories when switching recipes or modes.

## Scenes and the Roblox mesh limit

Roblox [rejects a mesh](https://create.roblox.com/docs/art/modeling/specifications)
above 20,000 triangles. Scenes, markets and districts therefore write one node
per model instance instead of one large mesh. After the usual summary, the
command prints a line such as

```text
18 meshes placed 30 times, largest 4944 triangles
```

- `Table_2` is an empty node with the position, turn around Y and uniform scale
  of the second table. Its children `Table_2Stone` and `Table_2Glow` show the
  meshes. An empty layer has no child. Groups and patterns add no extra nodes.
- Instances of one model with the same geometry and paint share their meshes,
  named `TableMesh1Stone`, `TableMesh2Stone` and so on. A different accent
  changes the paint, so it needs another mesh.
- Mirrored instances use a mesh with mirrored vertices and corrected winding.
  No node has a negative scale.
- A mesh above the limit is cut into parts such as `Table_1Part1Stone`.
  Disconnected pieces stay whole unless one exceeds the limit by itself. This
  also applies to single models.

Placed nodes match the coordinates in Shapes.json within float32 precision.
Import into Studio was not tested, including whether it keeps shared meshes
as one asset. The limit applies to each mesh. The recipe's triangle budget
still covers the whole scene, and many separate meshes have their own cost.

| Scene | Triangles | Meshes | Placed | Largest mesh | GLB bytes | Export (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Arcade, single model | 1,620 | 1 | 1 | 1,620 | 157,040 | 28 |
| Wayfarer | 10,748 | 15 | 20 | 6,236 | 969,172 | 182 |
| Port | 21,176 | 18 | 30 | 4,944 | 1,920,204 | 371 |
| Cloister | 23,744 | 2 | 12 | 4,016 | 481,372 | 112 |
| District, pairs=4 floors=3 | 55,708 | 14 | 38 | 8,920 | 2,721,568 | 563 |
| Market, inn=8 | 65,452 | 22 | 38 | 7,164 | 6,059,228 | 1,232 |

The same scenes with one mesh per layer had these values.

| Scene | Largest mesh | GLB bytes | Export (ms) |
| --- | ---: | ---: | ---: |
| Arcade, single model | 1,620 | 157,040 | 28 |
| Wayfarer | 10,144 | 1,034,116 | 191 |
| Port | 19,972 | 2,035,160 | 383 |
| Cloister | 23,744 | 2,280,960 | 438 |
| District, pairs=4 floors=3 | 51,724 | 5,350,248 | 1,038 |
| Market, inn=8 | 61,740 | 6,285,664 | 1,230 |

Times are medians on a shared Linux machine with Python 3.13. They cover
triangulation and encoding in memory, not building the recipe. Savings depend
on repetition. The eight inns differ in paint or pitch, so few meshes repeat.

## Supported geometry

Use simple, planar faces without holes. The triangulator projects a polygon
onto its dominant plane and clips ears. Shared vertex indices determine
connectivity. Closed components use signed volume for outward winding.
Open surfaces preserve the seed orientation. Separate coincident vertices
are not welded. Degenerate faces, intersecting polygon edges and edges shared
by more than two faces can fail validation. Check custom generators at export
time even if the basic recipe check succeeds.

Clearly convex quads skip the projection and ear clipping. They give the
same triangles, normals and file bytes as the general path. Thin quads,
straight corners and anything invalid still take the general path.

## Other modes

The default `check` validates the recipe without writing files.
The legacy modes `render`, `export` and `all` continue to use Blender 5.3.
Use `--mode all --blender /path/to/blender` for editable .blend files, FBX
and preview images. Native mode never invokes Blender.

Tests in `tests/test_export.py` run these modes and compare Shapes.json with
native output: triangle count, bounds, triangles per color and palette. They
use the executable in `BLENDER`, or the `bpy` module on Python 3.13, and are
skipped without either. The module needs about 1 GB on disk.

```sh
python -m pip install bpy==5.3.1
python -m unittest discover -s tests -p test_export.py -v
```

The manual Blender export workflow runs the same tests on Linux. Required
checks cover the command line and palette helpers without Blender.

## Reproduce the benchmark

Install the benchmark extra and run `python -m benchmarks.native`.
The arcade and Wayfarer fixtures each have JSON and StudScript sources.
All native artifacts must match byte for byte between formats within a run.
Five timed repetitions follow a warm-up. Generation includes reading the
recipe, building and checking the mesh. Export includes triangulation,
encoding and temporary file writes. Total time is measured independently
for each repetition. Medians need not add up.

A separate run measures peak traced Python allocations with tracemalloc.
This excludes engine memory, previously retained allocations and process
startup. File sizes are bytes on disk. o200k_base counts full source text,
including comments, with LF line endings. Timings are informational.
