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

The script was run in Roblox Studio with the Wayfarer and bazaar examples, a
single flight of stairs and two scenes of desert models. See the [results](#studio-check). Its calculations are also tested in the Luau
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
| One TrussPart per ladder | Same settings, in the same folder |
| Visual MeshParts | Anchored, CanCollide, CanQuery and CanTouch off |
| Glow MeshParts | Material set to Neon. Broken emissive textures of an [upload](publish.md#glow) are replaced |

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
- Studio turns the vertices of a GLB by 180 degrees around Y during import. The
  script expects this turn and does not warn about it.
- It also tries the other axis-aligned orientations. It accepts an unusual turn
  only when a single one fits, and warns.
- Bounds cannot tell the two ends of a symmetric model apart. The script then
  assumes the normal import turn and warns. If boxes appear turned, undo, set
  `YAW` near the top to 0, 90 or 270 and run it again. The value counts from the
  exported orientation, so a normal import is 180.
- Mesh names may sit on the MeshPart or on a parent Model, with or without the
  `_Node` suffix added by the Importer. If no name is recognised, the script
  aligns the whole model and leaves materials alone.

Bounds do not identify every edit. Moving a small mesh inside its layer goes
unnoticed. Boxes outside the 0.001 to 2048 stud Part range are refused.

## Ladders

Three-storey [desert houses](desert.md) show a ladder. The script puts one
invisible TrussPart in front of each, which default characters can climb. It
follows the position and turn of the model.

[Roblox](https://create.roblox.com/docs/reference/engine/classes/TrussPart) only
accepts trusses of 2 by 2 by n studs, with n even and at most 512. The truss
therefore keeps its width when the model is scaled:

- Its length is rounded up to the next even number. The top stays level with the
  upper terrace. The excess, less than 2 studs, goes into the lower terrace and
  can show as an invisible obstacle under the ceiling of the room below.
- Up to 1.4 times the exported size, its front is level with the foot of the
  visible ladder. On a larger model it moves closer to the wall, so no gap opens
  at the top. On a much smaller one it stands farther out, to stay out of the room.
- It stays upright while the ladder leans by about one stud.
- A model that needs more than 512 studs is refused and nothing changes.

The climb was [checked in Studio](#ladders-and-other-sizes) on houses at their
exported size, turned and enlarged.

## Camera

With the default camera settings, the camera does not stay inside a StudKit
building. It keeps its distance and looks through the walls from outside.

In the default Zoom mode, the Roblox camera script only reacts to parts that
collide and have a transparency below 0.25. The collision boxes are fully
transparent and the visual meshes do not collide, so neither can hold it. The
game has to choose what suits its interiors:

- Lower the maximum zoom distance of the player while they are inside. It must be
  shorter than the way to the nearest wall, about 4 studs in the wind tower.
- Switch to first person inside.

The Invisicam mode does not help. It [faded no mesh](#camera-inside-buildings) of
an attached model.

## Glow

Neon applies to a whole mesh. Each glow color of a model instance has its own mesh, so
you can change or switch off one color alone. The script keeps
TextureID, Color and any SurfaceAppearance, so the palette stays assigned.
The Roblox material and mesh guides do not say how Neon displays a textured
mesh. In Studio 0.751 the Wayfarer palette colors stayed visible. The script
does not add lights.

Neon only lights up a mesh through its Color or its emissive mask. A mesh that only has
a TextureID stays dull, even as Neon. A manual import creates the mask, so its glow
shines.

After an [Open Cloud upload](publish.md#glow) the mask is broken and the mesh is gray.
The script recognizes it by its impossible asset ID. It removes the surface and sets the
palette color of that mesh. A mesh from an older export, or with a changed name, matches
no color and gets its texture back without light. The Output window counts both cases. A
valid mask is never touched.

The script was run on an uploaded row of five lamps in Studio 0.751.0.7511608 on
2026-12-30. All five shone in the palette color, and one Undo restored the masks,
material, color and anchoring and removed the boxes.

A shop with two glow colors and a street lamp was imported by hand in the same version.
All panes shone in their own color before and after the script, which left the valid
masks alone, and one Undo restored everything. With a broken mask set by hand on the three
glow meshes, Studio showed the same error as after an upload. The script repaired all
three and both colors shone. A model with several glow colors was not uploaded. A second
run and another `GLOW_MATERIAL` were only tested outside Studio.

If a command loads the model from the network, for example with InsertService, call
`game:GetService("ChangeHistoryService"):SetWaypoint("Loaded")` before you run the
script. Otherwise Undo can remove the model as well.

Change `GLOW_MATERIAL` at the top to `Enum.Material.SmoothPlastic` for ordinary
shading, or to `nil` to leave materials untouched. For finer control use a
SurfaceAppearance with an emissive mask, EmissiveStrength and EmissiveTint.
It needs an uploaded grayscale image, which StudKit does not generate.

## Manual check

Use the Wayfarer example and record your Studio version.

1. Import with the settings above. Expect 22 MeshParts for 19 instances. Note
   whether they are nested in Models such as `Table_1`, what their names end in
   and whether the eight chairs share MeshIds by color.
2. Run the script. Expect 59 boxes, scale 1 and no warning.
3. Set the boxes to Transparency 0.5. The entrance gap must face the visible
   door, and the 16 steps must follow the visible stairs.
4. Undo once. The folder, materials and collision settings must all revert.
   Redo, then run the script again. Expect one Collisions folder.
5. Move, rotate and scale a fresh import, run the script and repeat step 3.
6. Stretch one mesh. The script must refuse and change nothing.
7. Compare glow meshes with Neon and SmoothPlastic. Palette colors must remain.
8. Export and import a recipe with `collisions automatic` and one `stairs` part,
   whose two ends have the same bounds. Run the script. Expect four boxes, a
   warning about another orientation and boxes that climb with the visible steps.
9. Export a three-storey `adobe` with `collisions automatic`. Run the script and
   climb the ladder to the second terrace. Repeat with the model turned and scaled
   by 1.5, and run the script twice. Expect one folder and one TrussPart per ladder.
10. Playtest. Walk through the door and up the stairs. Expect the
    [camera](#camera) to stay outside unless the game limits it.

## Studio check

Three models were checked in Studio 0.751.0.7511598 on Windows on 2026-12-23,
with the import settings above.

### Wayfarer

- The import gave 19 instances and 20 MeshParts, each with its own MeshId. The three
  glow colors of the lodge still shared one mesh, so expect 22 since then. The
  eight chairs do not share meshes.
- The importer turned the vertices by 180 degrees around Y. The script found
  the turn and placed 59 boxes at scale 1. The furniture boxes and meshes had
  the same centers. The script of version 0.15.0 still warned about the turn.
- One Undo removed the folder and restored materials and collisions. Running
  the script again left one Collisions folder.
- A copy that was moved, turned by 37 degrees and scaled by 1.5 also fitted.
  A copy with a stretched mesh was refused and left unchanged.
- In a playtest, a scripted avatar walked through the door, around the counter
  and up the stairs. An outer wall stopped it.

### Stairs

This recipe has the same bounds at both ends, so only the import turn tells the
script which way the boxes climb.

```studscript
building Steps {
  collisions automatic
  stairs
}
```

- The script placed four boxes at scale 1 and warned that the bounds also match
  another orientation, as expected.
- Rays from above met the box and the mesh of each step at the same height, from
  0.5 to 2 studs. An avatar climbed to the top.

### Bazaar

- The import gave 16 instances and 29 MeshParts. The script placed 279 boxes at
  scale 1 without a warning.
- Rays from above met box and mesh at the same height on all 56 steps and all
  five divans. With positions turned by 180 degrees, 3 steps and no divan matched.
- Rays at the center of two counters, one floor and five parapets met a basket,
  the fountain or a corner ornament first, so they gave no result there. The
  exported geometry shows no gap between box and mesh beside those objects.
- In a playtest, an avatar entered the dome, the tower and the five houses. The
  four outside flights led to their terraces and, in the three houses that have
  one, to the upper room. A wall and a counter stopped it.
- One cloth post stood in front of a landing, and the avatar passed through it.
  That cloth has since moved 2.5 studs forward and was checked again below.

### Ladders and other sizes

The ladders and other sizes were checked in Studio 0.751.0.7511598 on 2026-12-24.
The climb was repeated in Studio 0.751.0.7511605 on 2026-12-28. Both ran on Windows.

Three-storey houses, one as exported, one turned by 90 degrees and one scaled by
1.5 in the recipe:

- The import gave 6 MeshParts. The script placed 171 boxes and 3 ladders at scale
  1 without a warning. The trusses were 10, 10 and 16 studs long and ended at the
  terraces, at Y = 20, 20 and 30.
- One Undo removed the folder and restored materials, anchoring, collisions,
  queries and touches. Two runs left one folder with 3 trusses.
- On a copy turned by 37 degrees and scaled by 1.5, the trusses were 16, 16 and 22
  studs long. The script warned about the scale, as expected.
- An avatar went up the outside stairs and the ladder, through the parapet gap,
  into the upper room and back onto its terrace in one run. This worked on the house
  as exported, three times in a row, on the turned house and on the copies of both.
  The enlarged house and its copy were climbed from the foot of the ladder. One
  earlier run stopped before the stairs as the playtest started. It did not recur.
- The avatar also left the upper terrace and reached the lower one at full health.
  It was not seen climbing down rung by rung.

One-storey and two-storey `adobe`, `dome width=28 rise=1.4`, `windtower height=44`
and `stall width=14`:

- The import gave 10 MeshParts and the script placed 137 boxes.
- An avatar entered both houses, the dome and the tower, reached both terraces and
  the upper room of the two-storey house, 26 studs wide, and walked behind the
  counter. The front of the counter and a wall of the dome stopped it.
- The way off the landing of the one-storey house was free from Z = -6.1 to -3.7,
  with the first cloth post at Z = -2.2. That house was 18 studs wide. The posts
  keep the same place next to the landing at every width.

On the bazaar, the script placed 279 boxes and 1 ladder. One Undo restored
everything.

### Camera inside buildings

The camera was turned once around with the arrow keys on 2026-12-28, in the default
Zoom mode, with the avatar in the middle of the room and the zoom at 12.5 studs.
Each row holds about 60 frames.

| Room | Distance in studs | Frames outside |
| --- | ---: | ---: |
| Closed room of opaque Parts, 16 by 16 by 12 studs | 8.3 to 11.4 | 0% |
| Same room with a door of 5 by 7.8 studs | 8.3 to 12.4 | 13% |
| House with its invisible boxes | 12.3 to 12.6 | 100% |
| House with opaque boxes | 7.1 to 12.5 | 24% |
| House with opaque boxes, camera starting inside | 7.1 to 12.4 | 12% |
| House with its invisible boxes, Invisicam mode | 12.4 to 12.5 | 100% |

Invisicam faded no mesh. Opaque boxes hold the camera most of the time, but they
would show, so the boxes stay invisible. The dome and the tower were not measured
with this method.

## Python

`studkit.studio.studio_script(data)` returns the script for the result of
`build()`. It raises ValueError without collision boxes. Names are embedded as
escaped strings and numbers are rounded to six decimals.

To run the Luau tests, install a
[Luau release](https://github.com/luau-lang/luau/releases) and set
`STUDKIT_TEST_LUAU` to the `luau` executable, or put it on PATH. The tests are
skipped otherwise.
