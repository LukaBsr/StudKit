# Market districts

Run `python -m studkit examples/markets/port.stud` from the repository root.
The same port is available in [JSON](../examples/markets/port.json) and as
[explicit placements](../examples/markets/port.explicit.stud).

```studscript
district Port {
  seed 17
  theme harbor
  inn 1
  forge 1
  shop 3
  tower 1
  variation high
  detail low
  require triangles <= 45000
  require no_degenerate_faces
}
```

## Shape the avenue

- Give each trade a nonnegative integer count. Omitted trades have count zero.
  Use 1 to 8 buildings total. With an odd count, the last right-hand lot is open.
- Choose an integer seed from 0 to 4294967295. The default is 0. Layout uses
  a local generator. Keep the recipe and StudKit version fixed for repeatability.
- Choose `dark_fantasy` (default), `harbor` or `autumn` for the accent, glass and
  streetlamp colors. Set `variation low` for a shared finish or `high` (default)
  to vary the roof pitch, glazing, accents and shop framing across lots.
  The separate detail setting controls geometry density.
- The [district](districts.md) lot rules apply with defaults of 6 studs between
  buildings and 20 across the road. Set gap (6-14) and width (12-28) as integers.
- A district block expands to a scene with one market part and a default
  100,000 triangle ceiling. Set your own requirement for the target device.
  Use `market low inn=1 shop=2 seed=17 at 0 0 40 rotate 90` inside a building
  block to position it. The enclosing scene budget applies to all children.
  Existing `district pairs=...` components still produce the original hall layout.

## Customize one trade

```studscript
shop high awning=true timber=true accent=purple pane=frost pitch=0.9
budget 6000
```

Use inn, forge, shop or tower on an 18 by 16 stud lot facing +Z.
The inn includes a staircase and balcony, the forge has a hearth and anvil,
the shop has a display counter, and the tower has a raised crown.
Signs default on. The awning, timber and chimney switches default off for
individual trades. Choose red, purple, slate, tile, iron, brass, gold, edge
or ink for the accent. Pane takes a luminous palette key. Pitch accepts 0.6-1.5.
Standalone trades default to a 10,000 triangle budget.

## Collisions

Add `collisions automatic` to a district or building block. Trades follow the
[hall rules](halls.md) for floors, walls, doorways and roofs, with one box for
each large furnishing.

| Trade | Boxes | Beyond the hall shell |
| --- | ---: | --- |
| inn | 40 | 16 steps, gallery with a stairwell opening, balcony, guards, bar and two tables |
| forge | 10 | Anvil and hearth. The hipped roof is one slab |
| shop | 13 | Counter and two stock shelves |
| tower | 12 | Brazier, shaft, crown and spire. The hipped roof is one slab |

An awning or chimney adds one box. Signs, timber and the shop's window ledges
have none. Stools share the box of their inn table. The guard along the inn
stairwell stops at the top step, which leaves 2.5 studs to step onto the
gallery instead of the two studs between the visible rail and the rear wall.
The Port recipe yields 116 boxes when the directive is added.

The tests walk a 2 by 5 by 2 stud volume through every trade entrance, up the
inn stairs and onto its balcony. Test stairs and clearances again in Studio.

## Exported meshes

Each building, road and lamp is a separate node in the native GLB. Lots share a
mesh only when trade, pitch, trim and paint all match. Eight inns store 22
meshes in 6.1 MB with `variation high` and 8 meshes in 0.9 MB with
`variation low`. The largest has 7,164 triangles, below the
[Roblox limit](native.md#scenes-and-the-roblox-mesh-limit) of 20,000.

## Source length

Install the benchmark extra and run `python -m benchmarks.markets`. The three
complete recipes must match in geometry, materials and report before counting
tokens with o200k_base. Port has 18 instances and 21,176 triangles.

| Recipe | Tokens |
| --- | ---: |
| District block | 56 |
| Compact JSON | 63 |
| Explicit StudScript placements | 357 |

The explicit fixture lists each placement once. Counts include the full source
with LF line endings and exclude generator development and conversation costs.
