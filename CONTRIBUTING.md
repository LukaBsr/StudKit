# Contributing to StudKit

Start with a [GitHub issue](https://github.com/LukaBsr/StudKit/issues). Describe the scene, the smallest useful recipe and a measurable acceptance criterion. Wait for design feedback before a large change.

## Review process

1. Branch from current main using feat/123-short-name, fix/123-short-name or docs/123-short-name.
2. Keep commits independently reviewable. Use messages such as `fix: reject empty mesh layers`. Separate formatting from behavior.
3. Run the checks below. Include a small reproduction, before/after counts and your test environment. Explain skipped checks.
4. Open a pull request with `Closes #123`. For stacked changes name the dependency and retarget main once it lands. Resolve review threads and require green checks before merging.

## Local checks

Use a virtual environment with Python 3.10 or later. Once the package lands, run

    python -m pip install -e ".[dev]"
    python -m unittest discover -s tests -v
    python -m ruff check .
    python -m ruff format --check .

For geometry, compare low, high and max detail. Include a small original example and render. Check scale in studs, orientation, materials and mobile triangle count. Record Blender version and whether Studio was tested.

## Ownership and privacy

Submit only work you can redistribute under MIT. Credit upstream sources and include required notices. Keep game-specific assets, identifiers, private paths, credentials and generated exports out of Git. Review the staged diff and file list before committing. Never execute an unfamiliar Python pack to review a recipe.

Be specific and respectful in reviews. Explain the effect of a change and give a reproducible example when reporting a defect.
