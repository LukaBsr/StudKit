# Furnished interiors

From the repository root, run `python -m studkit examples/inns/wayfarer.stud`.
Set BLENDER to a local Blender executable and add `--mode all` for the
editable scene, preview, FBX, palette, shape data and collision file.

```studscript
building Wayfarer {
  inn low floors=2 pane=frost
  interior tavern
  furniture medieval
  bedrooms 2
  stairs automatic
  collisions automatic
  seed 17
  require triangles <= 20000
  require no_degenerate_faces
}
```

[JSON equivalent](../examples/inns/wayfarer.json) | [Explicit placements](../examples/inns/wayfarer.explicit.stud)

## Floor plan

An inn with a tavern interior occupies a 30 by 26 stud footprint facing +Z.
Allow extra space for trim and roof overhangs. The ground floor has a bar,
three tables and six chairs. Start at X=10.5, Z=-7 and walk toward +Z to
climb the 16 steps. Upstairs, the corridor serves one to three rooms
(default three), each with a four-stud opening. The seed (0 through
4294967295) changes fabric colors and bed placement. The default is zero.

Write interior directives after a single inn in a building block. The
parser supplies a 40,000 triangle budget if omitted for this shorthand.
A plain inn without an interior keeps the compact 0.7 layout. Scene
components also support `shop interior=retail`, `forge interior=workshop`
and `tower interior=guard` with optional seed. Those compact layouts
add stock, storage or guard furnishings, which get their own boxes.

## Pieces and collisions

Use table, chair, shelf, bed, barrel or counter as individual components.
Each has a centered base at Y=0, faces +Z and accepts an accent palette key.
The lodge component provides the large inn shell with stairs and partitions.

The optional directive `collisions automatic` works in building, scene and
district blocks. In JSON scenes write `"collisions":"automatic"` next to
parts. Single-model recipes do not accept it, so wrap the model in a
building block. Scale, translation, mirrors and quarter turns propagate to
boxes. Use a separate output directory per recipe to avoid stale exports.

| Component | Boxes |
| --- | --- |
| hall, inn, forge, shop, tower | Floors, walls, open doorways, roof, counters and other large furnishings. See the [hall](halls.md) and [market](markets.md) guides |
| tavern, lodge | Walls, floors, stairs, rails and partitions |
| stairs | One box per step |
| arch, arcade | One box per pier and one beam above the openings |
| adobe, dome, windtower, stall | Walls, openings, terraces and outside steps. See the [desert guide](desert.md#collisions) |
| road, plaza, bench, streetlamp, column, window, block, solid | One bounding box |
| the six furnishings | One bounding box |
| district, market | The boxes of every expanded component |

Windows are solid. Curved arch corners stay open above the piers. A solid
with a boolean `op` and models from a local pack raise an error that names
the model, because a bounding box could close their openings. This includes a
pack model that replaces a built-in one, even inside a furnished trade, market
or district, since the built-in boxes would not follow its shape.
Boxes stay axis-aligned, so any turn that is not a multiple of 90 degrees is
rejected. This includes radial layouts other than one, two or four copies.

In a block, `stairs automatic` is the interior directive of a single inn. With
a detail, a parameter or a transform, `stairs` is the component, as in
`stairs width=6 at 0 0 14`. A line with only `stairs` places the component too,
except right after a single inn, where it is refused as ambiguous.

Read Collisions.json as an array of name, center and size records. Values
are XYZ triples in local Y-up studs. In Studio, disable collision on visual
meshes and create anchored transparent Parts under the same pivot using
the indicated sizes and center offsets. The [Studio script](studio.md) does
this for an imported GLB. Verify clearances with your game's avatar. Furniture uses bounding boxes. Chairs are decorative, not Seat objects.

## Reproduce the benchmark

Install the benchmark extra and run `python -m benchmarks.inns`.
The complete Wayfarer recipes match in geometry, materials, collisions and
report. Source counts use o200k_base and LF line endings. They exclude
development, chat history and tool output.

| Source | Tokens |
| --- | ---: |
| StudScript | 58 |
| Compact JSON | 77 |
| Explicit StudScript placements | 337 |

The explicit recipe shares the same lodge and furniture primitives. It
spells out each placement. Wayfarer has 10,748 triangles, 7,004 vertices
and 59 boxes. The 214,440 byte estimate assumes 12 bytes per XYZ vertex,
12 per triangle for three 32-bit indices and 24 per box for six floats.
It excludes normals, UVs, textures, materials, metadata and engine overhead.
Measure runtime memory separately on your target devices.
