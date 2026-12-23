"""Translate StudScript into JSON-compatible recipes."""

import json
import math
import re

from .parameters import DETAILS, unknown

KEY = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
TOKEN = re.compile(r'(?:[^\s"]|"(?:\\.|[^"\\])*")+')


def scalar(raw):
    if raw.startswith("$") and KEY.fullmatch(raw[1:]):
        return raw
    if re.fullmatch(r"[a-zA-Z_][\w-]*", raw) and raw not in ("true", "false", "null"):
        if raw.lower() in ("nan", "infinity", "inf"):
            raise ValueError("nonfinite parameter")
        return raw
    try:
        value = json.loads(raw)
    except ValueError:
        raise ValueError("expected a scalar argument") from None
    if isinstance(value, (list, dict)) or (
        isinstance(value, float) and not math.isfinite(value)
    ):
        raise ValueError("expected a finite scalar")
    return value


def assign(dest, token, paint=False):
    key, sep, raw = token.partition("=")
    if not sep or not KEY.fullmatch(key) or not raw:
        raise ValueError(f"expected key=value, got {token!r}")
    if key in dest:
        raise ValueError(f"duplicate parameter {key!r}")
    if paint and not re.fullmatch("[0-9a-fA-F]{6}", raw):
        raise ValueError("expected six RGB hex digits")
    dest[key] = raw if paint else scalar(raw)


def header(model, args):
    if not KEY.fullmatch(model):
        raise ValueError("invalid model key")
    spec = {"model": model}
    params = {}
    for token in args:
        if token in DETAILS:
            if "detail" in spec:
                raise ValueError("duplicate detail")
            spec["detail"] = token
        else:
            if model == "arcade" and token.isdecimal():
                token = "bays=" + token
            elif KEY.fullmatch(token):
                known = [*DETAILS, "key=value"]
                raise ValueError(unknown("invalid argument", token, known))
            assign(params, token)
    if model == "arcade" and "bays" in params:
        bays = params["bays"]
        if not (isinstance(bays, str) and bays.startswith("$")) and (
            type(bays) is not int or not 1 <= bays <= 5
        ):
            raise ValueError("arcade bays must be 1..5")
    if params:
        spec["params"] = params
    return spec


def parse(text: str) -> dict:
    spec = {}
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            if TOKEN.sub("", line).strip():
                raise ValueError("unclosed quote")
            key, *args = TOKEN.findall(line)
            if not spec:
                if key in ("scene", "building", "district") and "{" in args:
                    break
                spec = header(key, args)
            elif key in spec:
                raise ValueError(f"duplicate {key}")
            elif (
                key == "name"
                and len(args) == 1
                and re.fullmatch("[A-Za-z][A-Za-z0-9_]{0,47}", args[0])
            ):
                spec[key] = args[0]
            elif (
                key == "budget"
                and len(args) == 1
                and re.fullmatch("[1-9][0-9]*", args[0])
            ):
                spec[key] = int(args[0])
            elif key == "palette" and args:
                spec[key] = {}
                for arg in args:
                    assign(spec[key], arg, paint=True)
            elif key in ("name", "budget", "palette"):
                raise ValueError(f"invalid value for {key}")
            else:
                raise ValueError(
                    unknown("invalid directive", key, ("name", "budget", "palette"))
                )
        except ValueError as exc:
            raise ValueError(f"line {number}: {exc}") from None
    else:
        if not spec:
            raise ValueError("line 1: missing model")
        return spec
    # Block errors already carry their own line number.
    from .blocks import parse_block

    return parse_block(text)
