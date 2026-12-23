# Generate a complete hall

One `hall` model generates a ground floor, walls with separate window and doorway openings, glazing, entry trim, a pitched roof and optional furniture. The front faces +Z. One unit is one stud. The origin is at ground level under the center of the building.

    python -m studkit examples/hall.stud
    python -m studkit examples/halls/study.stud --mode all --blender "/path/to/blender"
    python -m studkit examples/halls/market.json --variant Library

Both JSON and StudScript work in the existing single-model, group and family pipelines. A single-model example follows.

```text
hall depth=18 pitch=0.9 spire=true furnished=true
budget 8000
```

| Argument | Default | Range and meaning |
| --- | --- | --- |
| bays | 3 | 3, 5 or 7 front bays. Each adds six studs of width. |
| depth | 16 | 12 to 32 studs |
| eaves | 12 | 10 to 18 studs above ground |
| pitch | 1 | 0.6 to 1.5 units of rise per unit of horizontal run |
| spire | false | Add a roof ornament |
| furnished | false | Add side benches and a study table with a map |
| pane | amber | Window color from the luminous palette keys amber, ember, violet, frost or white |

Use low, high or max after hall to select a detail level. Large footprints, furniture and the spire increase triangle counts. Use the CLI to check the actual count before export. The default budget of 5,000 triangles is unchanged. Set an explicit budget when appropriate.

## Detail and geometry

![A five-bay library with two freestanding columns](library.png)

The three-bay default without a spire or furniture uses 2,128 triangles on low, 3,392 on high and 3,816 on max. The pictured Library variant has five bays, two additional columns and 4,440 triangles. Run `python -m benchmarks.halls` for the [source comparison](tokens.md) on the furnished study.

## Real openings and collisions

The floor surface is 0.25 studs above ground. The central opening is five studs wide and 7.5 studs high above the surface. The front half of the hall leaves that central path clear. Account for the roof overhang and foundation beyond the nominal footprint.

The exported meshes are visual geometry. A single box collider around the hall blocks the entrance. Disable collisions on the visual meshes in Studio and create invisible boxes from the generated file instead.

```studscript
building Hall {
  hall furnished=true
  collisions automatic
}
```

- Each storey has a floor box. Side and rear walls are one box each over the full height. Two boxes and one lintel per doorway leave the 5 by 7.5 stud opening clear. Windows are solid.
- With `balcony=true` the upper doorways open onto a deck enclosed by three guard boxes. Without it the upper front wall is closed.
- The roof is a stack of solid layers, each at most four studs tall. The lowest layer covers the walls completely, so no gap opens above them. Layer edges can stand up to four studs above the visible slope. The attic is solid and the roof overhang has no box.
- The spire, study table and side benches use one bounding box each. Pilasters, sills and other trim have none.

The default hall has 10 boxes. Three storeys with balconies have 22. The largest single-storey roof, seven bays at pitch 1.5, brings the total to 15.

The tests move a 2 by 5 by 2 stud volume through the doorways of these boxes. They do not simulate a Roblox avatar. Check passage with a character in Studio. Scripts, NPCs, trading interactions and gameplay are separate from the model. Upper floors have no stairs between them.
