# Local MCP server

From a virtual environment in the checkout, run `python -m pip install ".[mcp]"`. Register the executable with Codex, substituting the absolute path to a dedicated model directory.

```sh
codex mcp add studkit -- studkit-mcp --root "/absolute/path/to/models"
```

Use the absolute path to the installed studkit-mcp executable if Codex starts outside that environment. Restart the client and check tool discovery. The server uses standard input and output and opens no network listener. The optional dependency is unnecessary for the regular CLI.

The recipes tool lists up to 100 top-level candidate files. Nested inputs can be addressed by relative path. Use validate to check a recipe without writing files. Use export_native to refresh generated files in build/<model>. Both accept recipe and optional variant. Reserve build for generated content. Repeated exports replace files of the same name.

Use inspect_model for compact bounds, triangle counts, material names and collision counts. Use preview_model to save an offline viewer. To capture a PNG, install `.[mcp,capture]`, pass --browser with an absolute Chromium executable path at startup and supply a view (iso, front, side, top or back). Captures are saved alongside the HTML at 1600 × 1200. Tools return relative paths so binary files stay out of the conversation.

Only the operator can enable a trusted Python extension with --pack relative/to/pack.py at startup. Extensions execute as local Python code with the operator's permissions. Choose a trusted project containing only files intended for the agent.
