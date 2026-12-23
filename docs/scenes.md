# Building scenes in StudScript 0.3

A scene combines models into one export with one shared palette. Each instance keeps its own solid and glow meshes, and equal instances share them. Use `building` or `scene` followed by a name and a brace. The closing brace goes on its own line.

```text
building Gate {
  detail high
  repeat 2 step 8 0 0 column at -4 0 0
  arch at 0 0 0 rotate 180 scale 1.1
  require triangles <= 2000
  require materials <= 8
  require no_degenerate_faces
}
```

Try the [cloister](../examples/cloister.stud) or its [JSON equivalent](../examples/cloister.json).

    python -m studkit examples/cloister.stud
    python -m studkit examples/cloister.json --mode all --blender "/path/to/blender"

## Placement

Start each model line with its usual key, parameters and optional detail. Add any of these modifiers once, in any order. The transform always applies positive uniform scale, then rotation around local Y in degrees, then translation in studs. Positive 90 degrees turns +Z toward +X.

| Modifier | Default | Meaning |
| --- | --- | --- |
| scale S | 1 | Uniform size factor |
| rotate A | 0 | Yaw about model origin |
| at X Y Z | 0 0 0 | Position of the origin |
| repeat N step X Y Z | 1 instance | Prefix before the model. Offset in scene axes per copy, starting at zero |

Scenes support up to 256 total instances. Multiple copies need a nonzero step. The scene detail defaults to high. An individual model may override it. Use one palette line for the scene. Packs use the same trusted Python interface as 0.2. Each row generates its own child geometry once, then copies the transformed vertices for checks and shape data. The GLB stores [one node per instance](native.md#scenes-and-the-roblox-mesh-limit). Use [nested groups](families.md) to compose placements. Arbitrary expressions are unsupported.

## Checks

A successful build reports instance count, triangles, distinct used palette keys and min/max XYZ bounds. A failed requirement stops the build before export.

- `require triangles <= 5000` sets the inclusive global triangle budget. The default is 5,000. Larger scenes need an explicit limit.
- `require materials <= 8` counts used paint keys across both layers. The shared palette still allows 16 entries.
- `require symmetry x` checks reflection across x=0, including vertex multiplicities rounded to six decimals. Choose x, y or z. This checks positions only. It ignores faces and colors.
- `require no_degenerate_faces` checks a triangle fan from the first vertex of each polygon. Each triangle must exceed 1e-12 square studs in area.

These are checks on generated geometry before Blender triangulation. Inspect exported assets for collisions, intersections and visual quality separately.

## JSON schema by example

```json
{"name":"Pair","parts":[{"model":"block","repeat":2,"step":[4,0,0],"at":[-2,0,0]}],"require":{"triangles":24,"materials":1,"symmetry":"x","no_degenerate_faces":true}}
```

Existing single-model JSON and StudScript recipes retain their original budget field and CLI behavior.
