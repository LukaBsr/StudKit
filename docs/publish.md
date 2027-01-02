# Upload a GLB to Roblox

This optional command creates one Roblox model from one GLB through the Open
Cloud Assets API. It is separate from every other command. Checking, building,
previewing and the MCP server never call it.

One small model was [uploaded to the live service](#live-check) on 2026-12-29. The
automated tests only use a local stand-in server. Start with a model you can afford
to archive. The endpoints are marked beta and can change.

**Models with glow colors lose their emissive texture in an upload.** The collision
script repairs them. See [Glow](#glow).

```sh
python -m studkit examples/inns/wayfarer.stud --mode native --out build
studkit-publish build/Wayfarer/Wayfarer.glb --user 1234567 --dry-run
```

`python -m studkit.publish` is the same command from a checkout. The dry run
checks the file, shows what would be created and contacts nothing. It needs no
key. Remove `--dry-run` to upload.

| Option | Meaning |
| --- | --- |
| `--user ID` or `--group ID` | Owner of the new model, required |
| `--name TEXT` | Model name, the file name by default |
| `--description TEXT` | Up to 1000 characters |
| `--dry-run` | Check and show, send nothing |
| `--yes` | Upload without the confirmation prompt |

Without `--yes` the command asks before sending. It stops if there is no
terminal to ask on.

## Create a key

1. Open [API Keys](https://create.roblox.com/dashboard/credentials?activeTab=ApiKeysTab)
   in the Creator Dashboard and create a key for this purpose only.
2. Under Access Permissions add **assets** with **Read** and **Write**
   (`asset:read` and `asset:write`). Add nothing else. Write creates the model
   and Read fetches the result.
3. Set an expiration date. Restrict the IP address if yours is fixed.
4. For a group, Roblox recommends a dedicated account that belongs only to that
   group and holds only the role it needs.

The command reads the key from `ROBLOX_API_KEY` and nowhere else. There is no
option for it. Enter it without leaving it in the shell history, then remove it.

```sh
# bash
read -rs ROBLOX_API_KEY && export ROBLOX_API_KEY
unset ROBLOX_API_KEY
```

```powershell
# PowerShell 7.1 or later
$env:ROBLOX_API_KEY = Read-Host "Key" -MaskInput
Remove-Item Env:ROBLOX_API_KEY
```

The key goes only to apis.roblox.com over HTTPS, through the system proxy if
one is configured. Redirects are refused. It is never printed, and it is removed
from service messages that repeat it.

## What is sent

One multipart request holds the GLB bytes, the name, the description, the owner
ID and an expected price of 0 Robux. Roblox documents that an upload costing
more than the expected price fails. The local file name is used as the default
model name. Its folder is not sent, nor are the recipe or the collision boxes.

The command then asks for the result up to nine times over about two minutes,
longer if the service asks for slower requests. It prints the asset ID and the
moderation state: Reviewing, Approved or Rejected. Reviewing is a normal
result. Roblox says review usually ends within a few hours.

## After the upload

Find the model under Development Items in the
[Creator Dashboard](https://create.roblox.com/dashboard/creations), or under
Inventory > My Packages in the Studio Toolbox. Roblox stores it as a package.

The API has no import settings, unlike the Studio Importer. Check scale and
orientation in Studio. The [collision script](studio.md) remains a separate step. It
worked on the model of the live check.

## Who can use the assets

An upload also creates mesh and image assets. According to the
[Roblox privacy guide](https://create.roblox.com/docs/projects/assets/privacy), new
images, decals and meshes are Open Use by default. Any creator can then use them, and
this cannot be undone.

The Asset Privacy setting in the Creator Dashboard, under Settings > Advanced, makes
new ones Restricted. It only applies to assets created after it is enabled. The guide
does not say whether it covers uploads through Open Cloud.

On 2027-01-02, an image of the first upload and a mesh of the second were Restricted. So
was the first model, which has its own setting. Asset Privacy was enabled on that account,
but the date it was enabled is not known. An upload with the setting disabled was not
tested. Enable it before your first upload, then look at the access of the new assets.

## Glow

The service breaks the emissive texture of glow meshes. The SurfaceAppearance keeps
its color map, but its emissive mask names a small number such as `rbxassetid://7`
that is no asset. Studio reports missing textures, and the mesh turns gray even with
the Neon material. The same file imported by hand in Studio is correct.

Five ways to store the texture in the GLB were uploaded on 2026-12-30: shared with the
color, as a second entry, as a copy, as a copy with another encoding and as a slightly
different image. All five arrived broken, so storing it differently does not help. The
defect is on the side of Roblox and was still there on 2026-12-30. It was not reported to
Roblox. This warning stays until an upload arrives with a valid mask.

The [collision script](studio.md#glow) repairs this. Every glow mesh holds one color, so
the script can give it that color and the Neon material, and it shines. Use a GLB and a
script from the same export. Files from version 0.17.0 or earlier can hold several colors
in one mesh. Those get their texture back, but no light. Export and upload such a model
again to repair it. A model with one glow color per mesh only needs the new script.

No model with several glow colors has been uploaded yet. Its repair was only tried in
Studio with a broken mask set by hand.

Without `collisions automatic` there is no script, so import such a model by hand.

## Live check

The upload ran on Windows on 2026-12-29 with version 0.17.0. It was compared with a
manual import of the same file in Studio 0.751.0.7511605. The model had 688 triangles
in a file of 52,472 bytes, with a flight of stairs, a street lamp and two chairs.

- The dry run sent nothing. One upload was accepted, returned an asset ID and was
  reported as Approved.
- The model was loaded with InsertService. Its scale, size, 5 MeshParts, names,
  hierarchy, positions and orientations matched the manual import. The colors of the
  stairs, roof and post looked the same.
- The emissive mask was broken, as described under [Glow](#glow).
- The Asset Manager lists the dependencies of the upload as `image` and `mesh`. After
  a manual import they keep names such as `StreetlampMesh1Glow`.
- The collision script placed 7 boxes at scale 1 without a warning and set the glow
  mesh to Neon.

A second upload on 2026-12-30 held five street lamps that only differed in their glow
texture. It was accepted within seconds and reported as Approved. Size and color maps
were right and all five emissive masks were broken. The collision script repaired all
five and one Undo restored them. A manual import of the same file was correct.

On 2027-01-02 the first model was still in the Creator Dashboard, without a moderation
warning on its page. The page did not show the Approved state.

The Toolbox was not checked.

## Limits

- Files up to 20 MB, counted as 20,000,000 bytes. Only glTF 2.0 binaries are
  accepted. Their structure is checked, not every accessor.
- Roblox documents a limit of 20,000 triangles per mesh. The command does not
  check it.
- Roblox documents no name length limit. A name it refuses returns HTTP 400.
- Every upload creates a new model. Roblox accepts updated content only as FBX,
  so a GLB cannot replace an existing asset.

## When it fails

Exit code 2 means the arguments, file or key variable were rejected before
sending. Exit code 1 means the upload was cancelled, refused, failed, rejected
by moderation or has an unknown outcome.

An upload is never repeated automatically. After a timeout, a lost connection
or a server error, the model may exist. Look in the Creator Dashboard before
you try again, or you may create a duplicate. The same applies when an accepted
upload shows no result in time.

| Reply | Check |
| --- | --- |
| 400 | Owner ID, name, description, or an upload that is not free |
| 401 | The key is valid, enabled, not expired and allowed from this address |
| 403 | Both scopes, and permission to create assets for this owner |
| 429 | Wait before trying again |

Keys expire after 60 days without use.

Sources, read in December 2026: the
[assets guide](https://create.roblox.com/docs/cloud/guides/usage-assets), the
[Assets API reference](https://create.roblox.com/docs/reference/cloud/assets/v1) and
[API keys](https://create.roblox.com/docs/cloud/auth/api-keys).
