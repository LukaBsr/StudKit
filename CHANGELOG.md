# Changelog

The [migration guide](docs/migration.md) lists only the changes that can affect your project.

## Unreleased

- Collect the changes since 0.13 that can affect a project in a [migration guide](docs/migration.md).
- Add the [compatibility policy](docs/compatibility.md) for version 1. It applies from 1.0.0.
- Check reference recipes and every model at the limits of its parameters, so that a later version cannot refuse a recipe or change a mesh name unnoticed.
- Import `load_recipe`, `build`, `artifacts`, `model_glb`, `studio_script` and `Build` directly from `studkit`. Earlier import paths still work. The [Python guide](docs/python.md) also describes packs and the drawing methods.
- Accept a path as text in `load_recipe`.
- Describe the names in the GLB and the fields of Shapes.json and Collisions.json in the [guide to names and files](docs/files.md), and test them.
- Run the Studio script tests in the Linux checks, with Luau 0.751.
- Describe the options, files and exit codes of the command in the [command line guide](docs/cli.md), and test them.
- Refuse a JSON recipe that is nested too deeply instead of showing a Python error.
- Use manifold3d 4.0.0 for boolean operations. Volumes do not change, but triangles can come in another order.
- Fail the Windows checks when any of their commands fails.

## 0.18.0 (2026-12-30)

### Before you update

**Some mesh names change.** This affects models with several glow colors, such as halls, inns and shops.

- The old glow mesh is replaced by one mesh per color. `HallMesh1Glow` no longer exists and becomes `HallMesh1AmberGlow` and `HallMesh1VioletGlow`. Node names change the same way, from `Hall_1Glow` to `Hall_1AmberGlow` and `Hall_1VioletGlow`.
- Adapt any game script that looks for the old names.
- Nothing changes for models with a single glow color, or for Stone meshes.
- Use a GLB and a Studio script from the same export.

To repair a model that was already uploaded with `studkit-publish`:

- With one glow color per mesh, generate the Studio script again and run it on the uploaded model.
- With several glow colors in a mesh, export the model again, upload the new GLB and run the new script.

### Changes

- Store each glow color in its own mesh of the native GLB, so that each color can shine after an upload and be changed alone.
- Repair the glow of uploaded models in the Studio script. The Roblox service breaks the emissive texture of glow meshes, which turns them gray. Manual imports do not change.
- Record the first uploads with `studkit-publish` to the live Roblox service. Shape, scale, color maps and collisions match a manual import. No model with several glow colors has been uploaded yet.
- Explain who can use the mesh and image assets that an upload creates.

## 0.17.0 (2026-12-28)

- Make the ladder of three-storey desert houses climbable. The Studio script adds an invisible TrussPart at the size Roblox accepts, and a wider parapet gap lets characters onto the upper terrace. Climbed in Roblox Studio on houses at their exported size, turned and enlarged.
- Document a known limit. With default settings, the camera does not stay inside buildings. The Studio guide explains why and what a game can change.

## 0.16.0 (2026-12-24)

- Expect the half turn that Studio applies to GLB imports. The Studio script no longer warns about it, and boxes of symmetric models such as `stairs` face the right way. Checked in Roblox Studio.
- Accept the `stairs` component in building and scene blocks, including inside groups. `stairs automatic` still furnishes a single inn.
- Generate collision boxes for the desert models. The bazaar example uses them, with its tower and one house moved to free two entrances. Checked in Roblox Studio.
- Move the terrace cloth of one-storey houses forward, so its posts leave the top of the outside stairs free.
- Refresh the bazaar image.

## 0.15.0 (2026-12-23)

- List models and their parameters with `studkit --models [MODEL]` or the MCP `catalog` tool. The MCP `recipes` tool now covers nested folders.
- Name the offending value in recipe errors and suggest the closest valid name.
- Cut convex quads directly in Python. Files stay byte-identical, and mesh preparation is more than twice as fast on five public examples.
- Add `--trim-hidden` to native and preview modes. It leaves faces enclosed by other solid parts out of the GLB, 26 to 33% of the triangles in the main examples. Default output is unchanged.
- Add a desert family with `adobe`, `dome`, `windtower` and `stall` models and a bazaar scene.
- Test the Blender modes against native shapes. The export script can be imported without Blender, and its output is unchanged.
- Add a release workflow that builds and checks archives from version tags and tests the wheel on Linux, Windows and macOS.
- Rewrite the README around a first result and move details to the guides.

## 0.14.0

- Write a Studio script that attaches collision boxes and glow materials to an imported model, with native exports or `python -m studkit.studio`. Checked in Roblox Studio with the Wayfarer example.
- Generate collision boxes for halls, trades, streets, stonework, blocks and plain solids. Doorways, balconies and stairs stay passable. `district` blocks accept `collisions automatic`.
- Refuse automatic collisions for a built-in model that a pack replaces, and remove the collision files of an earlier export when a recipe no longer asks for them.
- Keep one node per model instance in native GLB scenes, share equal meshes and split meshes above 20,000 triangles. The command line reports mesh counts.
- Add `studkit-publish` to upload one GLB through Open Cloud, with a dry run, a confirmation prompt and a key read only from the environment. It has not been run against the live service.
- Move recipe building and the model registry out of the command line. Existing imports and output are unchanged.

## 0.13.0

- Add chamfered and rounded boxes with shared vertices and bounded segment counts.
- Support optional material-aware union, difference and intersection through Manifold.
- Check closed edges, winding and triangle budgets before emitting solids.
- Benchmark paired examples, compare token costs and exercise Python and Rust exports.

## 0.12.0

- Add an optional standalone Rust worker for mesh triangulation, winding, normals and batched point transforms.
- Select the worker explicitly for recipe exports and previews. Preserve the Python default.
- Compare native output, startup, throughput, sampled Linux RSS and executable size. Include a tiled stress workload.

## 0.11.0

- Add an optional local MCP server with a project root and operator-selected packs.
- Discover, validate, export and inspect recipes. Save HTML previews and optional PNG captures.
- Compare CLI and MCP text costs and check artifact parity on a public fixture.

## 0.10.0

- Open recipes and native GLBs in a self-contained offline WebGL 2 viewer.
- Orbit, pan, zoom and inspect lighting, wireframe, geometry and collision boxes.
- Save 1600 × 1200 PNGs and benchmark offline packaging and browser startup.

## 0.9.0

- Triangulate simple polygons and calculate flat normals in Python.
- Add a Blender-free native mode for self-contained GLB, shape layers, PNG palettes and optional collision data.
- Exercise public recipes and measure time, traced allocations and artifact sizes.

## 0.8.0 (merged)

- Furnish trade interiors with six medieval furniture models and seeded layouts.
- Generate two-storey taverns with guest rooms, stairs and optional collision boxes.
- Compare complete inn recipes, triangle counts and packed geometry estimates.

## 0.7.0 (merged)

- Generate inns, forges, shops and towers with optional storefront details.
- Compose themed markets from seeded trade counts in JSON and StudScript.
- Compare three equivalent port scenes before counting source tokens.

## 0.6.0 (merged)

- Stack up to three hall floors with optional balconies.
- Compose streets, stairs and furniture or generate an entire two-sided avenue.
- Check district parity across three recipes and measure source length in CI.

## 0.5.0 (merged)

- Added complete, parametric single-storey halls with fitted roofs, windows and optional interiors.
- Verified entrance clearance and added a component assembly benchmark.

## 0.4.0 (merged)

- Added scalar bindings and in-document inheritance with CLI member selection.
- Added nested transforms, radial repetition and mirrored geometry with reversed winding.
- Added an equivalent-output benchmark for four pavilion variants.

## 0.3.0 (merged)

- Introduced scene composition, placement, linear repetition and global validation.
- Added mesh measurements and the public cloister benchmark.

## 0.2.0 (merged)

- Added single-model StudScript recipes, parser diagnostics and named arguments for local packs.
- Kept the JSON loader and shared validation, rendering and export behavior.
- Added format parity tests and a token comparison including a 20-bay courtyard fixture.

## 0.1.0

- Introduced Python geometry primitives, JSON recipes, Blender export and modular stonework.
