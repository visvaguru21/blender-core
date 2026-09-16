---
name: blender-geometry-nodes
description: >-
  Use for procedural Blender arrays, repeated parts, fields, patterned surfaces,
  and node-generated meshes, including missing instances in exports. Not a
  substitute for precise BREP CAD or an unnecessary rewrite of static geometry.
---

# Geometry Nodes for Reproducible Models

Follow repository-root `AGENTS.md` and `blender-verified-workflow`.

## Workflow

1. Define source geometry, units, coordinate space, controls, component count, seed, and preview/export budgets. Decide whether repetitions remain separate or become one printable solid.
2. Inspect the installed Blender node identifiers, sockets, and interface API. Do not guess socket indices or modifier keys.
3. Create a task-owned group without modifying shared groups. Expose meaningful controls with units, bounds, and invalid-input behavior.
4. Build and evaluate the minimal input-to-output path, then add one stage at a time. Use semantic node/frame names.
5. Record field domains, component types, transforms, and attribute lifetime.
6. Estimate instance and topology growth before realization/subdivision. Bound expensive controls and use timeouts.
7. Keep preview instances where useful; realize an export copy only when required. Joining overlapping geometry is not a Boolean union.
8. Record external objects/textures and seeds. Scope determinism to graph, inputs, Blender version, and dependencies.
9. Test default, boundary, and invalid values. Measure actual evaluated dimensions, spacing, counts, and feature response.
10. Independently audit explicit export meshes with `parametric-tdd-and-qa` and a known-size export round trip.

## Output and Fallback

Return editable graph/project, control table, dependencies, seed/version, preview/export settings, evaluated measurements, and gate results. Include a creation script only when requested.

If an API or node is unavailable, propose a supported alternative and disclose any changed behavior; otherwise mark the affected deliverable `BLOCKED`.

### Examples

- Input: “Repeat these vents, but the STL has only one.”
  Output: Inspect instance/export handling, realize a task-owned export copy, verify vent count and openings.
- Input: “Set the grid resolution extremely high.”
  Output: Complexity estimate and bounded alternative before costly evaluation.
