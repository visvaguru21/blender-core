---
name: blender-geometry-nodes
description: Use when creating or debugging Blender Geometry Nodes for procedural arrays, patterned surfaces, repeated parts, or parameterized mesh generators; verifies socket contracts, instance handling, bounded complexity, and evaluated exports.
---

# Geometry Nodes for Reproducible Models

Follow [operating rules](../../AGENTS.md) and the scene/unit/checkpoint contract in
[verified Blender workflow](../blender-verified-workflow/SKILL.md). This skill
guides authoring through installed Blender APIs; the repository does not ship a
dedicated Geometry Nodes engine or MCP tool.

## Choose the Right Representation

Use Geometry Nodes when procedural distribution, repetition, or mesh generation
is the main problem. Use build123d for genuine BREP STEP or precise mechanical
features that are simpler as solids. Do not rebuild a clear static model as an
opaque node graph without a reuse or parameterization benefit.

Define the input geometry, units, coordinate space, controls, expected output
dimensions/component count, seed, and preview/export budgets. Ask whether repeated
parts should remain distinct or become a single printable solid.

## Build an Inspectable Graph

1. Inspect Blender version and available node identifiers, sockets, and node-group
   interface APIs. Probe the installed RNA/API instead of assuming socket indices
   or copying version-specific `group.inputs` recipes.
2. Create a uniquely named task-owned group on a source copy. Do not mutate a shared
   node group used by unrelated objects. Expose only meaningful controls with
   documented ranges and units; keep derived constants inside the graph.
3. Build a minimal input-to-output path, evaluate it, then add one functional stage
   at a time. Use semantic node/frame names and explicit links. Bind modifier
   values through actual interface identifiers, not guessed `Socket_2` keys.
4. For fields, state the evaluation domain and component: point, face, spline, or
   instance. Check coordinate transforms and attribute lifetime across conversion
   nodes. An attribute name alone does not establish values on the output domain.
5. Keep instances for efficient previews. Realize only the intended export branch
   or copy when the downstream format/checker requires explicit meshes. Joining
   overlapping geometry is not a Boolean union or proof of a printable solid.

## Control Cost and Determinism

Estimate growth before evaluation: instance count times source mesh complexity,
grid resolution, subdivision levels, and nested repetition. Bound user controls
and distinguish preview from export resolution. Avoid an unbounded realization
or subdivision merely to inspect a shape. Use tool timeouts for headless work.

Set seeds explicitly for stochastic nodes. Determinism is scoped to the saved
graph, inputs, Blender version, and dependencies; do not promise stable point
ordering across versions. Record any external objects, collections, or textures.

## Verify Evaluated Output

Test default, useful boundary, and invalid parameter cases. Compare evaluated
dimensions, component/instance count, spacing, and feature presence against the
contract. Verify controls affect their intended features, not just graph values.

For print output, create an explicit evaluated mesh copy and use
[geometry QA](../parametric-tdd-and-qa/SKILL.md). The bundled scene audit does not
cover arbitrary instances/non-mesh components automatically. Test a known-size
STL round trip and check gaps/overlaps after realization or union. Preserve the
editable graph and source modifiers separately from the flattened export.

## Deliver

Provide the editable `.blend`, graph creation script when requested, control table,
seed/version, dependency list, preview/export settings, and tested outputs. Report
evaluation cost measured on the actual scene if performance was an objective.
If a required node/API is unavailable, offer a supported alternative or mark the
deliverable blocked rather than inventing a tool or silently changing the model.
