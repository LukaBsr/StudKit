# How many tokens does an arcade take?

Run from the root of the checkout in a virtual environment.

    python -m pip install -e ".[benchmark]"
    python -m benchmarks.tokens

The first run may download a tokenizer vocabulary. The benchmark uses tiktoken 0.14.0, o200k_base and LF line endings. It compares all vertex positions, polygon indices and material keys in both layers before counting. Each path builds the same two-bay arcade at high detail, with 1,620 triangles.

| Source payload | Tokens |
| --- | ---: |
| [Fixed assembly function](../benchmarks/direct.py) | 312 |
| [Reusable arcade function](../studkit/architecture.py) | 431 |
| [Complete JSON recipe](../examples/arcade.json) | 13 |
| Existing Python call `arcade(b, 1, bays=2)` | 11 |

Writing the reusable function and first recipe costs 444 source tokens, 42.3% more than the fixed assembly. Once the function exists, a complete recipe uses 95.8% fewer tokens than writing the fixed assembly again. An existing Python call is two tokens shorter than JSON. Changing only a number in either representation could be cheaper still.

All paths assume the same pier, ring, trim and geometry helpers. Function counts include their definitions but exclude module imports. These figures exclude the CLI, shared implementation, prompts, tool calls, debugging and rendering. They measure text length. They cannot establish actual session cost or savings across unrelated objects.
