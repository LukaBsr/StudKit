# Upload a GLB to Roblox

This optional command creates one Roblox model from one GLB through the Open
Cloud Assets API. It is separate from every other command. Checking, building,
previewing and the MCP server never call it.

**This command has not been run against the live Roblox service.** It follows
the public API documentation and is tested against a local stand-in server.
Try it first with a small model you can afford to archive. The endpoints are
marked beta and can change.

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
orientation in Studio. The [collision script](studio.md) remains a separate
step and has not been tried on a model uploaded this way.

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
