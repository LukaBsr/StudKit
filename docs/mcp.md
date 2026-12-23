# Local MCP server

From a virtual environment in the checkout, run `python -m pip install ".[mcp]"`. Register the executable with Codex, substituting the absolute path to a dedicated model directory.

```sh
codex mcp add studkit -- studkit-mcp --root "/absolute/path/to/models"
```

Use the absolute path to the installed studkit-mcp executable if Codex starts outside that environment. Restart the client and check tool discovery. The server uses standard input and output and opens no network listener. The optional dependency is unnecessary for the regular CLI.

The recipes tool lists up to 100 candidate files by relative path, starting with the top level and then one folder level at a time in name order. It skips hidden folders, folders named build and linked folders, and reads at most 1,000 folders. A file beyond these limits can still be addressed by its relative path.

The catalog tool lists the available models. Pass a model name for its parameters, defaults and accepted values. The text is the same as [studkit --models](catalog.md) and includes a pack enabled at startup.

Use validate to check a recipe without writing files. Use export_native to refresh generated files in build/<model>. Both accept recipe and optional variant. The export response points to the GLB with its sidecars in the same directory. Reserve build for generated content. Repeated exports replace files of the same name.

Use inspect_model for compact bounds, triangle counts, material names and collision counts. Use preview_model to save an offline viewer. To capture a PNG, install `.[mcp,capture]`, pass --browser with an absolute Chromium executable path at startup and supply a view (iso, front, side, top or back). Captures are saved alongside the HTML at 1600 × 1200. Tools return relative paths so binary files stay out of the conversation.

Only the operator can enable a trusted Python extension with --pack relative/to/pack.py at startup. Extensions execute as local Python code with the operator's permissions. Choose a trusted project containing only files intended for the agent.

## Token comparison

Install `.[benchmark,mcp]` and run `python -m benchmarks.mcp_cost`. The default fixture is examples/arcade.stud. Pass another recipe as a positional argument, with optional --pack and repeatable --asset paths. Inputs are staged in a temporary directory by basename. Use distinct filenames. Optional --browser and --captures DIRECTORY exercise inspection and PNG capture outside the comparison.

| Arcade task | CLI request + result | MCP request + result |
| --- | ---: | ---: |
| Validate | 8 + 6 | 14 + 6 |
| Native export | 8 + 6 | 15 + 9 |
| HTML preview | 11 + 8 | 15 + 8 |
| Total | 47 | 67 |

Measured using o200k_base, tiktoken 0.14.0 and MCP SDK 1.30.0. Clients can defer or cache the tool definitions. The benchmark counts CLI command strings and stdout versus compact tool names, arguments and text responses. It normalizes temporary paths to project-relative paths and omits the test harness, client wrappers, protocol framing, setup and model reasoning. Pack configuration occurs once at server startup and appears in each applicable CLI command. The CLI may print extra statistics for scenes. These are estimates of visible text, not billed tokens.

The table compares the three tasks above. The catalog tool does not change their requests or results.

Discovery was measured at 407 tokens for the five tools that existed before catalog was added and recipes covered nested folders. That count has not been repeated. The compact definitions grew from 1,780 to 2,003 bytes with the sixth tool. The benchmark now prints the current token count as schema, the number of tools, and under discovery the cost of listing every model and of describing hall. The two answers are 1,713 and 345 bytes, identical in the CLI and MCP server.

Validation summaries and catalogue answers must agree. Each run compares native artifacts and HTML byte for byte. The CLI uses fewer tokens on this example. MCP offers direct discovery and structured arguments when integrating tools into an agent.
