---
name: blender-verified-workflow
description: >-
  Use for Blender scene edits, mesh imports, procedural modeling, evidence views,
  and exports, especially unexpected scale or stale scene results. Preserve the
  active project and verify evaluated output; do not promise mesh-derived STEP.
---

# Verified Blender Workflow

Follow repository-root `AGENTS.md`, including its single working-file and recovery contract.

## Discover and Protect

Inspect Blender version/executable or exposed bridge schemas. Begin with read-only inspection of file path, dirty state, mode, selection, collections, modifiers, cameras, transforms, units, and task-owned objects.

For explicit, routine project operations, keep the control path proportional:

- Use `blender_project_save_and_new` for “save the open project and create a new project.” It saves and switches projects in one MCP request and uses `read_homefile`, which preserves the enabled bridge add-on.
- Do not call `read_factory_settings` in an interactive MCP session; it can disable the add-on and drop the connection.
- Do not add separate preflight and postflight calls when the atomic tool returns the saved path and new-project state. Only inspect first when the current project may be untitled and no save path was supplied.
- Batch related simple mutations into one supported batch or reviewed script call. Each extra agent/tool cycle adds orchestration latency far beyond Blender execution time.

Never clear the user's live scene. Serialize mutations. Use the established working `.blend`; protect originals and obtain permission before extra file creation when required. The bundled checkpoint helper is optional and subject to this contract, not a mandate to create versioned files.

For headless work, use an approved saved task-owned input and prevent concurrent writes. External `bpy` execution is not sandboxed.

## Declare Units

| Coordinate convention | `scale_length` | Numeric 20 mm edge | STL export conversion |
|---|---|---|---|
| Millimetres | 0.001 | 20 | Factor 1, no additional scene-unit factor |
| Metres | 1.0 | 0.020 | Factor 1000, no additional scene-unit factor |

For scene-consistent physical measurements:

$$
\text{millimetres}=\text{world-coordinate value}\times\text{scale_length}\times1000
$$

Changing `scale_length` does not move vertices. Confirm source units for STL/OBJ. Verify glTF importer conversion before adding another scale/axis transform.

The supplied import helper is described as STL/OBJ-only with explicit `--scale`; inspect it before use. Discover a real 3MF importer rather than inventing an operator.

## Build and Audit

1. Use task-owned collections and semantic object names.
2. Build envelope, datums, and critical features before cosmetic detail.
3. Use explicit data access where possible; verify operator context.
4. Inspect Boolean sections. Visible cutters do not prove subtraction.
5. Preserve source geometry and modifiers. Use remeshing only after discovering its actual extension/CLI and agreeing feature-error limits.
6. Inspect the bundled `audit_scene.py` before invoking it with supported `--collection` and `--output` arguments.
7. Measure evaluated world-space meshes. Explicitly convert/export instances or curves when necessary.
8. Treat topology audit coverage as limited; add independent feature, wall, or self-intersection checks as required.

Bundled helper candidates are under `.agents/skills/blueprint-to-3d-model/blender_scripts/`: `checkpoint.py`, `audit_scene.py`, and `render_matrix.py`. Resolve their paths from the repository root.

## Export and Round Trip

Use an export copy/collection containing only intended objects. Verify installed export operators, selection scope, axes, scaling, and absolute destination.

For inspected headless scripts, propagate Python failures:

    "<blender-binary>" --background "<input-copy.blend>" --python-exit-code 1 --python "<trusted-script.py>" -- <script-arguments>

Use timeouts and retain logs. Require a fresh, nonempty, independently reopened artifact with correct dimensions, count, topology, and features. Test unfamiliar export routes with a known 20 mm cube.

Preserve editable source separately from flattened output. Blender mesh export does not produce genuine editable BREP STEP.

## Evidence and Output

Use neutral fitted views where applicable; inspect the images for missing holes, wrong proportions, floating parts, clipping, and concealed features. Add sections or reference-matched cameras when needed.

Return actual source/export paths, hashes, units/transforms, parameters/versions, evidence views, and gate table. Stop after three unsuccessful targeted repairs. Run slicing only when print preparation is in scope.

### Examples

- Input: “The STL is 1000 times too small.”
  Output: Coordinate/export-factor diagnosis and known-size round-trip test before re-export.
- Input: “Change the fillet again in this project.”
  Output: Same working `.blend`, reversible scoped edit, protected-feature rechecks, no automatic `_v3` file.
