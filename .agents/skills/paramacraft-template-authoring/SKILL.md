---
name: paramacraft-template-authoring
description: Use when creating or customizing ParamaCraft templates, OpenSCAD Customizer controls, or build123d parameterized models; aligns catalog metadata with executable parameters and tests valid and invalid variants.
---

# ParamaCraft Template Authoring

Follow [operating rules](../../AGENTS.md). Use this for reusable template behavior,
not generic requirements gathering or one-off mesh edits. Resolve design intent
with [CAD specification](../cad-spec-driven-design/SKILL.md) when needed.

## Inspect the Actual Contract

Read the relevant template and these repository-root paths before editing:

- `src/blender_core/paramacraft/catalog.py`: discovery, metadata, parameter parsing.
- `src/blender_core/paramacraft/engine.py`: injected variables and export behavior.
- `src/blender_core/paramacraft/models.py`: supported metadata and parameter types.
- `src/blender_core/openscad/openscad_parser.py`: Customizer syntax actually parsed.

Built-ins live in `src/blender_core/paramacraft/templates/`; custom templates are
discovered from the configured user directory. Do not assume dropping a new file
into the built-in directory registers it: inspect `_load_builtins`. Verify the
resolved source path, especially when a user template shares a built-in ID.

The engine registers OpenSCAD and build123d, not Blender. Python templates execute
with unrestricted `exec`; a separate globals dictionary is not a sandbox. Review
code before running it, use trusted local files, and avoid network exposure.

## Author a Predictable Template

1. Specify the smallest useful controls with names, units, types, defaults, bounds,
   and dependent constraints. Separate exposed controls from derived geometry.
2. For OpenSCAD, use supported Customizer comments and `assert` for invalid
   combinations. Keep compile-time parameters distinct from tessellation controls.
   Inspect string escaping for user text before passing it through `-D`; argument
   arrays prevent shell interpolation but do not sanitize OpenSCAD expressions.
3. For build123d, use simple literal `params.get("name", default)` declarations
   where metadata extraction expects them. Its regex cannot reliably parse
   arbitrary Python expressions. Check inferred metadata instead of trusting it.
4. Validate types before coercion: booleans are not meaningful compartment counts,
   strings are not automatically numbers, and all dimensions must be finite.
   Reject unknown keys and invalid coupled parameters rather than silently ignoring
   them. Current engine default merging alone does not enforce these constraints.
5. Assign the completed build123d shape to `part`, not an unfinished builder
   context. Let the executor export it using supplied output paths. Do not embed
   fixed task paths or launch external programs from template code.

Prefer one parameterized geometry definition over duplicated presets. Preserve
functional features under variation: holes must remain open, floors continuous,
walls positive, and fillet radii feasible. A template named "threaded" must create
the requested threads or explicitly state that it does not.

## Validate the Catalog and Geometry

Use fresh task revision directories and record template source hash plus the
complete merged parameters. Test defaults, each important bound, coupled boundary
cases, and invalid inputs. For each exposed control, verify the intended geometric
or text change occurs; changing a slider without changing its feature is a failure.

Check catalog labels/types/defaults against actual execution and reloaded exports.
Use [geometry QA](../parametric-tdd-and-qa/SKILL.md) for feature assertions. The CLI
`qa` command builds defaults, so it does not replace variant regression tests.
OpenSCAD does not create genuine STEP; only list outputs that actually exist.

From the repository root, inspect the supported CLI before running builds:

```bash
python3 scripts/paramacraft.py --help
python3 scripts/paramacraft.py list
```

This CLI imports more dependencies than listing alone needs; report missing
dependencies instead of inventing a successful catalog check. For Studio, use
`serve --host 127.0.0.1` if a local server is requested. In UI testing, confirm
rapid parameter changes cannot display a stale result as the latest variant.

## Deliver

Return the reusable template, any required catalog metadata, controls/constraints,
tested parameter matrix, measured results, and representative previews. Handoff
to [print audit](../print-performance-audit/SKILL.md) for manufacturing claims.
Do not use the current `--print-opt` wrapper's stage label as optimization proof.
