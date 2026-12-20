# Building families in StudScript 0.4

Use one file to describe a reusable building and named variants. A family exports one member per invocation. Without a selector the CLI builds the base.

```text
building Gate {
  let gap=3 height=1
  mirror x column at $gap 0 0 scale $height
  arch
  require triangles <= 5000
}
variant Copper extends Gate {
  let gap=4
  palette slate=724d39
}
variant Courtyard extends Copper {
  radial 4 group {
    window at 0 0 9
  }
}
```

Try the supplied [pavilion family](../examples/families/pavilion.stud) or [equivalent JSON](../examples/families/pavilion.json).

    python -m studkit examples/families/pavilion.stud
    python -m studkit examples/families/pavilion.stud --variant Moon
    python -m studkit examples/families/pavilion.json --variant Winter --mode all

The selected name determines the output directory. Set BLENDER to a Blender 5.3 executable for rendering and export. Use a fresh --out folder to preserve earlier builds.

## Variables

Declare scene-wide scalars with `let width=3 factor=0.8`. Reference them as complete values, for example `arcade bays=$width scale $factor`. References are substituted after inheritance, so a child's overrides affect the parent's placements. Use literals for names, keys, model identifiers and palette hex codes. Bindings cannot reference each other. Expressions, imports and arbitrary Python are unsupported.

## Inheritance

- One base comes first. Each variant names one parent in this document. Forward references work. Duplicate names, missing parents and cycles are errors.
- Ancestor parts come first. New parts append in source order. Change placement or model parameters in inherited parts through variables.
- The closest definition wins for each variable, palette key and requirement. Detail replaces the scene default. A variant may intentionally change its triangle budget.
- JSON uses a base scene object and a variants array. A child has a name, extends and optional overrides. JSON references are strings such as "$width". See the linked example for the complete structure.

## Groups and patterns

A group contains model lines or more groups. Transforms apply in the group's local coordinates before placement in its parent. Keep let, palette, detail and require outside groups.

- `group at 2 0 0 rotate 45 scale 2 {` transforms its contents together.
- `mirror x` and `mirror z` keep the original and reflect a copy across the chosen parent coordinate's zero plane. Reflection reverses face winding to keep normals oriented. Objects on the plane may overlap.
- `radial 4` rotates four copies around the parent Y axis at 90-degree intervals. Move the child off the origin to give the array a radius.
- Use one pattern per line. Nest groups to combine linear, radial and mirrored layouts. Limit nesting to eight groups and 256 expanded model instances per scene.

The scene report measures all expanded copies. These are geometry checks, not collision or mobile frame-rate tests.
