# Supported Scope

This repository supports two local geometry authorities with explicit contracts:

`request -> Blender MCP -> active Blender scene -> evaluated geometry -> snapshot/render/export`

or:

`request -> build123d CAD spec -> task-owned artifact -> portal viewer/comment -> regenerated artifact`

or:

`user mesh upload -> task-owned normalized artifact -> portal spatial comment -> reversible offset preview -> accept/export`

The Blender path remains the authority for mesh/scene editing. The build123d
path is the authority for bounded, dimensioned parametric solids and persists
STL artifacts plus revision-bound spatial comments. Comments do not silently
mutate a build123d model; the next parametric regeneration must map them to a
named feature or dimension.

The local launcher (`python3 scripts/launch.py`) opens a task-based start screen.
Its beginner example uses the existing build123d path. Lithophanes remain
experimental, and advanced diagnostics and legacy tools remain separate from
the three entry points. The launcher does not configure the live Blender bridge.

## In scope

- Blender scene and mesh creation/modification.
- Blender MCP connection and tool-contract integration.
- Reusable, parameterized Blender scripts and scene assets.
- Evaluated-geometry checks, render evidence, export round trips, and snapshots.
- Artifact paths, hashes, task identity, and lightweight evidence records.
- build123d box, cylinder, and sphere generation through the portal CAD tab.
- build123d artifact snapshots, STL downloads, and revision-bound spatial comments.
- User-owned STL/OBJ/PLY/OFF uploads, millimetre normalization, surface-pinned
  comments, and reversible radius-limited spatial offset previews in the portal.

## Out of scope for the active product path

The following remain in the checkout as historical or experimental material, but
must not be presented as supported production workflows:

- OpenSCAD as an alternate geometry authority.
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
- Generic multi-backend code generation and backend-selection routing outside the
  explicitly supported build123d portal path.
- Blueprint reconstruction claims that are not executed through Blender MCP.

These paths are not deleted in this scope change. They are retained only for
reference, fixture migration, or a future separately owned package. New product
features and documentation should not add dependencies on them.

## Experimental print assembly extension

The preview-first local package `blender_core.print_assembly` is a separately
owned experimental extension requested on 2026-10-15. It supports bounded planar
decomposition, removable connector previews, closed color solids and real local
slice comparisons. It does not depend on the historical optimizer or slicer
pipelines and does not extend the supported portal path. See
[Print Assembly Framework](PRINT_ASSEMBLY_FRAMEWORK.md) for its exact boundary,
approval contract and outstanding color-segmentation/physical-fit work.

## Scope gate

An implementation is not considered part of the supported product unless it can
be exercised through one of the two supported paths and produces inspectable
scene/artifact state plus independently verifiable artifacts. Simulated slicer
metrics, placeholder FEA, source-string generation, and unexecuted
recommendations do not meet this gate.
