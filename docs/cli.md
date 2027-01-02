# Command line

`studkit` checks a recipe, exports it or opens it in a browser. `python -m studkit` is
the same command from a checkout.

```sh
studkit examples/inns/wayfarer.stud
studkit examples/inns/wayfarer.stud --mode native
```

This page is part of the [compatibility policy](compatibility.md).

## Options

| Option | Meaning |
| --- | --- |
| `recipe` | A StudScript file ending in `.stud`, a JSON file, or a StudKit `.glb` for a preview |
| `--mode MODE` | One of the modes below, `check` by default |
| `--out FOLDER` | Where the folder of the model goes, `build` by default |
| `--variant NAME` | One member of a [family](families.md). Without it, the base is built |
| `--pack FILE` | A trusted Python [pack](recipes.md#local-packs). Every mode runs its code, including `check` |
| `--trim-hidden` | Leave [hidden faces](native.md#leave-out-hidden-faces) out of the GLB, for `native` and `preview` |
| `--no-open` | Write the preview without opening a browser |
| `--models [MODEL]` | List the [models](catalog.md), or the parameters of one. It takes no recipe and accepts `--pack` |
| `--blender FILE` | The Blender executable for the Blender modes. The `BLENDER` variable is the default |
| `--rust-worker FILE` | The experimental [worker](rust.md), for `native` and `preview` |
| `--help` | Show the options |

Write option names in full. Shortened names such as `--var` can stop working when an
option is added.

## Files

Each model has its own folder in `--out`. NAME is the `name` of the recipe, the name of
the chosen variant, or the model when a recipe has no name. For a GLB it is the file name
without its ending.

| Mode | Files in NAME/ |
| --- | --- |
| `check` | None. Nothing is written |
| `native` | `NAME.glb`, `Shapes.json` and `Palette.png` |
| `native` with `collisions automatic` | Also `Collisions.json` and `NAME.studio.luau` |
| `preview` | `NAME.html` |
| `render`, `export`, `all` | Files written by Blender, without a guarantee |

`--trim-hidden` changes the GLB and the preview, not the list of files.

A `native` export replaces its earlier files. Without `collisions automatic` it also
removes `Collisions.json` and `NAME.studio.luau` of an earlier export, because they no
longer match. It leaves every other file in the folder alone.

The [guide to names and files](files.md) describes what is inside them.

When a recipe or an option is refused, nothing is written or removed.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Success |
| 2 | The recipe, an option, or a file to read or write was refused. The error output says why |
| 1 | Something outside the recipe failed, such as the code of a pack or Blender |

Results go to the standard output and errors to the error output. Their text can change,
so use the exit code and the files in a script.
