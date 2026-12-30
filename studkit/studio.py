"""Write a Studio script that attaches collision boxes to an imported model."""

import argparse
import math
from numbers import Real
from pathlib import Path


def _string(value):
    """Quote text for Luau. Escape every byte that is not a plain character."""
    if not isinstance(value, str) or not value:
        raise ValueError("expected a nonempty name")
    return '"%s"' % "".join(
        chr(byte) if chr(byte).isalnum() and byte < 128 else f"\\{byte:03d}"
        for byte in value.encode("utf-8")
    )


def _number(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, Real)
        or not math.isfinite(value)
    ):
        raise ValueError("expected finite collision and mesh coordinates")
    value = round(float(value), 6) + 0.0
    return repr(int(value) if value.is_integer() else value)


def _row(*values):
    return "{" + ",".join(values) + "}"


def _bounds(points, faces):
    used = [points[index] for index in {index for face in faces for index in face}]
    return [fn(point[axis] for point in used) for fn in (min, max) for axis in range(3)]


def _reference(data):
    """Name one instance and its quarter turn, preferably one that is not turned."""
    if "scene" not in data:
        return ""
    turn, name = min(
        (
            (round(math.degrees(math.atan2(y, w)) / 45) * 90 % 360, item["name"])
            for item in data["scene"]["instances"]
            for _, y, _, w in [item["rotation"]]
        ),
        key=lambda pair: pair[0],
    )
    return f"\n\treference={_row(_string(name), str(turn))},"


def _glow(data):
    """Give the color of each glow mesh, or only its name when it has several.

    Names follow the GLB, for meshes and for instances. One row without a name
    is enough when the whole model glows in a single color.
    """
    palette, rows = data.get("palette", {}), {}
    scene = data.get("scene")
    if scene:
        paints = [set(mesh["groups"][1][2]) for mesh in scene["meshes"]]
        for item in (*scene["meshes"], *scene["instances"]):
            index = item.get("mesh")
            paint = set(item["groups"][1][2]) if index is None else paints[index]
            if paint:
                rows[item["name"]] = paint
    elif data["groups"][1][1]:
        rows[data["name"]] = set(data["groups"][1][2])
    if len(set().union(*rows.values())) == 1:
        rows = {None: next(iter(rows.values()))}
    result = []
    for name, paint in rows.items():
        row = ['""' if name is None else _string(name)]
        if len(paint) == 1 and (color := palette.get(*paint)):
            row.extend(map(str, bytes.fromhex(color)))
        result.append(_row(*row))
    return _row(*result)


def studio_script(data) -> str:
    """Return self-contained Luau for the result of build()."""
    if not data.get("collisions"):
        raise ValueError("no collision boxes, add collisions automatic to the scene")
    layers = [
        f"{layer}=" + _row(*map(_number, _bounds(points, faces)))
        for layer, (points, faces, _) in zip(("Stone", "Glow"), data["groups"])
        if faces
    ]
    if not layers:
        raise ValueError("expected at least one visual mesh")
    boxes = []
    for box in data["collisions"]:
        center, size = box["center"], box["size"]
        if len(center) != 3 or len(size) != 3 or not min(size) > 0:
            raise ValueError("expected a center and a positive size on three axes")
        boxes.append(_row(_string(box["name"]), *map(_number, (*center, *size))))
    ladders = [
        _row(*map(_number, (*row["foot"], *row["head"], row["depth"])))
        for row in data.get("ladders", ())
    ]
    literal = (
        "{\n\tname=%s,\n\tlayers=%s,%s\n\tladders=%s,\n\tglow=%s,\n\tboxes={\n\t\t%s\n\t}\n}"
        % (
            _string(data["name"]),
            _row(*layers),
            _reference(data),
            _row(*ladders),
            _glow(data),
            ",\n\t\t".join(boxes),
        )
    )
    template = Path(__file__).with_name("attach.luau").read_text(encoding="utf-8")
    return template.replace('"@@DATA@@"', literal, 1)


def main():
    from .__main__ import build, load_recipe

    parser = argparse.ArgumentParser(prog="python -m studkit.studio")
    parser.add_argument("recipe", type=Path, help="StudScript or JSON recipe")
    parser.add_argument("--pack", type=Path, help="Local trusted Python plugin")
    parser.add_argument("--variant", help="Named member of a building family")
    parser.add_argument("--out", type=Path, default=Path("build"))
    a = parser.parse_args()
    try:
        data = build(load_recipe(a.recipe), a.pack, variant=a.variant)
        script = studio_script(data)
        target = a.out / data["name"] / (data["name"] + ".studio.luau")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(script.encode("utf-8"))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(f"{a.recipe}: {exc}")
    print(target)


if __name__ == "__main__":
    main()
