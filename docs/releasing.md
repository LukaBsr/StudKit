# Release archives

The [release workflow](../.github/workflows/release.yml) builds one wheel and one source archive from a `vX.Y.Z` tag. It installs the wheel on Linux, Windows and macOS with Python 3.10 and 3.13, then creates a GitHub release. Nothing is uploaded to PyPI.

## Cut a release

1. Set the version in `pyproject.toml`. Only final X.Y.Z versions are accepted.
2. Change the matching CHANGELOG heading from `## X.Y.Z (Unreleased)` to `## X.Y.Z (YYYY-MM-DD)`. The section becomes the release notes.
3. Merge both changes and wait for green checks on main.
4. Start the Release workflow by hand from main. This dry run builds and tests the archives without creating a release. Download the `release` artifact to inspect them.
5. Check the tag, then push it from the merged commit.

```sh
git switch main
git pull --ff-only
python .github/release_check.py --tag vX.Y.Z
git tag -a vX.Y.Z -m "StudKit X.Y.Z"
git push origin vX.Y.Z
```

6. Open the GitHub release and compare a downloaded archive with `SHA256SUMS`.

If a job fails for a temporary reason, rerun it. If the source needs a fix and no release exists yet, delete the tag, merge the fix and tag again. Once a release is public, leave its tag alone and publish a new version. The workflow never replaces an existing release.

## What is checked

- The tag equals `v` plus the package version. Its CHANGELOG section exists, has content and is no longer marked Unreleased. A dry run accepts the Unreleased marker.
- The wheel holds every file from `studkit/`, including the viewer, and nothing else besides its metadata.
- The source archive holds the package, tests, examples and benchmarks. The test suite runs from the unpacked archive. The Markdown guides and Rust sources are included, while the documentation images are left out for size.
- Neither archive contains private folders, Blender or FBX files, Roblox places or models, or generated GLBs.
- The installed wheel validates a small recipe, exports it in native mode and saves a preview. This job has no checkout and installs no other package.

The Rust worker keeps its own version in `rust/Cargo.toml`. The check reports a difference without failing because the archives contain no worker binary. [Build it separately](rust.md) when needed.

To check archives locally, start with a clean checkout.

```sh
python -m pip install build
python -m build
python .github/release_check.py --dist dist
```

## Publish on PyPI later

`pip install studkit` is not available from this project. PyPI returned no project named `studkit` on 2026-12-23. That does not reserve the name, so check [its page](https://pypi.org/project/studkit/) again first. If someone else owns it, choose another distribution name in `pyproject.toml` and update `.github/release_check.py`, which expects archives named `studkit`.

[Trusted publishing](https://docs.pypi.org/trusted-publishers/) avoids a stored token.

1. In the PyPI account settings, add a pending GitHub publisher with project `studkit`, owner `LukaBsr`, repository `StudKit`, workflow `release.yml` and environment `pypi`. A pending publisher does not reserve the name before the first upload.
2. Create the `pypi` environment in the GitHub repository settings and require a manual approval.
3. Add a job to the release workflow that needs `publish`, has the same `if` condition, uses the `pypi` environment and grants only `id-token: write`. Download the `release` artifact, copy the wheel and source archive into `dist/` and run `pypa/gh-action-pypi-publish@release/v1`.
4. Replace relative links and images in the README with absolute URLs. PyPI does not resolve them against the repository.

An uploaded file cannot be replaced on PyPI. Try the same setup on TestPyPI first.
