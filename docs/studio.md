# Attach collisions in Studio

A GLB holds visual meshes only. Native exports of recipes with
`collisions automatic` also write a Luau script that adds the collision boxes
to the imported model.

```sh
python -m studkit examples/inns/wayfarer.stud --mode native --out build
```

The script is `build/Wayfarer/Wayfarer.studio.luau`. The MCP export writes it
too. To write only the script, run `python -m studkit.studio` with the recipe
and the same `--out`, `--pack` and `--variant`.

The script was run in Roblox Studio with the Wayfarer example only. See the
[results](#studio-check). Its calculations are also tested in the Luau
command-line runtime against small stand-ins for the Studio API. Work through
the checklist below for other models.

## Use

1. In Studio, choose File > Import and select the GLB. Keep World Forward on
   Front, World Up on Top, Scale Unit on Studs and Merge Meshes off.
2. Select the top-level Model of the import.
3. Open Window > Script > Command Bar. Paste the whole script and run it.
   The multi-line Command Bar beta makes long scripts easier to paste. The
   script also stays valid if a paste joins its lines.
4. Read the Output window. A warning explains each refusal.

The script is self-contained. It needs no plugin, HTTP access or other file.
It embeds the recipe's boxes and mesh bounds, so generate it again after
changing the recipe.

## What it changes

| Object | Settings |
| --- | --- |
| Collisions folder | Created in the model, marked with a StudKit attribute |
| One Part per box | Anchored, CanCollide on, Transparency 1, CastShadow off |
| Visual MeshParts | Anchored, CanCollide, CanQuery and CanTouch off |
| Glow MeshParts | Material set to Neon |

Raycasts and Touched events reach the boxes, not the visual meshes. Running
the script again replaces its own folder, including manual edits to the
boxes. It refuses to touch a Collisions object made by someone else.

All changes form one recording named Attach StudKit collisions. The multi-line
Command Bar makes its own recording. If Studio declines a second one, the
script says so and relies on the Command Bar for Undo.

## Alignment

The script measures each MeshPart from its CFrame and Size, in the axes of the
model. A [scene](native.md#scenes-and-the-roblox-mesh-limit) contains turned
meshes, so the script embeds the name and turn of one instance to find those
axes. If that name is gone, it uses the axes of the first mesh. It merges the bounds of all meshes ending in Stone and all meshes
ending in Glow. Several meshes per layer are fine. It then looks for one
uniform scale and one offset that match the exported bounds of both layers.

- A model that was moved, turned or scaled uniformly after import still fits.
- Every edge must be within 0.1 studs at export size, or 1% of the longest
  side for models under 10 studs. Otherwise nothing changes.
- A scale other than 1 is applied to the boxes and reported.
- If the import turned the vertices themselves, the script tries the 24
  axis-aligned orientations. It accepts a turn only when a single one fits.
- Bounds cannot tell the two ends of a symmetric model apart. The script then
  keeps the exported orientation and warns. If boxes appear turned, undo, set
  `YAW` near the top to 90, 180 or 270 and run it again.
- Mesh names may sit on the MeshPart or on a parent Model, with or without the
  `_Node` suffix added by the Importer. If no name is recognised, the script
  aligns the whole model and leaves materials alone.

Bounds do not identify every edit. Moving a small mesh inside its layer goes
unnoticed. Boxes outside the 0.001 to 2048 stud Part range are refused.

## Glow

Neon applies to a whole mesh. The glow colors of one model instance share a
mesh, so they glow together and strength cannot be set per color. The script keeps
TextureID, Color and any SurfaceAppearance, so the palette stays assigned.
The Roblox material and mesh guides do not say how Neon displays a textured
mesh. In Studio 0.751 the Wayfarer palette colors stayed visible. The script
does not add lights.

Change `GLOW_MATERIAL` at the top to `Enum.Material.SmoothPlastic` for ordinary
shading, or to `nil` to leave materials untouched. For finer control use a
SurfaceAppearance with an emissive mask, EmissiveStrength and EmissiveTint.
It needs an uploaded grayscale image, which StudKit does not generate.

## Manual check

Use the Wayfarer example and record your Studio version.

1. Import with the settings above. Expect 20 MeshParts for 19 instances. Note
   whether they are nested in Models such as `Table_1`, what their names end in
   and whether the eight chairs share MeshIds by color.
2. Run the script. Expect 59 boxes, scale 1 and one warning about turned meshes.
   See [issue 142](https://github.com/LukaBsr/StudKit/issues/142).
3. Set the boxes to Transparency 0.5. The entrance gap must face the visible
   door, and the 16 steps must follow the visible stairs.
4. Undo once. The folder, materials and collision settings must all revert.
   Redo, then run the script again. Expect one Collisions folder.
5. Move, rotate and scale a fresh import, run the script and repeat step 3.
6. Stretch one mesh. The script must refuse and change nothing.
7. Compare glow meshes with Neon and SmoothPlastic. Palette colors must remain.
8. Playtest. Walk through the door and up the stairs. Check the camera near
   walls, since the solid boxes are fully transparent.

## Studio check

Wayfarer was checked in Studio 0.751.0.7511598 on Windows on 2026-12-23.

- The import gave 19 instances and 20 MeshParts, each with its own MeshId. The
  eight chairs do not share meshes.
- The importer turned the vertices by 180 degrees around Y. The script found
  the turn, placed 59 boxes at scale 1 and warned about it. The furniture boxes
  and meshes had the same centers.
- One Undo removed the folder and restored materials and collisions. Running
  the script again left one Collisions folder.
- A copy that was moved, turned by 37 degrees and scaled by 1.5 also fitted.
  A copy with a stretched mesh was refused and left unchanged.
- In a playtest, a scripted avatar walked through the door, around the counter
  and up the stairs. An outer wall stopped it.

The camera near walls was not checked, and no other model was tried.

## Python

`studkit.studio.studio_script(data)` returns the script for the result of
`build()`. It raises ValueError without collision boxes. Names are embedded as
escaped strings and numbers are rounded to six decimals.

To run the Luau tests, install a
[Luau release](https://github.com/luau-lang/luau/releases) and set
`STUDKIT_TEST_LUAU` to the `luau` executable, or put it on PATH. The tests are
skipped otherwise.
