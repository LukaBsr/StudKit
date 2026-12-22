# Local MCP server

From a virtual environment in the checkout, run `python -m pip install ".[mcp]"`. Register the executable with Codex, substituting the absolute path to a dedicated model directory.

```sh
codex mcp add studkit -- studkit-mcp --root "/absolute/path/to/models"
```

Use the absolute path to the installed studkit-mcp executable if Codex starts outside that environment. Restart the client and check tool discovery. The server uses standard input and output and opens no network listener. The optional dependency is unnecessary for the regular CLI.

The recipes tool lists up to 100 top-level candidate files. Nested inputs can be addressed by relative path. Choose a trusted project containing only files intended for the agent.
