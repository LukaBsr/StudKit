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

The [guide to names and files](files.md) describes each name and field.

A single model has one Stone mesh and one Glow mesh per glow color. A scene keeps its
instances apart, as described below. Glow uses an emissive texture. Shapes hold the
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
23 meshes placed 35 times, largest 4944 triangles
```

- `Table_2` is an empty node with the position, turn around Y and uniform scale
  of the second table. Its children `Table_2Stone` and `Table_2Glow` show the
  meshes. An empty layer has no child. Groups and patterns add no extra nodes.
- Instances of one model with the same geometry and paint share their meshes,
  named `TableMesh1Stone`, `TableMesh2Stone` and so on. A different accent
  changes the paint, so it needs another mesh.
- Glow colors never share a mesh, because Studio lights a mesh as a whole. A model
  with one color keeps the plain name, such as `StreetlampMesh1Glow`. With several,
  the palette key comes first, as in `HallMesh1AmberGlow` and `HallMesh1VioletGlow`.
- Mirrored instances use a mesh with mirrored vertices and corrected winding.
  No node has a negative scale.
- A mesh above the limit is cut into parts such as `Table_1Part1Stone`.
  Disconnected pieces stay whole unless one exceeds the limit by itself. This
  also applies to single models.

Placed nodes match the coordinates in Shapes.json within float32 precision.
Studio 0.751 imported Wayfarer from version 0.16.0 as 20 MeshParts with 20 different
MeshIds, so it did not keep shared meshes as one asset. The limit applies to each mesh. The
recipe's triangle budget still covers the whole scene, and many separate meshes
have their own cost.

| Scene | Triangles | Meshes | Placed | Largest mesh | GLB bytes | Export (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Arcade, single model | 1,620 | 1 | 1 | 1,620 | 157,040 | 28 |
| Wayfarer | 10,748 | 17 | 22 | 6,236 | 970,420 | 182 |
| Port | 21,176 | 23 | 35 | 4,944 | 1,923,336 | 371 |
| Cloister | 23,744 | 2 | 12 | 4,016 | 481,372 | 112 |
| District, pairs=4 floors=3 | 55,708 | 20 | 50 | 8,920 | 2,725,572 | 563 |
| Market, inn=8 | 65,452 | 33 | 49 | 7,164 | 6,066,000 | 1,232 |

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
Both tables predate the direct path for convex quads described below. In a
later run on five examples, that path cut the median time to prepare meshes
from 22 to 8 ms for the arcade and from 288 to 126 ms for Port.

## Leave out hidden faces

Models are built from solid parts that overlap and touch. Many of their faces
lie inside other parts. `--trim-hidden` leaves these out of the GLB:

```sh
python -m studkit examples/inns/wayfarer.stud --mode native --out build --trim-hidden
```

One extra line reports the result, here
`hidden faces removed, 7914 of 10748 triangles left`. Preview mode accepts the
flag too. In Python, pass `trim_hidden=True` to `artifacts` or `model_glb`. The
MCP tools always export every face.

A triangle goes only if convex solids cover all of it, alone or together.
The test cuts the triangle along the planes of each solid and needs nothing to
be left, within 1e-9 studs. It does not sample points.

- Only closed, convex Stone parts hide anything. Walls cut from one piece with
  openings, arches made as one part and open surfaces hide nothing. The desert
  buildings use such walls and gain less.
- Glow parts can be hidden but hide nothing, so making them transparent or
  switching them off opens no hole.
- Where two solids touch, the covered faces go on both sides. Faces that lie
  in one plane and point the same way all stay.
- Partly hidden triangles stay whole. Nothing is cut and no vertex moves.
- Each unique mesh is trimmed alone. Its instances keep sharing it, and faces
  covered by another instance stay. Splitting at the Roblox limit comes after.
- Every mesh keeps its exact bounds. This can keep up to six hidden triangles
  in a mesh, for example in a lamp enclosed by stone. The Studio script is the
  same with and without the flag.

Shapes.json, the recipe's triangle count and its budget still cover all faces.

**Export without the flag if you will take the model apart.** The missing faces
leave holes when you move, resize or delete parts, make stone transparent, or
place the camera inside a wall. A closed part counts as solid, even if it was
meant as a hollow room.

| Example | Triangles | Trimmed | Removed | GLB bytes | Trimmed GLB | Export (ms) | Trimmed (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Arcade | 1,620 | 1,141 | 30% | 157,040 | 111,056 | 13 | 51 |
| Hall | 3,392 | 2,418 | 29% | 328,520 | 235,016 | 28 | 111 |
| Wayfarer | 10,748 | 7,914 | 26% | 970,420 | 711,600 | 83 | 287 |
| Port | 21,176 | 15,240 | 28% | 1,923,336 | 1,367,104 | 175 | 574 |
| Cloister | 23,744 | 16,320 | 31% | 481,372 | 329,304 | 40 | 180 |
| Adobe | 3,340 | 2,996 | 10% | 322,912 | 289,888 | 27 | 71 |
| Bazaar | 14,436 | 12,503 | 13% | 1,303,840 | 1,128,628 | 112 | 276 |
| Market, inn=8 | 65,452 | 47,734 | 27% | 6,066,000 | 4,397,508 | 607 | 2,252 |

Triangles count every placed instance. Times are medians in memory on a shared
Linux machine with Python 3.13 and are not comparable with the tables above.

Ray casts from random points outside and between the parts never met a removed
face first, in the examples and in 3,600 random arrangements of solids.
Renders in the offline viewer are not pixel identical. In 1,304 views of all
models and examples, up to 1.2% of the pixels in a view differ. They lie where
a hidden face meets a visible edge, or lies closer behind one than the
renderer can separate. Rays through a sample of these pixels also met a
remaining face first. The result was not imported into Studio.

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
