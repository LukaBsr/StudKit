"""Declare, describe and check the named arguments of generators."""

import difflib
import inspect

DETAILS = ["low", "high", "max"]
SEEDS = range(2**32)
# Text limits stand for values that depend on the palette.
LUMINOUS = "a luminous palette key"
MATERIAL = "a palette key"

_POSITIONAL = (
    inspect.Parameter.POSITIONAL_ONLY,
    inspect.Parameter.POSITIONAL_OR_KEYWORD,
)
_VARIADIC = (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)


def limits(**allowed):
    """Attach accepted values: (low, high), an integer range, choices or text."""

    def mark(owner):
        owner.limits = allowed
        return owner

    return mark


def describe(allowed):
    if isinstance(allowed, str):
        return allowed
    if isinstance(allowed, range):
        return f"an integer in {allowed.start}..{allowed.stop - 1}"
    if isinstance(allowed, tuple):
        return "in {}..{}".format(*allowed)
    choices = [str(value) for value in allowed]
    return "one of " + ", ".join(choices) if len(choices) > 1 else choices[0]


def within(owner, **values):
    """Reject values outside the limits attached to a generator."""
    for name, value in values.items():
        allowed = owner.limits[name]
        if isinstance(allowed, range):
            valid = type(value) is int and value in allowed
        elif isinstance(allowed, tuple):
            low, high = allowed
            valid = type(value) in (int, float) and low <= value <= high
        else:
            valid = any(type(value) is type(v) and value == v for v in allowed)
        if not valid:
            raise ValueError(f"{name} must be {describe(allowed)}")


def luminous(b, pane):
    if not isinstance(pane, str) or pane not in b.glow:
        raise ValueError(f"pane must be {LUMINOUS}: {', '.join(sorted(b.glow))}")


def shown(value):
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


def unknown(problem, name, options):
    """Name an unknown value with its closest match, or else every option."""
    known = {str(option).lower(): str(option) for option in options}
    text = name.lower()[:60] if isinstance(name, str) else ""
    close = difflib.get_close_matches(text, known, 1)
    hint = (
        f"did you mean {known[close[0]]!r}?"
        if close
        else "expected " + ", ".join(known.values())
    )
    return f"{problem} {shown(name)}; {hint}"


def check_fields(problem, given, allowed):
    for name in given:
        if name not in allowed:
            raise ValueError(unknown(problem, name, sorted(allowed)))


def detail_index(value):
    if value not in DETAILS:
        raise ValueError(unknown("Unknown detail", value, DETAILS))
    return DETAILS.index(value)


def given_params(holder):
    """Return the params object of a recipe or part."""
    params = holder.get("params", {})
    if not isinstance(params, dict):
        raise ValueError(f"params must be an object, got {shown(params)}")
    return params


def signature(fn):
    try:
        return inspect.signature(fn)
    except (TypeError, ValueError):
        return None


def accepted(signature, lead=0):
    """Return named parameters that follow the leading positional arguments."""
    parameters = list(signature.parameters.values())
    while lead and parameters and parameters[0].kind in _POSITIONAL:
        parameters.pop(0)
        lead -= 1
    return {p.name: p for p in parameters if p.kind not in _VARIADIC}


def is_open(signature):
    return any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in signature.parameters.values()
    )


def check_call(model, signature, params, lead=0):
    """Explain why recipe parameters cannot be passed to a generator."""
    try:
        signature.bind(*[None] * lead, **params)
        return
    except TypeError as error:
        reason = error
    names = accepted(signature, lead)
    if not is_open(signature):
        for name in params:
            if name not in names:
                if not names:
                    raise ValueError(f"{model} takes no parameters, got {shown(name)}")
                raise ValueError(unknown(f"{model} has no parameter", name, names))
    missing = [
        name for name, p in names.items() if p.default is p.empty and name not in params
    ]
    if missing:
        raise ValueError(f"{model} needs {', '.join(missing)}")
    raise ValueError(f"{model}: {reason}")


def call(model, fn, params, *lead, accepts=None):
    """Run a generator, telling a wrong recipe argument from a fault in its code."""
    accepts = accepts or signature(fn)
    if accepts:
        check_call(model, accepts, params, len(lead))
    try:
        return fn(*lead, **params)
    except (TypeError, KeyError) as error:
        raise ValueError(
            f"{model} failed with {type(error).__name__}: {error}"
        ) from error
