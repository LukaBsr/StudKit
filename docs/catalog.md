# Finding models and parameters

List every built-in model with a one-line description.

    python -m studkit --models

Add a name to see its parameters.

    python -m studkit --models streetlamp

```text
streetlamp: Set a caged luminous lantern on a tapered metal post.
  height=8 (in 4..16)
  pane=amber (a luminous palette key)
Luminous palette keys: amber, ember, frost, violet, white
```

Each line shows the default as StudScript writes it, followed by the accepted values when they are declared. Use the same names inside params in JSON. The inn, shop, forge and tower also list the parameters that apply when a scene part sets [an interior](interiors.md).

With `--pack pack.py` the listing includes the models and colors of a trusted pack. This executes the file, like any other use of --pack. The [MCP server](mcp.md) returns the same text through its catalog tool.

## Where the listing comes from

Names, defaults and order are read from the generator signatures, and descriptions from the first docstring line. The ranges and choices are the values that the generators check, so an undeclared limit is left out rather than repeated by hand. Arcade bays (1 to 5) and solid dimensions, bevels and segments have limits that the listing does not show. Limits that combine several parameters, such as 1 to 8 trades in a market, appear in the description only.

A pack function needs no extra code. It is called with a Build instance and a detail index, and its other arguments are listed. Arguments without a default are marked as required. A pack model that replaces a trade receives its own `interior` argument in a single-model recipe. In a scene, `interior` still furnishes the trade.

## Mistakes in a recipe

Unknown models, fields, details and parameters are named in the error. The message suggests the closest match, or lists the valid names when nothing is close.

```text
part 2: Unknown model 'arcde'; did you mean 'arcade'?
arcade has no parameter 'bay'; did you mean 'bays'?
road has no parameter 'color'; expected width, length
```

Scene errors start with the part number, counted within each group. StudScript syntax errors start with the line number. An error such as `plate failed with TypeError` comes from the code of the generator, not from the recipe format. Check the pack in that case.
