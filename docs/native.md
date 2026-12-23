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

Each occupied layer has its own mesh. Glow uses an emissive texture.
Shapes retain the two layer slots even when one is empty. Shape triangles
store three one-based vertex indices and a one-based palette index.
Palette entries start in the lower left. Native shape positions retain
Python precision. Exact face order and diagonals may differ from Blender.

The GLB preserves the numeric coordinates of a stud. Viewers may interpret
one unit as a meter. Check import scale before attaching collision boxes.
The GLB contains visual layers only. Collision boxes remain in the companion
file. Attach them in Studio with the [generated script](studio.md), which
checks scale and alignment. Use fresh output directories when switching recipes or modes.

## Supported geometry

Use simple, planar faces without holes. The triangulator projects a polygon
onto its dominant plane and clips ears. Shared vertex indices determine
connectivity. Closed components use signed volume for outward winding.
Open surfaces preserve the seed orientation. Separate coincident vertices
are not welded. Degenerate faces, intersecting polygon edges and edges shared
by more than two faces can fail validation. Check custom generators at export
time even if the basic recipe check succeeds.

## Other modes

The default `check` validates the recipe without writing files.
The legacy modes `render`, `export` and `all` continue to use Blender 5.3.
Use `--mode all --blender /path/to/blender` for editable .blend files, FBX
and preview images. Native mode never invokes Blender.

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
