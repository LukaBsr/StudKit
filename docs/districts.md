# Districts

```studscript
building Market {
  district low pairs=2 gap=8 width=16 floors=3 pane=violet
  require triangles <= 30000
  require no_degenerate_faces
}
```

Run `python -m studkit examples/districts/market.stud` to check this recipe. It has
four halls, two sidewalks, lamps, benches and a square.

All lengths are in studs. The avenue runs along Z with the square at negative Z.
The walking surface is at Y = 0. Both rows face inward. A district accepts
the usual scene transforms. Its children count toward the 256-instance limit.
Use an explicit triangle budget because even small districts can exceed 5,000.

| Parameter | Default | Range |
| --- | --- | --- |
| pairs | 3 | 1–4 opposing pairs |
| gap | 10 | 6–14 between 18-wide facades |
| width | 20 | 12–28 across the road |
| floors | 2 | 1–3 on alternate lots |
| pane | frost | luminous key on alternate lots |

Numeric district parameters are integers. Lot pitch is 18 + gap. Each side
reserves four studs of sidewalk and sixteen of building depth. The square
adds twenty studs to the road length. The first pair has spires and tables.
For different lots, edit [the expanded scene](../examples/districts/market.explicit.stud).

## Individual pieces

- `hall floors=2 balcony=true` repeats the eaves height per storey. Balconies
  open on the upper front walls. A single floor ignores the balcony option.
  Upper floors are architectural shells without stairwells.
- `road width=12 length=16` accepts widths 4–64 and lengths 4–128.
- `plaza width=16 depth=16` accepts both dimensions in 4–64.
- `stairs width=8 steps=4 rise=0.5 tread=1.5` ascends toward +Z.
- `streetlamp height=8 pane=amber` and `bench width=5` stand at Y = 0.

The meshes are visual geometry. Add `collisions automatic` to the building block
for separate simple boxes. The Market recipe above yields 80: one per road,
sidewalk, square, lamp and bench, and the [hall boxes](halls.md) for each lot.
Upper hall floors have no interior access. `district` components can only be
turned by multiples of 90 degrees when collisions are on. Native exports keep
every building as a [separate mesh](native.md#scenes-and-the-roblox-mesh-limit).
Check performance on target devices.

## Reproduce the comparison

Install the benchmark extra and run `python -m benchmarks.districts` from
the repository root. The [StudScript](../examples/districts/market.stud),
[compact JSON](../examples/districts/market.json) and expanded scene must
match in vertices, faces, materials, palette and report before counting tokens.

| Market, 14 instances and 19,396 triangles | o200k_base tokens |
| --- | ---: |
| District StudScript | 39 |
| Compact JSON | 56 |
| Explicit StudScript placements | 258 |

Counts cover each complete UTF-8 recipe with LF line endings, including its
budget. The expanded fixture lists each placement once without repetition
macros. Source length excludes generator development, conversation and tool output.
