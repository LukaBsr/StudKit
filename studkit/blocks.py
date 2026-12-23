"""Line-oriented scene syntax on top of the original model header."""

import re

from .parameters import DETAILS, unknown
from .studscript import TOKEN, assign, header, scalar

WIDTH = {"at": 3, "scale": 1, "rotate": 1}
DISTRICT = (
    "seed",
    "theme",
    "variation",
    "inn",
    "forge",
    "shop",
    "tower",
    "gap",
    "width",
)
SHARED = ("collisions", "detail", "require", "palette", "let")


def instance(tokens, group=False):
    obj = {}
    if tokens[0] in ("radial", "mirror") and len(tokens) > 1:
        if len(tokens) < 3:
            raise ValueError("expected pattern and model")
        obj[tokens[0]] = scalar(tokens[1])
        tokens = tokens[2:]
    elif tokens[0] == "repeat":
        if len(tokens) < 7 or tokens[2] != "step":
            raise ValueError("expected repeat COUNT step X Y Z MODEL")
        obj.update(repeat=scalar(tokens[1]), step=list(map(scalar, tokens[3:6])))
        tokens = tokens[6:]
    start = next((i for i in range(1, len(tokens)) if tokens[i] in WIDTH), len(tokens))
    if group:
        if tokens[0] != "group" or start != 1:
            raise ValueError("expected group followed by optional transforms")
        obj["parts"] = []
    else:
        obj.update(header(tokens[0], tokens[1:start]))
    while start < len(tokens):
        key = tokens[start]
        if key not in WIDTH or key in obj:
            raise ValueError(f"invalid or duplicate transform {key}")
        end = start + 1 + WIDTH[key]
        if end > len(tokens):
            raise ValueError(f"missing coordinate for {key}")
        values = list(map(scalar, tokens[start + 1 : end]))
        obj[key] = values if WIDTH[key] == 3 else values[0]
        start = end
    return obj


def directive(key, args, parts):
    """Tell an interior directive from a component. Both can start with stairs."""
    if key != "stairs":
        return key in ("interior", "bedrooms", "furniture", "seed")
    if not args and len(parts) == 1 and parts[0].get("model") == "inn":
        raise ValueError(
            "write stairs automatic for the inn or place the component"
            " with stairs at X Y Z"
        )
    return len(args) == 1 and "=" not in args[0] and args[0] not in DETAILS


def requirement(args):
    match args:
        case ["triangles" | "materials", "<=", value]:
            return args[0], scalar(value)
        case ["symmetry", axis]:
            return "symmetry", axis
        case ["no_degenerate_faces"]:
            return args[0], True
    raise ValueError("invalid requirement")


def parse_block(text):
    lines = text.splitlines()
    starts = [
        i
        for i, line in enumerate(lines)
        if re.match(r"^\s*variant\s+\w+\s+extends\b", line)
    ]
    if not starts:
        return _parse_one(text)
    base = _parse_one("\n".join(lines[: starts[0]]))
    children = []
    for i, end in zip(starts, starts[1:] + [len(lines)], strict=True):
        tokens = lines[i].split()
        if len(tokens) != 5 or tokens[-1] != "{":
            raise ValueError(f"line {i + 1}: expected variant NAME extends PARENT {{")
        body = [""] * i + ["building " + tokens[1] + " {"] + lines[i + 1 : end]
        child = _parse_one("\n".join(body), allow_empty=True)
        child["extends"] = tokens[3]
        children.append(child)
    return {"base": base, "variants": children}


def _parse_one(text, allow_empty=False):
    spec = {}
    closed = False
    stack = []
    market_params = None
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            if closed or TOKEN.sub("", line).strip():
                raise ValueError("unexpected input")
            key, *args = TOKEN.findall(line)
            if not spec:
                if (
                    key not in ("building", "scene", "district")
                    or len(args) != 2
                    or args[1] != "{"
                    or not re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,47}", args[0])
                ):
                    raise ValueError("expected building NAME {")
                spec = {"name": args[0], "parts": []}
                if key == "district":
                    market_params = {}
                    spec["parts"].append({"model": "market", "params": market_params})
            elif line == "}":
                if stack:
                    if not stack.pop():
                        raise ValueError("empty group")
                    continue
                if not spec["parts"] and not allow_empty:
                    raise ValueError("empty scene")
                closed = True
            elif market_params is not None and key not in SHARED:
                if key not in DISTRICT:
                    known = DISTRICT + SHARED
                    raise ValueError(unknown("invalid district directive", key, known))
                if len(args) != 1 or key in market_params:
                    raise ValueError(f"expected one {key} with a single value")
                market_params[key] = scalar(args[0])
            elif args and args[-1] == "{":
                if len(stack) >= 8:
                    raise ValueError("group nesting exceeds 8")
                obj = instance([key, *args[:-1]], True)
                (stack[-1] if stack else spec["parts"]).append(obj)
                stack.append(obj["parts"])
            elif stack and key in SHARED:
                raise ValueError("scene directives belong outside groups")
            elif key == "collisions":
                if stack or args != ["automatic"] or key in spec:
                    raise ValueError(
                        "expected one collisions automatic directive at scene level"
                    )
                spec[key] = "automatic"
            elif directive(key, args, () if stack else spec["parts"]):
                if (
                    stack
                    or len(args) != 1
                    or len(spec["parts"]) != 1
                    or spec["parts"][0].get("model") != "inn"
                ):
                    raise ValueError("expected one inn before interior directives")
                params = spec["parts"][0].setdefault("params", {})
                if key in params:
                    raise ValueError(f"duplicate {key}")
                params[key] = scalar(args[0])
            elif key == "let":
                if not args:
                    raise ValueError("expected let key=value")
                for token in args:
                    assign(spec.setdefault("let", {}), token)
            elif key == "require":
                k, v = requirement(args)
                req = spec.setdefault("require", {})
                if k in req:
                    raise ValueError(f"duplicate requirement {k}")
                req[k] = v
            elif key == "palette":
                if key in spec or not args:
                    raise ValueError("expected one palette line")
                spec[key] = {}
                for item in args:
                    assign(spec[key], item, paint=True)
            elif key == "detail":
                if key in spec or len(args) != 1:
                    raise ValueError("expected one scene detail")
                if args[0] not in DETAILS:
                    raise ValueError(unknown("invalid scene detail", args[0], DETAILS))
                spec[key] = args[0]
            elif "{" in args or key in ("{", "}"):
                raise ValueError("unexpected brace")
            else:
                (stack[-1] if stack else spec["parts"]).append(instance([key, *args]))
        except ValueError as exc:
            raise ValueError(f"line {n}: {exc}") from None
    if not closed:
        end = max(1, len(text.splitlines()))
        raise ValueError(f"line {end}: missing closing brace")
    if any(
        p.get("model") == "inn" and "interior" in p.get("params", {})
        for p in spec["parts"]
    ):
        spec.setdefault("require", {}).setdefault("triangles", 40000)
    if market_params is not None:
        spec.setdefault("require", {}).setdefault("triangles", 100000)
    return spec
