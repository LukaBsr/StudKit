# Desert buildings

Four models form a second family next to the gabled halls. Walls lean inward,
roofs are flat terraces behind parapets, and openings are small and deep.

    python -m studkit examples/desert/bazaar.stud
    python -m studkit examples/desert/bazaar.stud --mode preview

![A market square with stepped houses, a domed hall and a wind tower](desert.png)

```studscript
adobe storeys=3 width=20 shade=true
name Terraces
palette gold=d9b27c light=f4e8d0 brass=b87f52 edge=cfae84 tile=6b432c purple=1f8f93
```

Each recipe in [examples/desert](../examples/desert) has a JSON equivalent.

## Models

| Model | Shape | Parameters |
| --- | --- | --- |
| adobe | Stepped townhouse with roof terraces | storeys, width, wall, accent, pane, stairs, shade |
| dome | Square hall under a hollow pointed dome | width, rise, wall, accent, pane |
| windtower | Slender tower with open slots at the top | height, wall, accent, pane |
| stall | Market counter under striped cloth | width, accent, pane |

| Parameter | Default | Range and meaning |
| --- | --- | --- |
| storeys | 2 | 1 to 3 stepped blocks |
| width, adobe | 18 | 18 to 26 studs, stairs included. Three storeys with stairs need 20. |
| width, dome | 18 | 18 to 28 studs |
| width, stall | 8 | 6 to 14 studs |
| rise | 1 | 0.6 to 1.4, height factor of the dome |
| height | 32 | 24 to 44 studs, top of the tower |
| stairs | true | Outside flight to the first terrace. False widens the house over its place. |
| shade | false | Striped cloth above a terrace |
| wall | gold, dome light | gold, light or brass |
| accent | purple | purple, red, slate, edge, iron or tile |
| pane | amber | Luminous key amber, ember, violet, frost or white |

## Size and access

The front faces +Z and the origin is on the ground. Houses and domed halls are
16 studs deep, so the 18-wide defaults fit the lot of the
[trade buildings](markets.md). Allow 0.7 studs for projecting beams at the front
and rear, and 1.1 studs for the portal of the dome. The base of the tower is
11 by 11 studs.

- Every ground floor has an entrance centered at X = 0. It leaves at least
  5 by 7.5 studs clear above the floor at Y = 0.25, even though the walls lean.
- The adobe flight has 14 steps of 0.75 studs. Start at the front right corner
  and climb toward -Z. The rear landing meets the terrace at Y = 10.5 through a
  gap in the parapet. Doors of the same size open from the upper rooms onto the
  terraces.
- A ladder leads to the terrace at Y = 20 of a three-storey house. The mesh cannot
  be climbed by itself. With `collisions automatic`, the [Studio script](studio.md#ladders)
  adds an invisible TrussPart in front of it.
- The domed room is open up to the crown of the dome. The tower has one ground
  room below a closed shaft. Without stairs the roofs of a house are out of reach.

## Collisions

Write `collisions automatic` in a [building block](interiors.md#pieces-and-collisions)
to add boxes. The bazaar uses them.

| Model | Boxes |
| --- | --- |
| adobe | Floors, walls, parapets, terraces, divan, 14 steps, stair guard and cloth |
| dome | Floor, walls, portal, open roof ring, drum, stepped dome and fountain |
| windtower | Floor, walls, terrace, closed shaft and top |
| stall | Counter, side rails, posts and cloth |

- Walls lean, but boxes stay upright. Each is set at the middle of its layer and
  stays within 0.3 studs of the visible face.
- Square rings follow the drum and dome, up to 1.5 studs outside the curve at
  their corners. The room stays open to Y = 14.4 and into the lower dome.
- Ladders are not in Collisions.json. Only the Studio script makes them climbable.
- The posts of a terrace cloth, beams, corner ornaments, goods, crates
  and jars have no boxes. The way to the upper door is narrow next to the posts.

The tests move a 2 by 5 by 2 stud volume through the entrances, up the flight,
across the terrace and behind the counter. They cover whole-number widths over
the accepted range. The bazaar, the ladder and some other sizes were also
[checked in Studio](studio.md#studio-check). With default settings, the
[camera](studio.md#camera) does not stay inside the buildings.

## Palette

The models use existing material keys, so scenes stay within 16 entries.
Built-in colors work, with yellow walls and purple accents. The examples
override them with a sand palette.

| Key | Example color | Use |
| --- | --- | --- |
| gold | d9b27c | Sand walls, or trim on light walls |
| light | f4e8d0 | Whitewash, trim and cloth |
| brass | b87f52 | Clay base, floors and baskets |
| edge | cfae84 | Roof terraces |
| tile | 6b432c | Beams, lintels, posts and ladders |
| purple | 1f8f93 | Turquoise doors, shutters, cloth and domes |
| red | b8452f | Alternative accent and spices |
| slate, iron | a88a68, 7a5a42 | Paving, lamps and benches next to the houses |
| ink | 2a2024 | Dark interior of the tower slots |

A palette line applies to a whole scene. Medieval models in the same scene take
these colors as well.

## Triangles

Measured with `python -m studkit`. Every model stays within the default budget
of 5,000 at all accepted sizes. A complete scene needs an explicit limit.

| Recipe | Low | High | Max |
| --- | ---: | ---: | ---: |
| adobe storeys=1 | 1,120 | 1,536 | 1,804 |
| adobe | 1,608 | 2,228 | 2,668 |
| adobe storeys=3 width=20 | 2,260 | 3,160 | 3,756 |
| adobe storeys=3 width=26 stairs=false shade=true | 2,584 | 3,940 | 4,988 |
| dome | 1,956 | 2,952 | 3,760 |
| dome width=28 | 2,076 | 3,144 | 4,000 |
| windtower | 1,124 | 1,768 | 2,020 |
| windtower height=44 | 1,316 | 2,248 | 2,500 |
| stall | 492 | 764 | 988 |
| stall width=14 | 688 | 1,024 | 1,312 |

Low keeps the silhouette. High adds shutters, sills, rugs and jars. Max adds
window lattices, more beams and smoother curves.

The [bazaar](../examples/desert/bazaar.stud) places 16 instances with the
ordinary scene directives and has 14,436 triangles.
