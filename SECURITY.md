# Security

Report vulnerabilities privately through GitHub's **Security → Report a vulnerability** if available. Otherwise contact the maintainer through the [profile](https://github.com/LukaBsr) to arrange private disclosure. Do not put sensitive evidence in a public issue.

Include the affected revision, platform and a minimal sanitized reproduction. The main development branch receives fixes.

Python packs run local code with your permissions, even during validation. Inspect them before use. Build in a dedicated directory and use a trusted Blender executable.

## Roblox API key

Only the optional [upload command](docs/publish.md) uses a key. It reads `ROBLOX_API_KEY` from the environment, sends it only to apis.roblox.com and does not store or print it. Other commands never read it, but Python packs and other programs started from the same shell can. Set the variable just before an upload and remove it afterwards.

Give the key asset:read and asset:write only, with an expiration date. If it leaks, delete or regenerate it in the Creator Dashboard first, then check your recent creations. Never include a key in a report.
