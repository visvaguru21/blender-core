---
name: paramacraft-template-authoring
description: >-
  Use for reusable ParamaCraft templates, OpenSCAD Customizer controls, and build123d
  parameters, including sliders that do not affect output. Verify catalog/runtime
  agreement and variants; not generic one-off mesh editing.
---

# ParamaCraft Template Authoring

Follow repository-root `AGENTS.md`.

## Inspect the Runtime Contract

Read the actual versions of:

- `src/blender_core/paramacraft/catalog.py`
- `src/blender_core/paramacraft/engine.py`
- `src/blender_core/paramacraft/models.py`
- `src/blender_core/openscad/openscad_parser.py`

Inspect built-in registration, configured user directories, source-path precedence, supported backends, and export behavior. Do not assume a file dropped into the built-in folder is registered.

Treat Python template execution as unrestricted unless actual isolation proves otherwise. Separate globals dictionaries do not create a sandbox.

## Author and Test

1. Define meaningful controls, types, units, defaults, bounds, and relational constraints.
2. Preserve supported metadata syntax. Inspect OpenSCAD Customizer parsing and build123d `params.get("name", default)` extraction behavior.
3. Validate finite values and types before coercion; reject unknown keys and invalid combinations.
4. Separate exposed controls from derived geometry and tessellation.
5. Escape user text for the actual language context. Argument arrays alone do not sanitize OpenSCAD expressions.
6. Assign the finished build123d shape to `part` when that is the confirmed executor contract. Use supplied export destinations, not fixed task paths.
7. Test defaults, relevant bounds, coupled boundaries, and invalid inputs. Prove every control changes the intended feature.
8. Verify catalog metadata against execution and reopened exports.
9. Inspect supported CLI behavior before using:

       python3 scripts/paramacraft.py --help
       python3 scripts/paramacraft.py list

10. Treat default-only `qa` and `--print-opt` stage labels as insufficient variant/optimization evidence. Start a server only when requested; prefer confirmed loopback binding.

## Output

Return requested template/configuration changes, controls and constraints, source hash, tested parameter matrix, actual exports/previews, measured gates, and missing dependencies.

OpenSCAD does not establish genuine STEP output. A “threaded” template needs tested threads or explicit omission.

### Examples

- Input: “The compartment slider changes but the mesh doesn't.”
  Output: Catalog-to-runtime parameter trace and geometric response regression.
- Input: “Allow any wall thickness.”
  Output: Finite/type validation and relational constraints that reject collapsed cavities.
