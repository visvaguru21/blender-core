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
the project instructions and 13 skills through `opencode.json` when launched
from this directory. Restart OpenCode after changing skill/configuration files.
See the [Skill Selection Guide](docs/SKILLS_GUIDE.md) for scopes and example prompts,
including template authoring, Geometry Nodes, product rendering, mesh repair,
fit calibration, and print-failure diagnosis.

For local usage, you can install the core Python package in editable mode:

```bash
pip install -e .
```

The incremental runtime architecture and its explicit remaining limitations are
tracked in [Implementation Status](docs/IMPLEMENTATION_STATUS.md).

## Supported usage

- **Blender workflow helpers**: Execute reviewed scripts in `scripts/blender/` via `blender -b -P script_name.py`.
- **Blender MCP**: Use the configured MCP connection as the authoritative interface for scene creation and modification.

OpenSCAD, Fusion, ParamaCraft, optimizer, slicer, and print-performance commands
are retained for historical reference only; they are not supported usage.
