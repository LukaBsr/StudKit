# Solid modeling

A solid uses stud-space coordinates, a center at (x, y, z) and outside dimensions w, h and d. The default is a two-stud cube at the origin. Plain and beveled boxes work with Python alone.

```text
solid w=6 h=4 d=1 material=iron bevel=0.2 segments=2
```

Choose a radius from zero up to, but excluding, half the shortest side. Use one segment for a chamfer or two through eight for a rounded edge. A plain box uses 12 triangles. For positive radii the count is 12 + 24s + 8s² for s segments. The outside dimensions stay fixed.

## Cut and combine

Install the optional backend with `python -m pip install ".[solids]"` in the checkout. The extra uses Manifold and NumPy. Both Python and Rust export paths consume the resulting geometry. Construction stays in Python and Manifold.

```sh
studkit examples/solids/carved.stud --mode preview
```

```text
solid w=6 h=4 d=1 material=iron bevel=0.2 segments=2 op=difference tool_w=4 tool_h=2 tool_material=brass tool_bevel=0.3 tool_segments=3
name Carved
budget 200
```

A recipe takes one operation. Use union for combined volume, difference to remove the tool from the base, or intersection for their overlap. Prefix any box parameter with tool_ to specify the second box. It defaults to a centered 1 × 1 × 3 box in edge material. Positions use the same local coordinate system. JSON uses model "solid" and the same keys inside params.

For several operations use a trusted Python pack. The following function adds a recessed plate to a Build instance.

```python
from studkit.solids import boolean, box, emit


def plate(build, detail):
    body = box((0, 0, 0), (6, 4, 1), "iron", bevel=0.15)
    for x in (-1, 1):
        slot = box((x, 0, 0.5), (0.5, 2, 0.5), "brass")
        body = boolean("difference", body, slot)
    emit(build, body, budget=300)


MODELS = {"plate": plate}
```

Exposed faces retain their source material. New walls in a cut take the tool material. Validate before splitting solid and emissive layers. The optional emit budget applies to that solid. The recipe budget checks the complete model. Triangle counts can grow rapidly with repeated cuts.

Use closed solids with finite points, valid indexed faces and one material per face. Keep cuts open to the exterior. Empty results and sealed internal cavities are rejected because the native exporter orients each disconnected shell outward. Avoid nearly coincident faces and cuts that meet at a single edge. Bevels are applied to box inputs before combining them. Arbitrary mesh edge selection and automatic collision proxies for cutouts are outside this prototype.

## Reproduce the comparison

Install `.[solids,benchmark]` and run `python -m benchmarks.solids --out build/comparison`. Add the capture extra and `--browser PATH_TO_CHROMIUM` for paired 1600 × 1200 PNGs. Each model also gets a standalone HTML viewer.

| Public example | Triangles | GLB bytes | StudScript tokens | Compact JSON tokens | Build ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plain | 12 | 2,588 | 16 | 28 | 0.376 |
| Carved | 160 | 16,804 | 52 | 72 | 18.469 |

Local Windows run with Python 3.13 and Manifold 3.5.5. Times are medians of five warm builds excluding parsing, export and rendering. Token counts use o200k_base on stripped StudScript and its compact JSON equivalent, including the model name. The benchmark checks matching exported bytes. Counts exclude the implementation, prompts and generated files. The carved example uses 28% fewer input tokens in StudScript than in compact JSON, while adding geometric detail increases the cost of both descriptions.
