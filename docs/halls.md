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

The exported meshes are visual geometry. A single box collider around the hall blocks the entrance. Disable collisions on the visual meshes in Studio. Use simple invisible boxes for the floor, rear and side walls, each side of the entrance, lintel and furniture. Place the front boxes outside the interval from -2.5 to +2.5 in local X. Center the lintel above Y = 7.75. Apply the same transform as the building.

Check passage with a character in Studio. Scripts, NPCs, trading interactions and gameplay are separate from the model. The generator builds a single storey.
