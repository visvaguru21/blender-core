# Blender Core Automation Pipeline

> 📌 **Active scope:** Blender-first scene creation and modification through a configured Blender MCP connection. See [Supported Scope](docs/SCOPE.md).

This repository contains Blender scene helpers, reusable assets, geometry checks,
and artifact evidence for a Blender-MCP-centered workflow. Historical OpenSCAD,
Fusion, ParamaCraft, and print-optimization code remains available for reference
but is not part of the supported product path.


## Repository Structure

- `src/blender_core/`: Blender workflow support, runtime records, and retained legacy adapters.
- `scripts/`: Standalone Blender helpers; legacy CAD/slicer entry points are out of scope.
- `assets/`: 3D models, fonts, and branding graphics.
- `docs/`: Documentation and guides.

## Setup

For the supported boundary and retired workflow list, see [Supported Scope](docs/SCOPE.md).
For the audited architecture and implementation limitations, see [Repository Analysis](docs/REPOSITORY_ANALYSIS.md). OpenCode loads
the project instructions and the current skill registry through `opencode.json` when launched
from this directory. Restart OpenCode after changing skill/configuration files.
See the [Skill Selection Guide](docs/SKILLS_GUIDE.md) for scopes and example prompts,
including template authoring, Geometry Nodes, product rendering, mesh repair,
fit calibration, and print-failure diagnosis.

For local usage, you can install the core Python package in editable mode:

```bash
pip install -e .
```

Install the supported MCP boundary and configure one shared local token before
starting either endpoint:

```bash
pip install -e ".[mcp]"
export BLENDER_CORE_BRIDGE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
blender-core-mcp
```

Start Blender from an environment containing the same
`BLENDER_CORE_BRIDGE_TOKEN`, then register or run
`src/blender_core/mcp/blender_bridge_server.py` inside that trusted Blender
session. The bridge listens only on `127.0.0.1:9877`, uses the versioned
`blender-core.bridge.v1` protocol, and rejects requests without the token. It
executes authorized Python with Blender's process privileges; authentication is
not process or filesystem isolation.

The optional developer dashboard also defaults to loopback and generates a
separate mutation token when one is not supplied:

```bash
python scripts/web_ui.py
```

Paste the printed token into the dashboard footer before starting a mutation
job. Set `BLENDER_CORE_DASHBOARD_TOKEN` or pass `--auth-token` for a stable
development token.

User-model uploads accept up to 128 MB by default. Set
`BLENDER_CORE_MAX_UPLOAD_BYTES` to change the source-mesh limit and
`BLENDER_CORE_MAX_REQUEST_BYTES` to change the JSON request envelope (192 MB by
default, allowing for base64 expansion).

The incremental runtime architecture and its explicit remaining limitations are
tracked in [Implementation Status](docs/IMPLEMENTATION_STATUS.md).

## Supported usage

- **Blender workflow helpers**: Execute reviewed scripts in `scripts/blender/` via `blender -b -P script_name.py`.
- **Blender MCP**: Use the configured MCP connection as the authoritative interface for scene creation and modification.

OpenSCAD, Fusion, ParamaCraft, optimizer, slicer, and print-performance commands
are retained for historical reference only; they are not supported usage.

The new [Print Assembly Framework](docs/PRINT_ASSEMBLY_FRAMEWORK.md) is an
experimental local extension for previewing planar splits, removable connectors,
color-separated solids and measured slice comparisons. Its limits and approval
workflow are documented separately from the supported product paths.
