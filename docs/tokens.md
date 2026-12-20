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

## StudScript 0.2

Run `python -m benchmarks.formats` after installing the benchmark extra. Counts include the final LF. Each comparison checks complete JSON and StudScript build outputs and verifies Python mesh layers against them.

| Model | Triangles | JSON | StudScript | Python call | Python with budget validation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Two bays, high | 1,620 | 13 | 5 | 8 | 17 |
| Five bays, max | 4,956 | 17 | 6 | 8 | 17 |
| Courtyard, four five-bay galleries at max | 19,824 | 21 | 11 | 7 | 16 |

The compact Python call uses positional arguments, unlike the named call above. It assumes an existing builder and skips the explicit budget check. All three formats reuse the same generators. The courtyard is a benchmark pack with a 20,000-triangle allowance. The ordinary 5,000-triangle default is unchanged.

    python -m studkit benchmarks/court.stud --pack benchmarks/courtyard.py
    python -m studkit benchmarks/court.json --pack benchmarks/courtyard.py

The two-line recipe saves 10 tokens per courtyard versus compact JSON (47.6%). If the courtyard function must also be written, its 118 tokens bring the illustrative first-use totals to 129 and 139 (7.2% saved). These figures assume the arcade already exists and exclude the shared imports, pack registration, runtime and session overhead. A larger mesh alone does not increase savings. A new component can dominate the cost until it is reused.

## Composition in 0.3

Run `python -m benchmarks.scenes` to compare the same 12-instance cloister at 23,744 triangles. It verifies all geometry, materials and reported bounds before counting UTF-8 source with LF endings and o200k_base.

| Source | Tokens |
| --- | ---: |
| StudScript with repetitions, as formatted | 146 |
| Compact JSON with repetitions | 199 |
| Compact JSON with individual placements | 319 |

This example saves 26.6% against JSON using the same repetition feature and 54.2% against expanded placements. These are source lengths for an existing library. The explicit 24,000-triangle allowance is for a benchmark fixture, not a mobile performance recommendation.

## Building families in 0.4

Run `python -m benchmarks.families` from the repository root with the benchmark extra installed. The [public fixture](../examples/families/pavilion.stud) uses one base and three variants, including a variant of another variant. Each standalone control retains the same group and pattern features. The comparison isolates sharing, rather than expanding every mesh.

| Member | Triangles | StudScript block | Standalone StudScript | Standalone JSON |
| --- | ---: | ---: | ---: | ---: |
| Pavilion | 6,480 | 58 | 49 | 62 |
| Bronze | 6,480 | 19 | 62 | 79 |
| Moon | 6,792 | 43 | 77 | 96 |
| Winter | 12,840 | 46 | 103 | 130 |

The complete StudScript source takes 166 tokens versus 291 across four independent files (43.0% fewer). The same family takes 232 tokens in compact JSON versus 367 in separate JSON files. The base costs nine extra tokens. Bronze recovers that cost.

Counts use o200k_base, LF, the checked-in StudScript layout and compact JSON. The CLI flags and shared generator code are excluded. The family total is counted as a single string. Before counting, the benchmark builds every member from the shared and independent inputs in both formats and checks exact output equality, including coordinates, faces, materials, palette and report. This measures recipe text length only. Savings depend on how much the variants share.

## Complete hall in 0.5

Run `python -m benchmarks.halls` with the benchmark extra installed. The [furnished study](../examples/halls/study.stud) uses a pitched roof with a spire and contains 4,008 triangles.

| Description | o200k_base tokens |
| --- | ---: |
| StudScript with explicit budget | 20 |
| Compact JSON with explicit budget | 31 |
| Python call to the existing hall generator | 21 |
| Python function assembling the same components | 72 |

Both recipe formats go through identical validation. The Python snippets assume an existing builder, imports and a separate budget check. Before counting, the benchmark compares the JSON and StudScript results and the exact coordinates, polygons and paint assignments of both Python paths. Counts include the final LF and exclude the shared component implementation, tool calls, rendering and session overhead.
