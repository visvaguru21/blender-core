# Repository Purpose and Capability Audit

Audit date: 2026-09-06. Scope: source-checkout architecture, entry points, main
implementations, skill files/resources/helpers, configuration, and test coverage.
This is not a certification of every template, UI endpoint, or external tool.

## Scope decision

The active product scope is now Blender-first scene creation and modification
through Blender MCP. The OpenSCAD, build123d, Fusion, ParamaCraft, optimizer,
slicer, browser, and generic multi-backend paths described below are retained as
legacy or experimental reference only. They are not supported product workflows.
See [Supported Scope](SCOPE.md).

## Purpose

Historically, Blender Core was a Python-based parametric CAD and FDM
print-preparation toolkit combining multiple backends. The supported direction is
now Blender-first: Blender is the geometry authority and Blender MCP is the
control boundary. The historical backends are not treated as active capabilities.

The useful end-to-end intent is:

`request/reference -> specification -> geometry -> export -> QA -> slicing -> artifacts`

Several partially overlapping implementations pursue that lifecycle. Skills must
route to a supported path and independently check its results, rather than assume
that every stage label represents completed work.

## Architecture Map

| Area | Purpose and entry points | Important boundary |
|---|---|---|
| `src/blender_core/config.py` | Profiles, artifact paths, `JobLedger` | Ledger stages are not evidence-bound release gates |
| `src/blender_core/codegen/` | Normalize `PartSpec`, emit multiple CAD backends | Limited shape families; unequal feature support |
| `src/blender_core/paramacraft/` | Catalog, OpenSCAD/build123d execution, mesh inspection, Studio UI | No registered Blender executor despite enum value |
| `src/blender_core/openscad/` | Parameter parsing, validation, customization prompt, CLI rendering | Agent-assisted customization, not an autonomous language model |
| `src/blender_core/mcp/` | Fusion HTTP tool bridge client | External service required; not a checked-in Blender MCP server |
| `scripts/cad.py` | Lifecycle CLI and backend export routing | Stages can advance without all claimed work/checks |
| `scripts/paramacraft.py` | Template builds, diagnostics, slicing, QA | Optimization wrapper differs from actual pipeline API |
| `tools/print_opt/` | Thickness/features, zones, modifiers, 3MF, comparison/reports | Experimental heuristic optimization and partial validators |
| `tools/model_qa/` | Topology, printability, reporting, primitive detection | Some gate labels exceed implemented measurements |
| `optimizer/` | Separate Pydantic/rule optimizer, mesh advice, API and history | Not the same pipeline as `tools/print_opt/` |
| `frontend/` + `scripts/web_ui.py` | React settings/telemetry UI and HTTP backend | Some demonstrations substitute synthetic geometry |
| `src/blender_core/paramacraft/web/` | Separate Three.js STL template customizer | Distinct API and UI from React optimizer |
| `scripts/bridge/` + `tools/chrome_extension/` | Capture reference images/task file, launch external Gemini | Not a reconstruction engine or reliable task queue |
| `Blender-AI-OS/` | Additional specification/execution experiments | Different specification format and integration assumptions |
| `.agents/skills/` | Agent workflows and bundled helper scripts | Instructions must distinguish desired behavior from implemented tools |

The catalog contains 21 built-in templates in the audited checkout. Template names
do not establish feature fidelity; inspect and test the actual geometry.

## Specification and Runtime Boundaries

Four different specifications exist: codegen `PartSpec` (dimension dictionary),
blueprint `BuildSpec` (dimension records and evidence), optimizer `PartSpec`
(flat dimensions/process intent), and `Blender-AI-OS` template parameters. They
are not interchangeable and have no complete shared conversion layer.

The primary package declares only NumPy in `pyproject.toml`, while actual workflows
need combinations of build123d/OCP, trimesh, jsonschema, SciPy, Pillow, Pydantic v2,
FastAPI, and external CAD/slicer binaries. Editable install alone is not complete
toolchain setup. Root CI/pytest coverage does not exercise every subsystem or
prove generated CAD executes. Codegen tests largely inspect source strings.

Runtime defaults include ParamaCraft Studio on 8766, reference bridge on 8765,
and web UI/Fusion bridge expectations on 8080. A port responding does not prove
the intended service is present. Some services bind all interfaces; do not expose
them to untrusted networks.

## High-Priority Implementation Gaps

These findings are retained as an engineering backlog, not silently claimed fixed
by the skill upgrade. Read the referenced implementation before using a path.

| Risk | Evidence location | Consequence / required verification |
|---|---|---|
| Template code execution and path handling | `paramacraft/server.py`, `catalog.py`, `engine.py` | Unauthenticated source-save/generate path executes Python; scope paths, isolate workers, restrict network exposure |
| Generated source/backend mismatch | `codegen/registry.py`, `codegen/ir.py` | OpenSCAD brace emission and omitted/approximated features need actual compilation and feature tests |
| Blender output scale/path mismatch | `codegen/registry.py`, `scripts/run_blender_to_stl.py` | 1000x unit risk and runner/output disagreement; test known-size round trip |
| Build runner output contract | `scripts/run_build123d.py`, `scripts/cad.py` | Relative path/output handling and Fusion suffix routing need end-to-end tests |
| Generic blueprint builder | `.agents/skills/blueprint-to-3d-model/scripts/build_part.py` | Primitive fallback ignores arbitrary features; box cavity can remove floor; optional missing exports still listed |
| Placeholder dimensional/drawing gates | `tools/model_qa/model_qa/reporter.py`, blueprint `scripts/compare_drawing.py` | G2/drawing PASS can lack real dimensional comparison |
| Empty-mask visual success | Blueprint `scripts/compare_silhouette.py` | Empty/empty IoU can pass without a rendered object |
| Placeholder FEA | `tools/print_opt/fea/calculix.py` | Fixed stress/displacement values are not executed analysis |
| Synthetic slicing inputs/results | `optimizer/api.py`, `scripts/web_ui.py`, `optimizer/slicer_bridge.py` | Box substitution, unapplied settings/rotation, simulated fallback are not job-specific slice evidence |
| Legacy scale change | `src/blender_core/slicer/bambu_ai_slicer.py` | `--scale 0.8` changes requested dimensions |
| Missing slice metrics become zero | `tools/print_opt/verify/compare.py`, ParamaCraft slicer bridge | Invalid jobs can appear cheap or within budget |
| Orientation not applied / no iteration loop | `tools/print_opt/pipeline.py` | Recommendation is metadata; `max_iterations` does not run optimization cycles |
| Incomplete modifier validation | `tools/print_opt/modifiers/validate.py` | Named checks and fallback tests are not full overlap/contiguity proof |
| Simplified 3MF reading | `tools/print_opt/bambu/read_3mf.py` | General assembly transforms, units and component indexing need validation |
| Lifecycle/report persistence | `scripts/cad.py`, `scripts/paramacraft.py`, `config.py` | Wrong optimizer method, stale ledger writes, dropped fields and insufficient ship gates |
| Fragmented configuration | `config.py`, slicer bridges and 3MF writer | Repo-root calculation, hardcoded paths/profiles and transforms diverge |
| Geometry heuristics overstated | `optimizer/mesh_analyzer.py`, `tools/print_opt/analysis/thickness.py` | Bounding-box/nearest-vertex thickness and winding checks are not full physical QA |
| Template fidelity | `paramacraft/templates/threaded_container.py`, `desk_organizer.scad` | Named threads/floors need actual feature assertions, not manifoldness alone |
| Remote reconstruction claims | Blueprint `scripts/ai_reconstruct.py` | Model selection, license and simulated results must be verified; uploads need consent |
| Browser integration | `frontend/src/App.jsx`, `scripts/web_ui.py`, ParamaCraft `web/app.js` | Upload contracts/job identity, synthetic viewport, and stale regeneration races need integration tests |

Paths abbreviated with `paramacraft/` and `codegen/` are under
`src/blender_core/`; blueprint paths are under its skill directory.

## Skill and Blender Upgrade

The upgrade replaces unsupported "100X" claims with an operational reasoning loop:
requirements, evidence classification, capability discovery, cheapest useful test,
reversible execution, independent verification, bounded repair, honest handoff.

- All six existing skills now have specific triggers, scoped workflows, explicit
  handoffs, and implementation caveats.
- `blender-verified-workflow` adds unit contracts, scene ownership, checkpointing,
  evaluated-mesh audits, export round trips, and multi-view evidence.
- Blueprint resources now match schema shape and tool capabilities instead of
  assuming MCP transports, sandbox protections, STEP export, or complete gates.
- The four Blender helpers now propagate failures, require explicit output/scope,
  avoid overwriting user files, and preserve source-scene state. Import is
  deliberately limited to explicit-scale STL/OBJ; unsupported 3MF fails clearly.
- `opencode.json` loads `.agents/AGENTS.md` and discovers the existing skill path
  without copying skills or changing global model/permission/MCP settings.

## Verification and Next Engineering Work

Skill/helper regression commands are documented in `tests/test_skill_workflow.py`.
The Blender smoke fixture tests real evaluated geometry, negative cases, import
scale/selection preservation, unique checkpoints, and four evidence views.
It is separate from full application, slicer, and physical-print validation.

Upgrade verification: four unittest checks passed, including the real Blender
smoke fixture on Blender 5.1.1. This covers skill discovery/frontmatter, local
Markdown links, helper syntax, and the Blender behavior described above. The
OpenCode configuration fields were checked against its published schema. The
broader pytest suite was not run because pytest is absent from the active Python
environment; no slicer or physical print qualification was performed.

Priority follow-up: secure local execution services; repair codegen/unit/output
contracts; remove synthetic success from validators and slicing; unify artifact
identity and profiles; then add geometry-level and end-to-end regression tests.
No prompt upgrade alone fixes these runtime defects or establishes manufacturing
qualification. Keep their required checks blocked until independently verified.
