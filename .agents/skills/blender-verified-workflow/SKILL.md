---
name: blender-verified-workflow
description: Use when editing Blender scenes, importing meshes, creating procedural geometry, exporting STL, or rendering evidence views; provides non-destructive checkpoints, explicit units, evaluated-geometry audits, and export round-trip verification.
---

# Verified Blender Workflow

Follow `../../AGENTS.md`. Blender supports mesh/organic authoring and visualization;
use a BREP CAD backend for genuine STEP and dimension-critical mechanical solids.
This workflow does not assume a Blender MCP installation.

## 1. Discover and Inspect

Identify the Blender executable/version or the actually exposed MCP tools and
schemas. Test read-only scene inspection before mutations. Record the current
file, dirty state, scene units, selected/active objects, modes, collections,
modifiers, cameras, object transforms, and intended task objects.

For headless work use an isolated process with a saved input copy. Never reset or
clear a user's live scene. Scene-mutating calls must be sequential, not delegated
concurrently. External `bpy` execution is code execution, not a sandbox.

## 2. Checkpoint and Declare Units

Before mutation, save a unique copy under `artifacts/<task-id>/<revision>/` and
verify it exists. Preserve the user's current file path. Bundled helper:
`../blueprint-to-3d-model/blender_scripts/checkpoint.py --outdir <checkpoint-dir>`.
Helper arguments go after Blender's `--` separator.

Two conventions are valid, but never mix them silently:

| Coordinates | Scene scale_length | Expected 20 mm edge | STL numeric export |
|---|---|---|---|
| Millimetres | 0.001 | 20 Blender units | Factor 1, no scene-unit factor |
| Metres | 1.0 | 0.020 Blender units | Factor 1000, no scene-unit factor |

`scale_length` describes physical size; changing it does not move vertices.
For scene-consistent physical measurements use
`world_coordinate * scene.unit_settings.scale_length * 1000` in mm.
For unitless STL/OBJ ask or derive source units; do not assume every asset is mm.
glTF conventionally uses metres and its importer performs axis/unit handling;
verify rather than applying a second conversion.

The import helper intentionally handles only STL and OBJ. It requires explicit
`--scale` (source numeric coordinates to scene coordinates), isolates imported
objects in a new collection, and does not change scene units or apply transforms
to existing objects. 3MF needs a separately verified importer, including assembly
units/transforms; an invented `bpy.ops.import_mesh.3mf` operator is not a fallback.

## 3. Build in Reversible Increments

Create task-owned collections and stable semantic object names. Build envelope,
datums, and critical features before cosmetic detail. Use local functions and
explicit data access where practical; operators need correct mode, active object,
selection, and context. Keep parameters and random seeds reproducible.

Inspect booleans with sections: a visible cutter or intersecting shell does not
prove a successful difference/union. Preserve source objects and modifiers. For remeshing
or decimation, use the verified Smart Remesh pipeline (`python3 scripts/remesh.py` or
`bpy.ops.mesh.quadremesh_*`); Smart Remesh creates non-destructive `<name>_S-Remesh` or
`<name>_Rebuilt` duplicates and supports `mesh.quadremesh_restore`. Always compare
dimensions and features afterward. Never auto-fill functional openings or smooth away threads.

## 4. Audit Evaluated Geometry

Run `../blueprint-to-3d-model/blender_scripts/audit_scene.py` with
`--collection <task-collection> --output <report-path>`.
It reads evaluated mesh objects, including modifiers and world transforms, and
reports dimensions in mm, edge topology, degenerates, winding consistency, and
signed volume. It fails for empty/invalid printable mesh geometry.

Its checks are deliberately limited: no certified wall-thickness measurement,
self-intersection detection, collision proof, or mechanical qualification. Expand
instances/curves to explicit mesh copies before this audit when they are outputs;
do not assume object-instance geometry is included. Use independent feature tests
from `parametric-tdd-and-qa` for the actual spec.

## 5. Export and Round Trip

Duplicate only intended task geometry into an export scene/collection; evaluate
modifiers and transforms there. Confirm operator availability and properties for
the installed Blender version. Set explicit selection scope, unit scaling, axes,
and absolute output path. Save the editable `.blend` separately from flattened
mesh deliverables. Do not promise STEP from a Blender mesh export.

Run headless scripts with Python failures propagated:

```bash
"<blender-binary>" --background "<input-copy.blend>" --python-exit-code 1 --python "<trusted-script.py>" -- <script-arguments>
```

Use a tool timeout and retain logs. A zero process exit code is necessary but
insufficient: require a fresh nonempty export, load it independently, and check
expected dimensions, part count, topology, and required features. First test an
export route with a known 20 mm cube to expose 1000x scale errors.

## 6. Evidence Views and Handoff

Run `../blueprint-to-3d-model/blender_scripts/render_matrix.py` with
`--collection <task-collection> --outdir <fresh-render-dir>`.
It creates temporary evaluated mesh copies and fitted orthographic front, right,
top, and isometric views in a separate scene, leaving the source camera/render
settings unchanged. Neutral workbench views are shape evidence, not final art.

Inspect images, not just file existence. Look for wrong proportions, lost holes,
floating components, clipped geometry, and hidden functional surfaces. Add section
views or reference-matched cameras as needed; an isometric picture alone cannot
prove fidelity. Rendering must not alter geometry after its QA hash is recorded.

Deliver editable source, validated export, views, parameters/versions, units and
transform record, manifest hashes, and gate evidence. Use the slicing skill only
if print preparation is requested. After three unsuccessful targeted repairs,
stop and report the failing measurement instead of repeatedly regenerating.
