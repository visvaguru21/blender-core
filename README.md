# Blender Core Automation Pipeline

> 📖 **Looking for the complete beginner-to-expert guide?** Read the [**Master Playbook**](docs/MASTER_PLAYBOOK.md) for full end-to-end workflows, 7 core engines, copy-paste prompts, and use cases!

This repository contains tools for automating 3D modeling pipelines using Python, OpenSCAD, and Blender, complete with Fusion 360 MCP capabilities.


## Repository Structure

- `src/blender_core/`: Main Python package containing OpenSCAD workflows, Bambu slicing integration, and MCP clients.
- `scripts/`: Standalone execution scripts for Blender (bpy) and Fusion 360.
- `assets/`: 3D models, fonts, and branding graphics.
- `docs/`: Documentation and guides.

## Setup

For the audited architecture, implementation limitations, and upgraded agent
workflows, see [Repository Analysis](docs/REPOSITORY_ANALYSIS.md). OpenCode loads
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

## Usage

- **OpenSCAD Workflows**: Import components from `blender_core.openscad`
- **Blender Scripts**: Execute scripts in `scripts/blender/` directly via `blender -b -P script_name.py`
