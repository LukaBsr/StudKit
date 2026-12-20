# StudScript 0.2

StudScript describes a single model using the same build pipeline as JSON. The first instruction selects a model. Following lines can set its name, triangle budget and colors.

```text
# Five bays, maximum detail
arcade 5 max
name Gallery
budget 5000
palette slate=806954 gold=ffcc00
```

Save as Gallery.stud, then run

    python -m studkit Gallery.stud
    python -m studkit Gallery.stud --mode all --blender "/path/to/blender"

The check prints `Gallery 4956 triangles`. Render and export modes use the same output layout as [JSON](recipes.md).

## Syntax

- Begin with a model key. Use low, high or max for detail. Omitting it selects high.
- For arcade, use a positional bay count from 1 to 5 or write `arcade bays=5 max`. Other arguments are named key=value pairs on the same line.
- Use one directive per line. A name starts with an ASCII letter and contains up to 48 letters, digits or underscores. The budget is a positive integer, default 5000. Supply six-digit RGB values without a hash on a single palette line.
- Blank lines and lines starting with # are ignored. Duplicate arguments and repeated directives are errors. Parser diagnostics include the input line.
- A file describes one recipe. Loops, expressions, imports and scene composition are outside this version.

## Compatibility

Only a .stud extension selects StudScript, case-insensitively. Existing JSON files and command flags continue to work. A UTF-8 byte order mark is accepted. A recipe never executes Python expressions. Passing --pack explicitly loads a trusted local Python file, including during validation.

The following recipes describe identical geometry.

```text
arcade 5 max
```

```json
{"model":"arcade","params":{"bays":5},"detail":"max"}
```
