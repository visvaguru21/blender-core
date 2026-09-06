# Toolchain and Capability Boundaries

The checkout contains Blender Python helpers, not an implemented Blender MCP
server. `.agents/mcp_config.json` configures Playwright. An external session may
provide Blender tools, but discover their actual names, schemas, transport,
timeouts, permissions, and checkpoint behavior instead of assuming an inventory.

The skill's `scripts/doctor.py` checks local dependencies and a Blender binary;
`mcp_tools_expected` is a static list, not a successful server probe. A passing
doctor is not proof of a usable CAD, render, export, or slicing workflow.

| Output | Producer | Required evidence |
|---|---|---|
| STEP | build123d or verified external BREP CAD engine | Reopen and inspect genuine solid geometry and dimensions |
| STL | CAD mesher or installed Blender STL exporter | Explicit units, fresh export, independent reload |
| Geometry 3MF | build123d Mesher / verified packager | Units, components and transforms; not necessarily printer settings |
| Bambu project 3MF | Repository writer plus target slicer | Profile resolution, part/modifier interpretation, actual slicing |
| GLB/OBJ/FBX | Verified Blender export operator | Axis/unit/material behavior checked in downstream consumer |
| SVG/DXF | CAD projection exporter | Correct view and dimension comparison, not just a file |
| PNG evidence | Blender workflow render helper | Framing and visual inspection of nonempty views |

Read source and `--help` before executing a helper. Use repository-root-relative
script paths in commands and absolute task output paths. Use trusted scripts,
argument arrays rather than interpolated shell strings, bounded runtimes, raw
logs, and `--python-exit-code 1` for headless Blender.

No Blender module blocklist or filesystem sandbox is established by these docs.
Do not execute unreviewed downloaded scripts or expose template-execution servers
to untrusted networks. For scene safety, units, and helper commands, load
`../../blender-verified-workflow/SKILL.md`.
