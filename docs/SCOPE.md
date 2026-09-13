# Supported Scope

This repository is currently scoped to a Blender-first workflow:

`request -> Blender MCP -> active Blender scene -> evaluated geometry -> snapshot/render/export`

The supported product path is creating and modifying 3D scenes and models in
Blender through a configured Blender MCP connection. Blender is the geometry
authority. A supported workflow must identify the active scene, preserve a
before-change snapshot, apply an explicit change, inspect the evaluated result,
and record the resulting artifacts.

## In scope

- Blender scene and mesh creation/modification.
- Blender MCP connection and tool-contract integration.
- Reusable, parameterized Blender scripts and scene assets.
- Evaluated-geometry checks, render evidence, export round trips, and snapshots.
- Artifact paths, hashes, task identity, and lightweight evidence records.

## Out of scope for the active product path

The following remain in the checkout as historical or experimental material, but
must not be presented as supported production workflows:

- OpenSCAD and build123d as alternate geometry authorities.
- Fusion 360 MCP/HTTP integration.
- ParamaCraft Studio, editable executable templates, and its web server.
- The standalone `optimizer/` and `tools/print_opt/` optimization pipelines.
- Bambu slicer bridges, adaptive 3MF optimization, and physical print claims.
- The standalone React optimizer UI as a production feature.
  *Exception*: `scripts/web_ui.py` and the `frontend/` application are authorized
  development tooling to host the developer architecture dashboard, live system doctor,
  benchmark runner, and repository capability explorer. The legacy FDM optimizer is
  retained as an embedded "Optimizer Studio" tab within this dashboard for historical
  reference and Playwright compatibility, and is not itself a supported production
  workflow.
- The Antigravity/Chrome capture bridge as a reconstruction system.
- Generic multi-backend code generation and backend-selection routing.
- Blueprint reconstruction claims that are not executed through Blender MCP.

These paths are not deleted in this scope change. They are retained only for
reference, fixture migration, or a future separately owned package. New product
features and documentation should not add dependencies on them.

## Scope gate

An implementation is not considered part of the supported product unless it can
be exercised through the Blender-MCP path and produces inspectable Blender scene
state plus independently verifiable artifacts. Simulated slicer metrics,
placeholder FEA, source-string generation, and unexecuted recommendations do not
meet this gate.
