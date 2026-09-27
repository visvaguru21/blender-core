# blender-core: Repository and Workflow Overview

**Source snapshot:** 2026-09-25, checkout at Git commit `2f3d255` with additional uncommitted changes. This document describes the files present in this working tree, including the untracked build123d and user-model portal files. A later checkout may differ. **Status vocabulary:** **Verified** means observed directly in source, configuration, tests, or Git history; **Inference** marks an interpretation of intent or a recommendation. A documented gate is not evidence that a physical part passed it.

## 1. Executive Summary

`blender-core` is a local 3D modeling and CAD automation workbench for people who create, inspect, revise, and export Blender scenes and dimensioned parts. Its current product boundary has three geometry authorities: an active Blender scene controlled through a token-protected local MCP bridge; a bounded build123d portal that creates box, cylinder, or sphere STL artifacts; and a portal path for uploaded STL/OBJ/PLY/OFF meshes with spatial comments and reversible local surface offsets. A React developer dashboard exposes these paths and repository diagnostics. The codebase also contains substantial older CAD, reconstruction, lithophane, FDM optimization, and agent-workflow experiments.

The project addresses a common failure in automated modeling: a tool can claim a model was created, edited, or made printable while never checking the resulting geometry. The current Blender path reads evaluated meshes, records a geometry-derived revision, requires a reviewed plan for bounded edits, preserves a checkpoint, and returns measurements or explicit `BLOCKED` states. The broader task runtime similarly separates artifacts, evidence, and gate decisions. Neither path establishes physical print fitness on its own.

## 2. Core Idea and Philosophy

**Verified current scope.** `docs/SCOPE.md` declares the Blender MCP path, the bounded build123d portal, and uploaded user-mesh editing in scope. `README.md` still emphasizes Blender-first operation; `docs/REPOSITORY_ANALYSIS.md` is an older 2026-09-06 audit and says build123d is out of scope. For current behavior, prefer the newer scope file plus executable source and tests. There is no single universal geometry backend: Blender owns scene/mesh editing; build123d owns its small parametric solid path; an uploaded mesh is a separate task-owned mesh authority.

The design principles visible in code are:

1. **Local geometry authority.** `blender_core.modeling.scene.snapshot()` evaluates real Blender objects; build123d artifacts are exported and reloaded; uploaded meshes are parsed and normalized. UI drawings derive from those vertices rather than a sample shape.
2. **Millimetres, Z up, explicit identity.** The portal contracts name coordinate spaces (`BLENDER_WORLD_MM_Z_UP`, `BUILD123D_WORLD_MM_Z_UP`, `USER_MODEL_COORDINATES_MM_Z_UP`), and surface selections bind object ID, triangle index, barycentric point, radius, and revision.
3. **Review before commitment.** Blender `plan → apply → accept/undo`, uploaded mesh `plan → apply → accept/undo`, and build123d `build → comment` deliberately separate intent from a committed change. The build123d comment path does **not** regenerate CAD.
4. **Evidence is distinct from interpretation.** `runtime/contracts.py` has provenance labels for evidence and separate `GateStatus` values. `TaskRuntime.record_gate()` demands direct evidence for a `PASS`; `ship_blockers()` checks stale requirements and artifact hashes.
5. **Capability boundaries are explicit.** The primitive Blender planner refuses ambiguous descriptions and unsupported features; Blender snapshots reject instances or scenes above preview limits; unsupported lithophane combinations are gated.
6. **Preserve originals.** Blender edits operate on copied mesh datablocks and keep checkpoint data in the `.blend`; uploaded models retain `original.<ext>` and use a preview STL until accepted. Saving the `.blend` is still necessary for persistence across Blender restarts.

**Inference:** The repo has evolved from a broad “generate CAD and optimize prints” toolkit toward a smaller, inspectable modeling workflow. Git history supports this evolution: the September 2026 sequence introduced the MCP bridge, runtime hardening, lithophane work, geometry preview/spatial edits, and then the current uncommitted portal extensions. Historical modules remain because migration/removal has not been completed.

Recent relevant Git landmarks (commit subjects are historical evidence, not proof that every advertised behavior currently works): `6620228` added the separate RFL core; `9717298` added opt-in AI CAD reconstruction; `ed9cfc6` added constrained texture transfer; `cc01599` hardened the supported Blender automation path; `c5b9a6e` and `87a3253` developed lithophane quality/default sampling; `18c44bd` added model preview, reversible region editing, and bounded reference builds. Current build123d/user-model portal source is uncommitted relative to `2f3d255`.

## 3. Tech Stack

| Area | Verified technology and version constraint | Role / caveat |
|---|---|---|
| Core | Python `>=3.11`; package `blender_core` version `0.1.0` | `pyproject.toml` uses setuptools; base dependencies are NumPy, `jsonschema>=4.18`, `filelock>=3.13`. |
| Blender control | Blender `bpy`, `mathutils`; `mcp>=1.0` optional extra | `blender-core-mcp` exposes FastMCP tools; a separate Python script runs inside trusted Blender. CI downloads Blender 4.2.0 for a smoke fixture. Other docs mention newer versions; no universal runtime pin is declared. |
| Portal CAD | `build123d>=0.11,<0.12` in `dashboard` extra; `trimesh` | build123d creates primitive solids and STL; trimesh reloads and measures them. `reconstruction` extra lists unpinned build123d separately. |
| Uploaded mesh | NumPy and trimesh | Parses STL, OBJ, PLY, OFF; exports task-owned STL. Default source limit 128 MiB. |
| Web server | Python `ThreadingHTTPServer` / `BaseHTTPRequestHandler` | `scripts/web_ui.py`; default `127.0.0.1:8080`, token on POST. No database or full web framework on this route. |
| Frontend | React `^18.3.1`, React DOM `^18.3.1`, Vite `^5.4.2`, Lucide React `^1.45.0` | `frontend/package.json`; CI uses Node 22. Viewer is HTML Canvas 2D with manual projection/picking, not Three.js. |
| Lithophanes | Pillow, optional SciPy, NumPy, Blender, custom STL/3MF writer | Dashboard extra provides Pillow. SciPy has a slower NumPy fallback for convolution. The endpoint requires a Blender executable for its audited path. |
| Legacy/experimental | OpenSCAD CLI, Fusion local HTTP bridge, Bambu Studio, FastAPI/Pydantic v2, CalculiX/Gmsh, Gymnasium, OCP | Only required for particular retained paths. Their presence in source or a UI tab does not make them supported product workflows. |
| Quality/CI | pytest, unittest, GitHub Actions, npm build | Main CI jobs target selected supported-path tests, wheel resources, frontend build, Blender smoke. |

`pyproject.toml` extras: `dev` adds pytest/black/pylint/build/Pydantic/Pillow/trimesh; `mcp` adds MCP; `dashboard` adds Pydantic/Pillow/trimesh/build123d; `reconstruction` adds build123d/Pydantic/Pillow. Optional source imports also reference packages not fully captured in these extras. `frontend/package-lock.json` is the exact npm resolution. External binaries and printer/profile availability must be discovered on the host.

## 4. Directory and File Structure

The tree below annotates the **core checkout**. The repository also has many local project directories (`*-desk-organizer`, jigsaws, lithophane bases, `Jeeva-idol`, etc.), `scratch/`, `artifacts/`, generated STLs, caches, virtual environments, and build output. They are task artifacts rather than shared application code. The root `.gitignore` is allowlist-based; `docs/` is tracked, while new root files and most project directories are ignored. Thus this file lives under `docs/`.

```text
blender-core/
├── .agents/                    Agent rules, skill catalog, hooks, MCP client config
│   ├── AGENTS.md               CAD evidence, isolation, safety, and handoff rules
│   ├── mcp_config.json         Playwright MCP configuration (not Blender bridge setup)
│   ├── knowledge/              Bambu Studio concepts
│   └── skills/                 Named agent workflows; some include scripts, schemas, examples
├── .github/workflows/ci.yml   Selected Python tests, wheel smoke, React build, Blender smoke
├── .gitignore                  Allowlist for shared source; ignores local model artifacts
├── README.md                   Current high-level entry and supported setup
├── pyproject.toml              Python package, extras, MCP command, pytest config
├── opencode.json               OpenCode instructions/skill discovery
├── PHASE_C_README.md           Historical lifecycle CLI summary
├── PHASE_D_README.md           Historical multi-backend codegen summary
├── docs/                       Scope, status, architecture audit, workflow and subsystem guides
│   ├── SCOPE.md                Most current explicit supported-product boundary
│   ├── IMPLEMENTATION_STATUS.md Runtime implementation inventory and limitations
│   ├── REPOSITORY_ANALYSIS.md  Earlier architecture/risk audit; some scope statements stale
│   ├── SKILLS_GUIDE.md         Skill routing examples
│   ├── MASTER_PLAYBOOK.md      Longer operational playbook
│   ├── LITHOPHANE_*            Lithophane plan/report
│   ├── PARAMACRAFT_GUIDE.md    Historical template studio guide
│   ├── RECONSTRUCTION_MODE.md  Opt-in BREP reconstruction design
│   ├── FUSION_MCP_GUIDE.md     Historical Fusion integration guide
│   └── REPO_OVERVIEW.md        This source-grounded knowledge file
├── src/blender_core/           Main importable Python package
│   ├── mcp/                    MCP facade, socket protocol, in-Blender bridge, Fusion client
│   ├── modeling/               Blender snapshot, planning, build, localized edit/checkpoint
│   ├── build123d_backend.py    Portal primitive CAD artifacts and spatial comments
│   ├── user_model_backend.py   Portal upload, normalize, comment, offset preview, accept/undo
│   ├── runtime/                Versioned contracts, task store, lifecycle, discovery, eval, API logic
│   │   └── schemas/            JSON schemas for runtime records
│   ├── lithophane/             Image-to-thickness, mesh, QA, Blender render, 3MF, presets
│   ├── reconstruction/         Opt-in BREP/perception/texture reconstruction experiment
│   ├── codegen/                Legacy PartSpec normalization and multi-backend source emitters
│   ├── openscad/               Legacy Customizer parser, template management, CLI renderer
│   ├── paramacraft/            Legacy template catalog, executors, sessions, web UI and templates
│   ├── slicer/                 Legacy Bambu CLI bridge
│   ├── spec/                   Shared historical PartSpec JSON Schema and validator
│   ├── data/design-rules.json  Engineering rule data used by retained subsystems
│   ├── config.py               Profile/path defaults and legacy JobLedger
│   ├── nl_router.py            Historical keyword intent/backend router
│   └── wizard.py               Historical interactive spec collection
├── scripts/                    Executable command wrappers and Blender batch helpers
│   ├── web_ui.py               Dashboard HTTP/API server and legacy optimizer routes
│   ├── blender_lithophane_validate.py  Headless Blender audit worker
│   ├── generate_lithophane.py  Lithophane CLI
│   ├── run_build123d.py        Legacy generated-script runner
│   ├── cad.py                  Historical lifecycle CLI
│   ├── doctor.py               Host tool/port diagnostics
│   ├── remesh.py               Smart remesh launcher
│   ├── blender/                Blender scene scripts, smart_remesh_ops.py
│   └── bridge/                 Historical Antigravity capture bridge and agent launcher
├── frontend/                   Vite application, package lock, JS tests
│   ├── src/App.jsx             Tab routing and dashboard token state
│   ├── src/api.js              Auth header for non-GET requests
│   ├── src/modelGeometry.js    Viewer projection, picking, OBJ export, stale-response guard
│   ├── src/*Request.js         Modeling/build123d/user-model HTTP wrappers
│   └── src/components/         Modeling, build123d, user-model, lithophane, diagnostic tabs
├── optimizer/                  Separate historical Pydantic/rule-based FDM optimizer and API
├── tools/print_opt/            Experimental mesh zoning, modifiers, 3MF and slice comparison
├── tools/model_qa/             Separately packaged topology/printability/primitive QA library
├── tools/chrome_extension/     Historical browser capture extension
├── rfl-core/                   Separate geometric-reward/Gymnasium experiment and tests
├── Blender-AI-OS/              Separate planning/knowledge/prompt/template experiment
├── assets/                     Branding SVGs and custom font assets
├── examples/                   Example task JSON
├── tests/                      Core, transport, backend, security, lithophane, reconstruction tests
├── artifacts/                  Local generated task artifacts (ignored)
└── scratch/                    Local experiments and transient files (ignored)
```

Important folder details: `src/blender_core/paramacraft/templates/` holds built-in `.scad` and `.py` examples; `src/blender_core/paramacraft/web/` is a separate legacy browser app. `src/blender_core/reconstruction/` divides into `models`, `perception`, `compiler`, `validator`, `verification`, `fitting`, and `texture`. `tests/reconstruction/texture/` exercises the texture pipeline; `tests/print_opt/` is excluded from default pytest discovery by `pyproject.toml`. `.agents/skills/` contains procedural guidance and helper scripts, not installed runtime capabilities. `assets/fonts/font_src/` is source SVG glyphs; `font_dist/` is generated font output. `.fantasticonrc.js` configures that font generation. `toggle_bridge.sh` is a local convenience script, not the MCP protocol implementation.

## 5. Architecture Overview

```mermaid
flowchart LR
    Human[Developer / agent] --> MCP[FastMCP blender-core-mcp]
    Human --> UI[React dashboard]
    MCP --> Client[BridgeClient]
    UI --> HTTP[scripts/web_ui.py]
    HTTP --> Client
    Client -- token + framed JSON, 127.0.0.1:9877 --> Bridge[BridgeServer inside Blender]
    Bridge --> Scene[modeling.scene/build + bpy active scene]
    HTTP --> CAD[Build123dBackend]
    HTTP --> Upload[UserModelBackend]
    CAD --> Files[artifacts/build123d/task_id]
    Upload --> Files2[artifacts/user_models/task_id]
    HTTP --> Litho[lithophane web_api job]
    Litho --> Worker[Headless Blender worker]
    HTTP --> Diagnostics[runtime.web_api]
    Diagnostics --> Runtime[TaskStore / TaskRuntime / evaluators]
```

The **MCP server process** in `mcp/blender_server.py` is an adapter, not the active scene. `BridgeClient` serializes one connection, tags requests, and maps failures. `BridgeServer` runs inside Blender, reads sockets on worker threads, enqueues work, then executes `bpy` operations on Blender's timer/main thread. The dashboard uses the same bridge for `/api/modeling/*`. `build123d_backend.py` and `user_model_backend.py` run in the dashboard Python process and persist files directly; they do not enter Blender. The lithophane endpoint calls a separate headless Blender worker after NumPy mesh generation.

`runtime/` is a general evidence/task infrastructure used by the legacy lifecycle CLI and developer diagnostics. It is **not** the persistence format of every portal operation. Blender checkpoints are JSON stored as a scene custom property in the `.blend`; build123d uses `manifest.json`; uploaded meshes use `state.json`; lithophanes use task/revision `state.json`. These stores have different schemas and no universal migration layer.

### Trust boundaries

| Boundary | Actual control | Limit |
|---|---|---|
| MCP ↔ Blender bridge | Shared `BLENDER_CORE_BRIDGE_TOKEN`, loopback socket, protocol version, ID correlation, 4 MiB frame cap | `blender_python` can execute arbitrary Python with Blender process privileges. Token/authentication is not a sandbox. |
| Browser ↔ dashboard | `X-Blender-Core-Token` or Bearer token on POST; generated token by default; fixed Content-Length limit | Most GET routes are public to anyone who can reach the bound host. Browser stores token in localStorage. Keep default loopback binding. |
| File access | `resolve_in_scope` follows symlinks and rejects escapes for static/artifact paths | The generic artifact GET route protects `user_models` with auth, but other artifact categories are readable without a token. |
| CAD/CLI subprocesses | `CommandPolicy` checks executable allowlist, timeout, optional POSIX resource limits | Allowlisted Python can still execute arbitrary user supplied code; policy does not provide process isolation. |

## 6. Execution and Data Flow

### A. Active Blender scene: inspect, comment, edit, export

1. Set the same `BLENDER_CORE_BRIDGE_TOKEN` in the MCP client environment and Blender process. Start `blender-core-mcp`; run/register `mcp/blender_bridge_server.py` in the trusted Blender session. Alternatively the dashboard posts to `/api/modeling/*` with its own dashboard token.
2. `BridgeClient.call()` creates `{protocol,id,method,params,auth}` JSON plus a newline, bounded to 4 MiB. It never retries a timed-out mutation because Blender might still finish it.
3. `BridgeServer._handle_client()` validates frame and token, queues a job, waits for main-thread `_process_queue()`, and returns `{protocol,id,status,result|error}`. `_execute_method("modeling")` calls `modeling.scene.dispatch()`.
4. `snapshot()` evaluates mesh/curve/font/surface geometry with the dependency graph, converts transformed coordinates to world mm using `scale_length * 1000`, records triangles/materials/mesh-channel fingerprint/visibility, and hashes those records into a revision. It rejects instances, oversize geometry, and oversize transport results. IDs are scene-owned UUIDs resistant to object duplication.
5. The UI `ModelPreview` projects those vertices to Canvas 2D. `pickSurface()` selects a visible triangle and barycentric point. A spatial comment records the revision and surface region without changing geometry. Marker objects can define a box/sphere/path selection guide.
6. For a direct offset, `scene.plan()` validates revision, target editability, selection, protected vertices/objects, instruction, signed distance, and influence radius. `surface_region()` uses edge-weighted geodesic traversal from the picked triangle; weights fall quadratically to zero at the radius. `plan_id` is a digest of the plan.
7. `scene.apply()` recomputes and checks the plan ID, requires explicit confirmation (and a separate broad-change confirmation if over half the vertices are affected), copies the mesh datablock, moves selected vertices along world normals, and checks preserved objects/vertices, unchanged triangle indices, nonzero displacement, and displacement tolerance. It returns a pending checkpoint for review. `accept` records it; `undo` restores the saved mesh if the scene revision still matches. Export requires no pending edit and returns evaluated world-mm geometry for client-side OBJ generation.
8. For new geometry, `build_plan` selects a supported primitive or transparent-PNG silhouette revolve; `build` verifies the plan and assumptions, constructs bounded candidates, renders an actual mask, checks dimensions/closed edges/preservation, and leaves a review checkpoint. The description is recorded; it is not a general text-to-3D generator.

### B. Portal build123d artifact

`Build123dStudio → POST /api/build123d/build → Build123dBackend.build()` validates technique and three positive finite dimensions, creates a build123d `Box`, `Cylinder`, or `Sphere`, writes `artifacts/build123d/<uuid>/model.stl`, reloads with trimesh, measures it, hashes bytes, and writes `manifest.json`. `snapshot` verifies the STL hash before returning viewer arrays. A `comment` must match the artifact revision and a selected triangle in `BUILD123D_WORLD_MM_Z_UP`; it computes a geodesic region and appends an annotation to the manifest. There is no implemented “apply parametric change” endpoint. A new build makes a new task directory; user comments are not automatically transferred.

### C. Uploaded user model

`UserModelStudio → POST /api/user-model/upload` sends base64 bytes, filename, and explicit `scale_to_mm`. `UserModelBackend.upload()` validates extension/size/scale, saves `original.<ext>`, parses into trimesh, scales vertices to mm, rejects empty/non-finite/oversize geometry, exports `model.stl`, and writes `state.json`. `comment` records a revision-bound pin. `plan` currently supports only `surface_offset`: it computes vertices inside a **Euclidean** radius from the chosen triangle point and identifies protected vertices. `apply` makes `preview.stl` and a pending record; `accept` atomically replaces `model.stl` with preview; `undo` removes preview. The original upload remains. On each request `_load_task()` reloads current STL and compares a geometry digest rounded to five decimals, catching stale or externally changed task geometry. This backend checks finite coordinates and counts but does not prove the edited mesh is self intersection free or structurally sound.

### D. Lithophane dashboard path

`POST /api/lithophane/generate → runtime.web_api.generate_lithophane_job()` strictly parses `LithophaneSpec`, limits image bytes/pixels, stores source image, normalizes orientation/color/aspect ratio, computes luminance and thickness, synthesizes front/back/wall mesh, and audits in-memory topology. The dashboard requests `run_blender=True`: it invokes `scripts/blender_lithophane_validate.py` in a background Blender process, reloads evaluated geometry, audits again, exports STL, reloads/audits published STL, and packages geometry 3MF. It writes `artifacts/litho_<id>/rev1/` plus state and hashes. Current endpoint gates shape to flat/curved arc, monochrome, frame/none mounts, no buttress or mouse ears; 3MF slicer import and physical optical quality remain `BLOCKED`.

### E. Historical lifecycle runtime

`scripts/cad.py` can create/update a task through `TaskRuntime`. `TaskStore` owns `artifacts/<task>/state.json` (materialized authority), append-only `events.jsonl`, revision directories and manifests; `job.json` is a legacy projection. `TaskRuntime` enforces phase transitions, stores evidence and gate results, fingerprints failed actions to stop identical retries, and blocks ship when required gates are missing/stale/failed or their artifact bytes changed. This infrastructure does not automatically validate every old codegen or optimizer result.

## 7. Module-by-Module Deep Dive

The tables give the callable entry, inputs, output, and significant dependency for each important source family. Functions named here are exact source symbols; paths are relative to repository root.

### 7.1 Current modeling and portal modules

| File | Key symbols and contract | Important logic / dependency |
|---|---|---|
| `src/blender_core/mcp/blender_server.py` | `blender_call(name,args)`, `blender_python(code)`, `blender_scene()`, `blender_modeling(action,request)`, `build123d_modeling(action,request)`, `main()` | FastMCP stdio facade. Inputs/outputs are JSON strings for tools; wrappers catch exceptions into `{success:false,error}`. build123d tool runs locally and builds under repo `artifacts/`. |
| `src/blender_core/mcp/bridge_protocol.py` | `make_request`, `validate_request`, `make_response`, `validate_response`, `encode_message`, `BridgeClient.call` | Pure Python protocol. `blender-core.bridge.v1`, `127.0.0.1:9877`, 4 MiB newline frame, token from `BLENDER_CORE_BRIDGE_TOKEN`, connection/response timeouts, request ID correlation. Errors become typed exceptions. |
| `src/blender_core/mcp/blender_bridge_server.py` | `BridgeServer.start/_handle_client/_process_queue/_execute_method`, `register`, `unregister` | Blender-only socket server. Auth before queueing; timer executes methods on Blender main thread. `run_python` evaluates/executes arbitrary code; operator names are syntax checked and `CANCELLED` propagates as failure. |
| `src/blender_core/modeling/geometry.py` | `digest`, `vector`, `positive`, `distance`, `segment_distance`, `surface_region` | JSON-stable SHA-256 and numeric validation; Dijkstra-like mesh-edge geodesic radius for surface pins. No Blender dependency. |
| `src/blender_core/modeling/planner.py` | `reference_mask`, `make_plan`, `compare_masks`, `stop_reason` | Only box/sphere/cylinder/revolve. Auto mode identifies one keyword family or blocks; reference accepts small transparent PNG with contiguous rows, no holes. Returns explicit assumptions and SHA-256 `plan_id`; compares nonempty masks by IoU. Pillow or Blender image decoder, NumPy. |
| `src/blender_core/modeling/build.py` | `_construct`, `_render`, `execute` | In Blender: constructs a primitive/revolved profile, restores temporary render state, checks actual render, dimensions, edge incidence, and protected scene. Returns `status=review` with pending checkpoint. Uses `bpy`, `mathutils`, NumPy. |
| `src/blender_core/modeling/scene.py` | `snapshot`, `plan`, `annotate`, `comment`, `apply`, `finish`, `marker`, `dispatch` | Authoritative Blender scene workflow. Evaluates dependency graph, hashes scene revision, copies mesh before offset, checks unchanged topology/unselected geometry, stores checkpoint/annotations in scene custom property `blender_core_modeling_v1`. Requires editable single-user mesh without modifiers/shape keys for direct edits. |
| `src/blender_core/build123d_backend.py` | `Build123dBackend.build/snapshot/comment/dispatch` | Direct build123d solids; STL reload and SHA-256 manifest; triangle/barycentric geodesic comment. No direct edit/regeneration from comment. task IDs are 32 lowercase hex characters. |
| `src/blender_core/user_model_backend.py` | `UserModelBackend.upload/snapshot/comment/plan/apply/accept/undo` | Base64 file ingest, explicit scale, task state, Euclidean radius normal offset, preview STL, original preserved. Requires NumPy and trimesh; at most 500k vertices/1M triangles. `_mesh_revision` hashes rounded vertices plus faces. |
| `scripts/web_ui.py` | `Handler.do_GET/do_POST`, `main()` | Built-in dashboard server. Routes new modeling, build123d, user-model, lithophane and diagnostic calls plus historical optimizer/codegen endpoints. Hosts built Vite files, serves artifact files. POST auth and body bound live here. |
| `frontend/src/App.jsx` | `App` | Tab selection, overview fetch, dashboard token stored in localStorage; mounts active modeling/build123d/user-model studios and diagnostic/legacy tabs. |
| `frontend/src/api.js`, `*Request.js` | `apiFetch`, `modelingRequest`, `build123dRequest`, `userModelRequest`, `fileToBase64` | Non-GET requests attach `X-Blender-Core-Token`; wrappers parse JSON and throw on HTTP errors. Upload client converts file bytes to base64 in chunks. |
| `frontend/src/components/ModelingStudio.jsx` | `ModelingStudio` | Refreshes real Blender snapshot; pin/comment/plan/apply/accept/undo/marker/export UI. `requestGuard()` discards a stale response after a newer request or unmount. |
| `frontend/src/components/BuildPanel.jsx` | `BuildPanel` | Local primitive or transparent silhouette build plan, assumption checkbox, confirmed build, review controls. No general image-to-CAD inference. |
| `frontend/src/components/Build123dStudio.jsx` | `Build123dStudio` | Build primitive dimensions, view artifact, pin surface, save comment. UI text explicitly says regeneration is later work. |
| `frontend/src/components/UserModelStudio.jsx` | `UserModelStudio` | Upload mesh/scale, surface pin, plan/preview offset, before-after review, accept/undo, STL/OBJ export. Checks client upload limit but server is authority. |
| `frontend/src/modelGeometry.js`, `components/ModelPreview.jsx` | `project`, `pickSurface`, `fittedCamera`, `objText`, `requestGuard`, `ModelPreview` | Orthographic projection and Canvas drawing with painter sorting; ray-like 2D triangle hit test with barycentric weights/depth. Picks can be rejected as ambiguous when rendered and picked faces differ. |

Blender direct-edit constraints are significant. `snapshot()` includes evaluated meshes for inspection, but `editable` is true only for a mesh without modifiers or shape keys, with one user, not library linked. `_editable()` additionally checks Object Mode, a nonsingular transform, and that the target is not a registered guide. A preview-only object may receive a comment but needs explicit preparation before direct editing. The generic `blender_python` MCP tool is a separate unrestricted trusted-user escape hatch; it does not inherit the bounded edit contract.

Representative code for a revision-bound plan, abridged from `scene.py`:

```python
snap = snapshot()
_check_revision(request, snap)
point, weights = surface_region(vertices, triangles, triangle_index,
                                barycentric, radius_mm, protected_vertices)
result = {"revision": snap["revision"], "affected_vertices": sorted(weights),
          "weights": {str(i): w for i, w in weights.items()}, ...}
result["plan_id"] = digest(result)
```

The ellipsis is explanatory, not runnable code. Actual `apply()` recomputes the plan and compares the ID before changing the copied mesh.

### 7.2 Evidence runtime and developer introspection

| File | Key symbols | Purpose and data movement |
|---|---|---|
| `runtime/contracts.py` | `TaskState`, `TaskEvent`, `ArtifactManifest`, `Evidence`, `GateResult`, `FailureRecord`, `ConversionReport`, `Capability`; enums | Version `1.0` typed records. Distinguishes observed data from gate interpretation and carries task/artifact identity. |
| `runtime/schemas/*.schema.json`, `runtime/schema.py` | `load_schema`, `validate_contract` | Package resource JSON schemas and validation. The schema names are `task_state`, `task_event`, `artifact_manifest`, `evidence`, `gate_result`, `failure_record`, `conversion_report`, `capability`. |
| `runtime/store.py` | `TaskStore.initialize/load_state/load_events/mutate/task_path/write_manifest` | FileLock-protected task state, pending transaction recovery, atomic JSON writes, append-only event log, `revisions/rNNNNNN/`. `job.json` is write-only compatibility projection. |
| `runtime/lifecycle.py` | `TaskRuntime`, `action_fingerprint`, `ship_blockers` | Explicit phase transition graph; evidence and gate recording; 3-attempt targeted repair bound; hash-based stale-context/artifact blockers before `SHIP`. |
| `runtime/discovery.py` | `discover_capabilities` | Local binary/Python-package/service/git facts. Blender bridge checks an authenticated `ping`; generic services only check TCP reachability. |
| `runtime/capabilities.py` | `CapabilityRegistry.discover/classify/select` | Reads skill frontmatter from `.agents/skills/`, joins source-defined requirements/status defaults, classifies against a capability snapshot. A skill label is not proof that its tools work. |
| `runtime/conversion.py` | `part_spec_to_normalized_part`, `normalized_part_to_build_spec`, `build_spec_to_backend_request`, optimizer/template adapters | Explicit conversions among otherwise incompatible historical specs; each returns `ConversionReport` with preserved, dropped, generated fields and warnings. |
| `runtime/evaluators.py` | `TopologyEvaluator`, `DimensionalEvaluator`, `ManufacturingEvaluator`, `evaluate_task_artifact` | Reads actual mesh artifact through trimesh. G2 compares extents/features to spec; G3 checks nonempty/watertight; G4 checks build envelope and slicer readiness. Evaluations are evidence records, not physical certification. |
| `runtime/benchmarks.py`, `runtime/evaluation.py` | `run_benchmark`, `run_all_benchmarks`, `evaluate_runs` | Defined scenarios execute checks and aggregate detection/quality metrics. |
| `runtime/web_api.py` | `get_repo_overview/features/doctor/skills/benchmarks/tools_blender/artifacts`, `generate_lithophane_job` | Dashboard introspection, background benchmark jobs, and lithophane orchestration. Overview values include hard-coded strings, so compare with scope/source before treating a UI label as authoritative. |
| `runtime/security.py` | `token_is_authorized`, `bounded_content_length`, `resolve_in_scope`, `CommandPolicy` | Constant-time token check, fixed-length body enforcement, path confinement, subprocess executable/limit policy. |

The `TaskStore.mutate()` contract is optimistic revision matching plus a file lock, with state and event written through a recoverable pending transaction. `TaskRuntime.record_gate()` accepts a `PASS` only if it references at least one `VERIFIED`, `MEASURED`, or `OBSERVED` evidence record. `ship_blockers()` re-hashes on-disk artifacts to catch changed bytes. A source file that happens to use the strings `G2` or `PASS` is not automatically wired to this runtime.

### 7.3 Lithophane modules

| File | Input → output / important logic |
|---|---|
| `lithophane/spec.py` | `LithophaneSpec.from_dict/validate`: strict typed spec, finite/range/combination and sample-grid limits. Enums for shape, mount, color, aspect. |
| `lithophane/filament_db.py`, `presets.py` | Filament starting profiles and versioned UI presets. Optical coefficients are explicitly marked uncalibrated estimates unless measured. |
| `lithophane/optical_dsp.py` | `load_and_resample_image` applies EXIF orientation, optional ICC conversion, alpha-on-white, physical pitch/aspect crop/preserve, sRGB-to-linear Rec.709 luminance. `richardson_lucy_deconvolution`, `apply_beer_lambert_mapping`, optional Floyd–Steinberg thickness diffusion produce mm height grid. |
| `lithophane/mesh_engine.py` | `generate_lithophane_mesh` dispatches flat/curved/cylinder/globe arrays; `_build_grid_quad_faces` connects front/back surfaces and four boundary walls. `apply_frame_border` pads outside image region. Dashboard gates some implemented variants. |
| `lithophane/qa.py` | `audit_mesh`, `audit_stl` check dimensions, finite vertices, edge incidence/winding/components/volume, then reload the STL. These are geometry checks; optical and print behavior remain unknown. |
| `lithophane/blender_builder.py`, `scripts/blender_lithophane_validate.py` | Build Blender object from generated vertices, set material/lights/render evidence, inspect evaluated mesh and save `.blend`/audit output in a headless worker. |
| `lithophane/slicer_bambu.py` | `export_binary_stl`, `build_3mf_package` write geometry files. Despite aspirational module docstring, dashboard state explicitly labels 3MF slicer import `BLOCKED`. |
| `lithophane/calibration.py`, `color_engine.py` | Step wedge generation/coefficient fitting and experimental CMYKW separation. Color mode is gated at dashboard endpoint. |
| `scripts/generate_lithophane.py` | Direct CLI wrapper around the lithophane engine with flags and output files; inspect its options for non-dashboard use. |

Representative optical relationship (implemented by `apply_beer_lambert_mapping`):

```text
T(t) = exp(-mu * t)
target_T = exp(-mu*t_max) + L^gamma * (exp(-mu*t_min) - exp(-mu*t_max))
t = clamp(-ln(target_T)/mu, t_min, t_max)
```

Bright image luminance `L` makes thin plastic; dark pixels make thick plastic. This is a model using a catalog coefficient, not a measured promise for a particular spool or light source.

### 7.4 Retained CAD, reconstruction, optimization, and auxiliary modules

These are real implementations or experiments in the checkout, but `docs/SCOPE.md` does not authorize them as general production alternatives to the three active geometry paths.

| Family/files | Key classes/functions and behavior | Status/important limitation |
|---|---|---|
| `codegen/ir.py`, `registry.py`, `cli.py` | `normalize_spec` builds `NormalizedPart`; `emit_openscad`, `emit_build123d`, `emit_blender`, `emit_fusion` create source strings; `generate_to_dir` writes source and a manifest. | Emits source; generation alone does not prove compilation or feature fidelity. Backend feature support differs. |
| `spec/part_spec.schema.json`, `spec/validate.py` | Historical PartSpec Draft-07 schema and semantic validation. Fields: ID, backend, dimensions, features, clearances, printer, notes. | It is not the portal build123d request or `ReconstructionSpec`. |
| `config.py`, `nl_router.py`, `wizard.py` | `JobLedger`, profile/path helpers, keyword intent/backend routing, interactive spec wizard. | Older workflow conveniences; `TaskStore` is newer authoritative runtime storage. |
| `openscad/openscad_parser.py`, `openscad_ai_bridge.py`, `openscad_renderer.py`, `openscad_workflow.py`, `template_manager.py` | Parse Customizer annotations, form customization prompt/validate response, render through OpenSCAD CLI, manage catalog/workflow. | Agent-assisted and external-tool dependent; no general AI model is embedded. |
| `paramacraft/catalog.py`, `models.py`, `params.py`, `engine.py`, `exporter.py`, `server.py`, `sessions.py`, `slicer_bridge.py` | Template definitions, expression parser, OpenSCAD/build123d execution, exports, HTTP studio on 8766, recorded sessions, slicer wrapper. `templates/` contains 21 catalog models; `web/` is separate UI. | Historical. Python templates execute via `exec` in-process; local auth/path checks are not isolation. Some template names imply features not independently proven. |
| `reconstruction/models/*`, `perception/*`, `compiler/*`, `validator/*`, `verification/*`, `fitting/*`, `orchestrator.py`, `cli.py` | Pydantic `ReconstructionSpec` of evidence/geometry/render/validation; OCR/board/optional LLM interpretation; build123d BREP construction; preflight/postbuild checks; STEP/STL export; Blender diagnostic render; image metrics; bounded fitting. | Opt-in research path. Supports constrained container/envelope families, not arbitrary photo reconstruction. `OpenAIProvider` reads `OPENAI_API_KEY` if explicitly invoked. `orchestrator.py` reports a hard-coded Blender version string rather than discovering it. |
| `reconstruction/texture/*` | `PatternSpec`, `inspect_reference`, `extract_pattern`, `plan_mapping`, `apply_pattern`, `validate_result`, `BoundedPatternFitter`, `PatternTransferOrchestrator`. | Constrained texture/pattern transfer experiment with explicit missing-asset/scale/mapping/geometry failure outcomes; not the active Blender portal editor. |
| `optimizer/models.py`, `profiles.py`, `rules.py`, `mesh_analyzer.py`, `orientation_advisor.py`, `slicer_bridge.py`, `job_store.py`, `api.py` | Separate Pydantic optimization request/settings/risk models, printer/material profiles, mesh metrics/repair, orientation scoring, slicer execution/fallback, persistent jobs, optional FastAPI app. | Historical FDM advice. Dashboard `/api/slice` currently slices a synthetic 50×40×20 mm box, not the uploaded part. |
| `tools/print_opt/analysis/*`, `orientation/*`, `zoning/*`, `strategy/*`, `modifiers/*`, `bambu/*`, `verify/*`, `report/*`, `pipeline.py` | Separate heuristic pipeline: inspect thickness/features/sections/overhangs, infer intent/orientation/zones, synthesize modifiers, write 3MF, compare slices, report. | Experimental. `max_iterations` is a parameter but current pipeline is not a proven closed-loop optimizer; slicer/profile/3MF compatibility needs actual target-job verification. `fea/calculix.py` contains placeholder values, not validated FEA. |
| `tools/model_qa/model_qa/{topology,printability,primitive_detection,reporter}.py` | Standalone mesh QA package and reports. | `reporter.build_validation_report()` hard-codes G2 `PASS`; use the newer artifact evaluator for actual dimensional checks. |
| `rfl-core/rfl/{similarity,orientation,verifier,gym_env}.py` | Chamfer/voxel IoU rewards, geometric verifier, orientation scoring, Gymnasium environment. | Self-contained experiment; reward scores are surrogate metrics, not trained-policy or manufactured-strength proof. |
| `Blender-AI-OS/Brain/`, `execution_engine.py`, `templates/`, `prompts/` | Separate planning rules/prompts/knowledge and template execution prototype. | Distinct specification/integration assumptions; do not confuse with supported MCP scene path. |
| `scripts/bridge/*`, `tools/chrome_extension/*`, `mcp/fusion_mcp_client.py` | Antigravity/browser reference capture and historical Fusion HTTP tool calls. | External session/service needed; capture is not a reconstruction engine. |
| `scripts/blender/*`, `scripts/blender_desk_organiser.py`, `scripts/build_*`, `scripts/remesh.py` | Standalone batch/model-specific Blender and build123d scripts. `smart_remesh_ops.py` is the generic headless remesh worker. | Inspect intended input/output and save behavior before use; many scripts belong to earlier one-off tasks. |

`src/blender_core/paramacraft/engine.py` creates an “isolated execution scope” dictionary for build123d templates, but it runs `exec(compile(code,...), scope)` in the same Python process. That scope is a variable namespace, not a security sandbox. Similarly, `blender_python` intentionally permits arbitrary trusted code. Treat uploaded/retrieved reference material as data and do not route it into either code executor.

## 8. Key Algorithms and Business Logic

### 8.1 Evaluated-scene revision and unit conversion

`modeling.scene._mesh()` obtains the evaluated object from Blender's dependency graph, calls `to_mesh()`, triangulates, and transforms each vertex by `obj.matrix_world` before multiplying by `scene.unit_settings.scale_length * 1000`. If scene scale is the Blender default 1.0, one Blender coordinate unit is represented as 1000 mm in the portal; if scale length is 0.001, one coordinate unit is 1 mm. Merely changing Blender's display unit label is not a vertex rescale. `snapshot()` hashes the object records **and** `scale_length`; records include transforms, vertices, triangles, material state, visibility, paths, and a hash of UV/attribute/vertex-group channels. This makes later edits fail stale-revision checks when scene state changes. Object UUID ownership in scene custom properties prevents `Object.copy()` from retaining an accidental duplicate identity.

The snapshot is bounded at 18,000 vertices/30,000 triangles across the scene and additionally checks encoded result size against the 4 MiB bridge frame. An object may be visible in Blender yet unavailable to this portal if it exceeds those limits or relies on unrealized instances.

### 8.2 Geodesic versus Euclidean selection

For Blender and build123d surface pins, `surface_region()` constructs triangle-edge adjacency and uses a priority queue. The starting triangle vertices enter at their spatial distance to the barycentric pin. It repeatedly pops the closest reachable vertex, adds edge lengths, stops at the radius, and assigns weight `(1 - distance/radius)^2`. This follows the mesh surface and avoids hopping directly through a thin wall to a disconnected back surface. Its cost is proportional to constructing adjacency over all faces plus the explored queue; dense meshes can be expensive.

Uploaded mesh `UserModelBackend.plan()` instead computes `numpy.linalg.norm(vertex - point)` for **all** vertices and selects those inside the sphere. That is simpler and fast but may include a nearby reverse face or separate shell. This difference is material to edit safety and should be visible to anyone changing the algorithm.

### 8.3 Normal offset and reversible checkpoint

Blender `scene.apply()` converts source vertex normals through the inverse-transpose world matrix, applies a weighted signed displacement in world millimetres, maps it back into the object's local coordinates, and compares observed displacement against target within `max(0.0001 mm, 0.5% of absolute amount)`. It edits a *copy* of the mesh datablock, so it can reattach the original. A pending checkpoint stores original/candidate mesh names and before/after revisions; accepting fails on any explicit `FAIL` validation. This is a local geometric operation, not semantic execution of the freeform instruction. The code leaves self intersection and instruction semantics `BLOCKED`.

The upload backend computes vertex normals from trimesh and applies `distance_mm * (1 - d/r)^2`. It writes preview STL and changes its task revision to the preview digest. `accept()` replaces the working STL, while `undo()` deletes only the pending preview. There is no multi-step accepted-edit rollback beyond the stored original file; a new edit starts from the current `model.stl`.

### 8.4 Small reference-revolve search

`planner.reference_mask()` accepts a transparent RGBA PNG only, checks header and pixel count, thresholds alpha, crops the occupied rectangle, rejects empty/fully filled masks, then checks each occupied row is contiguous. It converts row width into a normalized radius profile. `build._construct()` revolves 32, 64, or 128 sampled rows around Z with 64 angular segments, caps both ends, and scales by requested X/Y diameter and Z height. `_render()` generates a real orthographic alpha mask; `compare_masks()` computes intersection-over-union (IoU) against a reference mask placed in the same framing. `stop_reason()` stops at a 0.97 IoU threshold, time/iteration limit, or stalled improvement. Hidden cavities, perspective, material, image texture, and arbitrary asymmetry are not recovered. For ordinary primitives without reference, the first construction is used.

### 8.5 Artifact/revision integrity

The build123d portal revision is SHA-256 of canonical JSON containing `spec` and the STL byte hash. `snapshot()` recomputes the byte hash and refuses a tampered STL. Comments require the same revision, so a triangle pin cannot silently attach to regenerated geometry. The upload path's revision hashes rounded in-memory vertices plus face indices; the rounding tolerates float32 STL export/reload. The general `TaskRuntime` uses integer state revisions and SHA-256 byte manifests. These are separate identity systems and are not interchangeable.

### 8.6 Lithophane optical and geometry pipeline

Image loading applies EXIF transpose and attempts embedded ICC conversion to sRGB. It composites transparency onto white, resamples by physical pitch and aspect policy, converts sRGB to linear light, then computes Rec.709 luminance. Optional Richardson–Lucy deconvolution pre-sharpens a modeled scattering blur. Beer–Lambert inversion maps luminance to thickness; optional Floyd–Steinberg error diffusion quantizes it to layer-height increments. The mesh engine makes paired front/back grids and boundary walls with consistent winding; a frame adds samples outside the image grid. QA checks finite geometry, connectedness, edge incidence, winding, dimensions, exported bytes, and STL reload. Physical contrast and calibrated transmissivity require real material/lighting measurements.

### 8.7 Runtime gate logic

`TaskRuntime.ship_blockers()` requires at least one required gate, all declared required completion criteria, current requirement-context hashes, non-failed/non-blocked required gates, direct evidence for `PASS`, and unchanged referenced artifact hashes on disk. `TaskRuntime.begin_repair()` hashes action command/parameters/backend/input hashes/category and refuses identical repeats, with at most three attempts per category by default. This is a useful control flow for a **task using this runtime**; it does not make every source file's independent `PASS` label reliable.

## 9. Data Models, Schemas, and State Management

There is **no database migration layer or central SQL database**. Persistent state is JSON/JSONL in task directories, with `.blend` custom properties for Blender scene editing. The following models must be kept distinct:

| Contract | Authority/location | Core fields and meaning |
|---|---|---|
| Bridge request/response | `mcp/bridge_protocol.py` | Request `{protocol,id,method,params,auth}`; response `{protocol,id,status,result}` or `{...,error:{code,message}}`; newline UTF-8 JSON, ≤4 MiB. `status` is `success`, `error`, or `cancelled`. |
| Blender scene snapshot | `modeling/scene.py` | `revision`, `coordinate_space`, `unit`, `scale_length`, `objects`, `annotations`, `history`, `pending`, `capabilities`, `persistence`. Object has stable `id`, world matrix, evaluated mm `vertices`/`triangles`, marker/editable/material/attribute and visibility data. Stored scene metadata key: `blender_core_modeling_v1`. |
| Blender surface selection | `modeling/scene.py` and frontend | `{type:'surface',coordinate_space:'BLENDER_WORLD_MM_Z_UP',object_id,triangle_index,barycentric:[u,v,w],radius_mm,protected_vertices?}`. Marker selection uses `{type:'markers',marker_ids,...}`. Each mutation request also carries `revision`. |
| Blender edit plan/checkpoint | `scene.plan/apply/finish` | Plan records `plan_id`, source revision, affected/protected vertices, weights, operation `surface_offset`, broad-change flag; checkpoint records before/after revisions, mesh names, validation, status. |
| build123d portal request | `build123d_backend.py` | Build `{technique:'box'|'cylinder'|'sphere', dimensions_mm:[x,y,z], description?, name?}`; cylinder X=Y diameters, sphere X=Y=Z. Positive finite components ≤1,000,000 mm in code. Comment includes `task_id`, revision, instruction, and surface selection in `BUILD123D_WORLD_MM_Z_UP`. |
| build123d manifest | `artifacts/build123d/<32-hex>/manifest.json` | `{task_id,backend,spec,artifact,revision,annotations}`. Artifact includes path/URL/bytes/SHA-256, triangle count, watertight flag, topology status, volume, bounds. STL byte hash is verified when snapshotting. |
| Upload request/state | `user_model_backend.py` | Upload `{filename,data_base64,scale_to_mm}`. `state.json` has `task_id`, source filename/hash, scale, current mesh revision, annotations, history, pending, plan. Stored with `original.<ext>`, `model.stl`, optional `preview.stl`. |
| User-model surface selection | `user_model_backend.py` | `{type:'surface',coordinate_space:'USER_MODEL_COORDINATES_MM_Z_UP',object_id:'user-model:<task>:model',triangle_index,barycentric,radius_mm}`. Plan operation is `{type:'surface_offset',distance_mm}`. |
| Lithophane spec/state | `lithophane/spec.py`, `runtime/web_api.py` | Dataclass `LithophaneSpec` v2: physical dimensions/pitch/thickness, shape, aspect mode, color, filament/optical controls, mount/frame/stabilizers. Job `state.json` has spec, image hashes, artifact hashes, QA, gate map and limitations. |
| Historical PartSpec | `spec/part_spec.schema.json`, `codegen/ir.py` | Draft-07 object requiring `id` and `backend`; optional `dimensions`, `features`, `clearances`, `printer`, `notes`. `NormalizedPart` defaults absent values for source generation. |
| ReconstructionSpec | `reconstruction/models/{spec,evidence,geometry,execution}.py` | Pydantic evidence ledger, geometry topology/scaffold/parameters/feature graph/thickness/edge treatments, render contract, validation config, status. Separate from historical PartSpec and portal request. |
| Runtime task records | `runtime/contracts.py`, `runtime/schemas/` | `TaskState`, `TaskEvent`, `ArtifactManifest`, `Evidence`, `GateResult`, `FailureRecord`, `ConversionReport`, `Capability`, schema version `1.0`. `state.json` authoritative, `events.jsonl` history, `job.json` compatibility. |
| Legacy optimizer request/results | `optimizer/models.py` | Pydantic `PrinterProfile`, `MaterialProfile`, `PartSpec`, `OptimizeRequest`, `SlicerSettings`, `OptimizationResult`, `SliceRequest/Result`, `JobRecord/Feedback`. Separate from runtime records. |

Representative portal requests:

```json
{"technique":"box","dimensions_mm":[40,30,20],"description":"Plain block"}
```

```json
{"task_id":"<32 lowercase hex characters>","revision":"<scene revision>",
 "instruction":"Raise this area", "operation":{"type":"surface_offset","distance_mm":1.0},
 "selection":{"type":"surface","coordinate_space":"USER_MODEL_COORDINATES_MM_Z_UP",
 "object_id":"user-model:<task id>:model","triangle_index":0,
 "barycentric":[0.2,0.3,0.5],"radius_mm":10}}
```

The second example is a shape illustration: literal placeholder IDs are not valid. The server validates numeric values, triangle bounds, barycentric values, coordinate-space tag, task ID, and revision.

For Blender construction, the portal first sends a `build_plan` request such as `{"description":"plain cylinder","technique":"cylinder","dimensions_mm":[20,20,30],"tolerance_mm":0.1,"max_iterations":3,"max_seconds":20,"reference":null}`. After reviewing its complete returned plan, it sends `{"revision":"<current Blender snapshot revision>","plan":<unchanged returned plan>,"confirm_assumptions":true}` to `build`. A direct mesh `apply` instead sends `{"plan_id":"<digest>","request":<unchanged original plan request>,"confirm":true,"confirm_broad":false}`. `accept`, `undo`, and `export` take the current scene revision. These examples specify protocol shape; the placeholders must be replaced with server values, and a plan cannot be synthesized by guessing its digest.

## 10. APIs and Integrations

### 10.1 Dashboard HTTP routes (`scripts/web_ui.py`)

Default base address is `http://127.0.0.1:8080`; `frontend/vite.config.js` currently proxies API/artifacts to `127.0.0.1:8082` when using Vite development mode. Use matching `--port 8082` or change the Vite proxy. A built frontend served by `web_ui.py` shares the server's address and needs no dev proxy.

| Method and path | Request → response | Scope |
|---|---|---|
| `POST /api/modeling/{snapshot,build_plan,build,plan,annotate,comment,apply,accept,undo,marker,unmarker,delete_annotation,export}` | JSON body → scene/plan/checkpoint/export JSON. `build_plan` runs locally; others call Blender bridge. | Active Blender portal. |
| `POST /api/build123d/{build,snapshot,comment}` | JSON body → task ID, viewer scene, artifact/annotation. | Active bounded build123d portal. |
| `POST /api/user-model/{upload,snapshot,comment,plan,apply,accept,undo}` | JSON body; upload uses base64 → task scene/artifact/plan. | Active uploaded mesh portal. |
| `GET /api/user-model/limits` | `max_upload_bytes`. | UI source limit discovery. |
| `GET /artifacts/<relative-path>` | File download from scoped artifact root; user-model category requires token. | Artifact serving, including build123d/lithophane. |
| `GET /api/repo/{overview,features,doctor,skills,benchmarks,tools/blender,artifacts}` | Live/introspected JSON; benchmark jobs have list/detail routes. | Developer diagnostics. |
| `POST /api/repo/benchmarks/run` | `{benchmark_id}` → async in-memory job ID; poll `/api/repo/benchmarks/jobs/<id>`. | Developer benchmark runner. |
| `GET /api/lithophane/{filaments,presets}`; `POST /api/lithophane/generate` | Catalog JSON; generation `{image:<data URL>,spec:<LithophaneSpec fields>}` → state/artifacts. | Specialized dashboard workflow. |
| `GET /api/{printers,materials,jobs,export-profile}`; `POST /api/{optimize,generate,analyze-mesh,repair-mesh,optimize-orientation,slice}`; `POST /api/jobs/<id>/feedback` | Historical optimizer/codegen/mesh endpoints. `/api/generate` returns source ZIP; `/api/slice` uses synthetic box. | Legacy/demo, not print-job evidence. |
| `GET /` and frontend assets | Built Vite SPA when `frontend/dist` exists; otherwise older embedded HTML. | Dashboard. |

All POST routes first require the dashboard token and a fixed `Content-Length`; malformed/missing body is 400, over-limit is 413, auth failure is 401. Modeling bridge errors map to 503, remote validation to 422 or stale conflict 409. Direct build123d/user-model validation errors map to 422; missing optional dependencies to 503. Auth is `X-Blender-Core-Token: <token>` or `Authorization: Bearer <token>`, checked using constant-time comparison. Source file serving uses `resolve_in_scope` against traversal and symlink escape.

**Important API asymmetry:** The MCP tools expose generic Blender calls and `build123d_modeling`; the uploaded mesh path currently exists only in the dashboard HTTP API. The REST and MCP wrappers have different response envelopes (`{success,result}` for MCP, direct JSON for HTTP).

### 10.2 Other integration surfaces

| Surface | Contract and external dependency |
|---|---|
| Blender MCP | `blender-core-mcp` from `pyproject.toml`; FastMCP serves `blender_call`, `blender_python`, `blender_scene`, `blender_modeling`, `build123d_modeling`. Bridge starts inside Blender with `register()` and shared token. |
| Local Blender socket | `127.0.0.1:9877`, version `blender-core.bridge.v1`, one JSON line per request/response, auth token. No webhook. |
| Fusion | `mcp/fusion_mcp_client.py` calls an external local Fusion HTTP service. No supported active Fusion product path. |
| OpenAI API | `reconstruction/perception/llm_interpreter.py` reads `OPENAI_API_KEY` for optional `OpenAIProvider`. The supported primitive Blender planner and portal builds do not require it. |
| OpenSCAD/Bambu/Blender CLIs | Various legacy/scripted subprocess integrations. Each needs a real binary and compatible profile; emitted source, 3MF, or a subprocess return code alone does not prove correct geometry/slicing. |
| Browser capture | `scripts/bridge/` and `tools/chrome_extension/` connect through a local reference bridge, historically on 8765. Not the active modeling authority. |
| Webhooks/database | No current webhook entry point or central relational database in the supported paths. |

## 11. Configuration and Environment

| Variable/config | Default or source | Effect / handling |
|---|---|---|
| `BLENDER_CORE_BRIDGE_TOKEN` | Required, no fallback; `mcp/bridge_protocol.py` / bridge server | Shared local secret. MCP and Blender process must see the same value. Do not commit it. |
| `BLENDER_CORE_DASHBOARD_TOKEN` | Generated at server startup if absent | Controls dashboard POST routes and user-model artifact GET. `--auth-token` overrides environment. Printed to server terminal, stored by UI in localStorage after user entry. |
| `BLENDER_CORE_MAX_UPLOAD_BYTES` | 128 MiB | Decoded uploaded source mesh cap in `user_model_backend.py`; UI reads `/api/user-model/limits`. |
| `BLENDER_CORE_MAX_REQUEST_BYTES` | 192 MiB | HTTP JSON envelope cap (allows base64 expansion); fixed Content-Length required. |
| `BLENDER_BIN` | `/opt/homebrew/bin/blender` in lithophane web job | Headless Blender binary path for lithophane audit; other scripts may discover Blender differently. |
| `BLENDER_CORE_BUILD123D_OUTPUT` | `model.stl` in generated build123d source | Output path for the **legacy codegen runner**, not the portal backend. |
| `OPENAI_API_KEY` | None | Optional reconstruction LLM interpreter; may send reference-derived data to external API when explicitly used. |
| `PARAMACRAFT_HOST`, `PARAMACRAFT_API_TOKEN`, `PARAMACRAFT_CORS_ORIGIN` | Host `127.0.0.1`; generated token if absent | Historical template server exposure/auth/CORS. |
| `frontend/vite.config.js` | Proxy to `127.0.0.1:8082` | Development-only backend port mapping; differs from dashboard default 8080. |
| `.agents/AGENTS.md`, `.agents/skills/`, `opencode.json` | Checked-in | Agent operating rules and skill discovery. Guidance does not install dependencies or validate geometry. |
| `.agents/mcp_config.json` | Checked-in Playwright MCP config | Browser test tool config; does not configure the Blender bridge automatically. |
| `pyproject.toml`, `frontend/package-lock.json` | Checked-in | Python package/extras/entry point/pytest paths and npm lock. |
| `.github/workflows/ci.yml` | Checked-in | CI matrix/jobs; selected tests, wheel package smoke, frontend build, Blender 4.2.0 smoke. |

Secrets are environment variables or generated process tokens; no checked-in secret store is used by the supported paths. A loopback binding reduces exposure but does not make arbitrary code execution safe. `scripts/web_ui.py --host` can change the bind address; doing so exposes GET data and a token-protected mutation surface to that network.

## 12. Setup, Build, Run, and Deploy

Run commands from the repository root. These are the current source-supported paths; Blender and build123d need native dependencies appropriate for the host.

### 12.1 Python and dashboard

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e ".[dev,mcp,dashboard]"
python3 scripts/doctor.py
```

For the built dashboard UI:

```bash
cd frontend
npm ci
npm run build
cd ..
python3 scripts/web_ui.py --host 127.0.0.1 --port 8080
```

The server prints its dashboard mutation token. Enter it in the dashboard footer before POST actions. For Vite development, start the Python server on the port configured by `frontend/vite.config.js` (currently 8082), then `cd frontend && npm run dev`; Vite forwards `/api`, `/generate`, and `/artifacts`. Alternatively edit the proxy to the chosen backend port. `npm run preview` serves an already built frontend. There is no checked-in container image, cloud deployment manifest, database initialization, or production reverse-proxy configuration. **Inference:** This is intended as local developer tooling, not a hardened multi-user web service.

### 12.2 Blender MCP scene path

```bash
export BLENDER_CORE_BRIDGE_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
blender-core-mcp
```

In a separate process with the **same token**, start Blender and register the bridge script in that trusted Blender session. One possible launch from the repository root, when `blender` is on `PATH`, is:

```bash
PYTHONPATH="$PWD/src" blender --python src/blender_core/mcp/blender_bridge_server.py
```

The script's `__main__` path calls `register()` and starts the loopback socket/timer. A configured MCP client must invoke the `blender-core-mcp` command. If using an already open Blender session, execute/register that script there rather than launching a second independent scene. `blender_python` and operator tools can modify arbitrary scene data, so give the bridge token only to trusted local clients. Save the working `.blend` to persist Blender-side annotations and checkpoints. A dashboard user also needs the **separate** dashboard token.

### 12.3 Specialized and historical commands

```bash
# Direct lithophane CLI options and doctor help:
python3 scripts/generate_lithophane.py --help
python3 scripts/doctor.py --help

# Legacy lifecycle and codegen help (retained, not supported product paths):
python3 scripts/cad.py --help
python3 -m blender_core.codegen --help

# Legacy ParamaCraft local server:
python3 scripts/paramacraft.py serve --port 8766
```

The dashboard lithophane POST expects `BLENDER_BIN` to point to an installed Blender executable; its default is `/opt/homebrew/bin/blender`. It writes task-owned artifacts under `artifacts/`. OpenSCAD, Fusion, Bambu Studio, and optional reconstruction/optimization modes need their own external services/profiles and should be treated as separate experiments. No supported workflow sends a print job to a machine.

### 12.4 Package build / CI behavior

```bash
python3 -m pip install build
python3 -m build --wheel
```

`pyproject.toml` includes JSON schemas, `data/*.json`, `.scad` built-ins, and ParamaCraft web files as wheel package data. CI installs the wheel outside the checkout and verifies schema/data/template resources plus the `blender-core-mcp` entry point. The wheel is not a self-contained Blender installation.

## 13. Testing Strategy and What It Covers

`pyproject.toml` sets `pythonpath = [".","src","tools"]`, `testpaths = ["tests"]`, and excludes `scratch`, `artifacts`, `tools/model_qa/tests`, and `tests/print_opt` from ordinary recursion. There is no coverage threshold or coverage report configured in CI. Test names and assertions are evidence of **targeted** behavior, not full proof of every model and dependency combination.

| Test group | Main checks |
|---|---|
| `tests/mcp/test_blender_bridge_protocol.py` | Token required, framing and correlation, remote failure mapping, cancellation, operator resolution, wrong-token rejection. |
| `tests/test_modeling_geometry.py`, `test_modeling_planner.py` | Geodesic selection/protected vertices, revision digest, PNG reference restrictions, technique ambiguity, iteration stops. |
| `tests/blender_modeling_integration.py`, `modeling_http_integration.py`, `blender_workflow_smoke.py` | Real Blender scene preservation, snapshots, edit/build/HTTP integration where explicitly run; they are not the default CI command list as standalone filenames lack `test_` prefix. |
| `tests/test_build123d_backend.py`, `test_user_model_backend.py` | Current untracked portal tests: primitive round trip, stale/tampered build123d task, upload original preservation, comment/plan/apply/accept/undo. CI's explicit supported-path test command does not list them yet. |
| `tests/test_web_ui_security.py`, `test_developer_web_api.py` | Dashboard route auth/body/path restrictions and repository diagnostic API behavior. |
| `tests/test_runtime_hardening.py`, `test_task_runtime.py`, `test_evaluators.py`, `test_benchmark_execution.py`, `test_package_resources.py` | Task contracts, state/event persistence, resource packaging, artifact evaluations, benchmark signal and hardening. |
| `tests/test_lithophane_{optical,mesh,quality,blender,color}.py` | Optical mapping/normalization, solid topology, strict input gates, Blender audit path, color experiments. |
| `tests/reconstruction/` and `tests/reconstruction/texture/` | Opt-in BREP, perception, fitting, image metrics, texture mapping/application/failure tests. Some require optional dependencies/external executables. |
| `tests/test_codegen.py`, `test_paramacraft.py`, `test_optimizer_*.py`, `tests/print_opt/`, `tools/model_qa/tests/`, `rfl-core/tests/` | Historical/experimental subsystem unit and integration coverage. Many codegen checks inspect strings; mesh/real-slicer proof requires separate runs. |
| `frontend/tests/modelGeometry.test.js` | Node test of projection/picking/response guard helpers; no `npm test` script in `frontend/package.json`. |
| `tests/test_playwright_e2e.py` | Browser integration requiring a live server; marked `e2e` and host/tool conditions. |

Commands matching current CI or direct tests:

```bash
python3 -m pytest -q \
  tests/mcp/test_blender_bridge_protocol.py \
  tests/test_developer_web_api.py \
  tests/test_runtime_hardening.py \
  tests/test_task_runtime.py \
  tests/test_package_resources.py \
  tests/test_web_ui_security.py \
  tests/test_evaluators.py \
  tests/test_benchmark_execution.py \
  tests/test_skill_workflow.py

python3 -m pytest -q tests/test_build123d_backend.py tests/test_user_model_backend.py
node --test frontend/tests/modelGeometry.test.js
python3 -m unittest discover tools/model_qa/tests -v
python3 -m pytest -q tests/print_opt
```

CI also runs the blueprint skill linter/doctor, `npm ci && npm run build`, and `python3 -m unittest discover -s tests -p test_skill_workflow.py -v` after downloading a SHA-256 pinned Blender 4.2.0 Linux release. `tests/test_skill_workflow.py` includes a real Blender smoke fixture if Blender is available. The dashboard test count is dynamically obtained by `pytest --collect-only` and cached for 30 seconds; it is not a coverage percentage.

**Verification while writing this file (2026-09-25):** Python 3.13.7 with pytest 9.0.1, trimesh 5.0.0 and build123d 0.11.1 ran the five targeted modeling/build123d/upload/security test files listed above: **25 passed**. `node --test frontend/tests/modelGeometry.test.js`: **16 passed**. `npm run build`: **passed** with Vite 5.4.21. The full Python suite, live Blender bridge, headless lithophane job, slicer, and physical print were not executed for this documentation task; this report does not claim they passed.

## 14. Design Patterns and Conventions

* **Ports/adapters, unevenly applied.** The active Blender scene is behind a versioned socket adapter and MCP/HTTP facades. Portal backends expose a small `dispatch(action, request)` API. Historical codegen uses an intermediate representation (`NormalizedPart`) and emitters; runtime conversions report information loss.
* **Revision-bound optimistic concurrency.** Most edit/comment actions include the last snapshot revision; the server rejects stale selections. A timeout leaves mutation outcome unknown, so the client explicitly advises refresh before retrying.
* **Task-owned immutable source plus mutable derived artifact.** Build123d creates new UUID task folders; uploaded mesh retains original bytes and replaces only the normalized working STL at acceptance; lithophane jobs use `rev1` directories and hashes.
* **Evidence-gated state machine.** `TaskRuntime` has explicit phases and requires fresh direct evidence for release. This is more rigorous than historical `JobLedger` stage labels.
* **Fail closed for unsupported geometry.** Planners/spec validators refuse features/inputs they cannot safely produce. User-visible `BLOCKED` or `REVIEW` does not mean a part is invalid; it means necessary evidence or automation is absent.
* **Units and coordinates in names.** Request fields end in `_mm`, `_mm3`, etc.; coordinate-space tags prevent mixing viewer data from unrelated backends.
* **Python style is mixed.** Current modules use type hints/dataclasses and descriptive errors; historical scripts contain condensed statements, in-process execution, and different naming conventions. There is no single enforced formatter/linter gate in CI despite optional `black` and `pylint` dependencies.
* **Frontend is function-component React.** Local `useState`/`useEffect` rather than a global state library; JSON fetch wrappers; no typed TypeScript app despite package type declarations. Vite builds static assets; Canvas renderer owns interaction math.

## 15. Strengths, Weaknesses, Bugs, and Technical Debt

### Strengths backed by source

1. The active Blender bridge has an explicit protocol, authentication, loopback binding, bounded frames, typed transport errors, main-thread `bpy` execution, and no blind retry after timeout.
2. Blender scene revisions include evaluated geometry and visual/material/mesh-channel information, not merely object names. Direct edits use a copied mesh, pre/post snapshots, protected-geometry checks, and reviewable checkpoints.
3. The build123d portal hashes actual STL bytes and refuses tampering; comments bind to artifact revisions. Uploaded mesh source bytes are preserved, and preview acceptance is explicit.
4. Runtime contracts clearly separate provenance from gate status; ship checks revalidate requirement context and artifact bytes. CI checks package resources, transport/security, frontend build, and a real Blender smoke fixture.
5. Lithophane production records distinguish mesh/STL checks from blocked slicer import and physical optical qualification.

### Verified limitations and concrete risks

| Priority | Source evidence | Impact |
|---|---|---|
| High | `mcp/blender_bridge_server.py::_execute_method('run_python')`, `paramacraft/engine.py::Build123dExecutor.execute` | Trusted clients or Python templates execute arbitrary code with process privileges. Token/namespace/allowlisted executable is not isolation. |
| High | `scripts/web_ui.py::do_GET` authenticates only `/artifacts/user_models/` under generic artifact route; `--host` is configurable | Other task artifacts, including lithophane source images and build123d STLs, can be read by clients that can reach the dashboard host. |
| High | `scripts/web_ui.py::_slice` creates and slices `trimesh.creation.box(extents=(50,40,20))` | Legacy endpoint results do not measure the user's job, even if a job ID is supplied. Do not use as cost/time evidence. |
| High | `user_model_backend.py::plan/_deform/_validate_mesh` | Euclidean region can cross thin walls or nearby shells; validation only enforces nonempty/finite/count limits, not self intersection, clearance, or preservation of functional geometry. |
| High | `frontend/src/modelGeometry.js::fittedCamera` spreads a potentially large vertex array into `Math.min(...array)`/`Math.max(...array)`; backend allows 500k upload vertices | Large permitted uploads can exceed JavaScript argument limits or freeze the UI; Canvas painter sorting also scales poorly to 1M triangles. |
| Medium | `scripts/web_ui.py` is a threaded local server; build123d and user-model manifests/states use atomic writes but no per-task lock | Concurrent requests for one task can race, lose comments, or accept/undo against changed state. Revision checks alone are insufficient without serialized mutation. |
| Medium | `build123d_backend.py` accepts dimensions up to 1,000,000 mm and emits the same shape regardless of freeform `description` | Portal is useful for primitives but cannot fulfill arbitrary dimensioned feature requests; size bounds are permissive for a developer UI. |
| Medium | `README.md`, older `docs/REPOSITORY_ANALYSIS.md`, `runtime/web_api.py::get_repo_overview`, and frontend footer disagree with current `docs/SCOPE.md` | A developer can mistake historical routes or a stale “Blender only” label for the current supported boundary. |
| Medium | `lithophane/spec.py` supports more enum variants than `generate_lithophane_job()` allows; `slicer_bambu.py` docstring claims certification while job state says slicer import `BLOCKED` | Catalog/source names can overstate readiness. Physical optical profiles are uncalibrated by default. |
| Medium | `pyproject.toml` base install omits several optional packages used by dashboard, reconstruction, optimizer, and tooling; Blender has its own Python environment | `pip install -e .` alone does not make all routes runnable. Distinguish required extras and host binaries. |
| Medium | `tools/model_qa/model_qa/reporter.py` sets G2 to `PASS` without comparing `spec_dimensions`; historical optimizer and FEA paths include heuristics/placeholders | A named gate can imply measurement that did not occur. Use artifact-bound evaluators and physical tests when appropriate. |
| Medium | Multiple incompatible spec and state formats (`PartSpec`, `ReconstructionSpec`, portal JSON, task runtime, optimizer Pydantic models) | Cross-workflow data migration can silently drop meaning; conversions exist only for selected pairs. |
| Low | Untracked new portal modules/tests are present in the working tree but CI's explicit test list does not include them | A future commit needs to add them to CI to preserve regression coverage. |

**Inferences:** The lack of cross-process locks on portal task state likely becomes a data-loss bug under simultaneous clients; the source shows no serialized mutation around read/modify/write. Canvas size and spread operations are likely practical limits far below the backend's maximum accepted mesh, although the precise browser threshold varies. These are reasoned risks, not a measured failure in this document.

## 16. Prioritized Improvement Recommendations

These are **recommendations**, not existing behavior.

1. **P0: Restrict disclosure and code execution boundaries.** Keep all local services loopback by default, require auth for all non-public artifacts (especially uploaded photos), add task ownership where multiple users are possible, and keep `blender_python` explicitly trusted or replace it with narrower tools for untrusted clients. Run editable Python templates in a genuinely isolated process/environment if that historical feature is revived.
2. **P0: Fix job-specific evidence in the legacy print UI.** Remove or clearly disable `/api/slice` synthetic-job output until it accepts an actual task artifact, applied settings, profile identity, generated toolpath, and parsed metrics. Replace hard-coded G2 success in standalone model QA with a real comparison or `BLOCKED`.
3. **P1: Serialize portal task mutations.** Add per-task file/process locks around manifest and state read/modify/write, preserve an expected revision or ETag check inside that lock, and test simultaneous comment/apply/accept requests.
4. **P1: Scale the viewer to its advertised input limits.** Avoid JavaScript spread over vertex arrays; stream/iterate min/max, decimate or chunk large geometry, use a faster renderer/spatial picking index, and set a tested practical upload/preview cap.
5. **P1: Strengthen uploaded mesh edit validation.** Prefer geodesic or explicitly selectable front/back region semantics, constrain offset by local feature size, detect self intersections/degenerate faces where feasible, and compare protected surface/bounds before acceptance. Keep physical validation separate.
6. **P1: Align source of truth and CI.** Update `README.md`, dashboard overview/footer, older audit headings, and API descriptions to match `docs/SCOPE.md`. Add current build123d/user-model tests and browser smoke to the supported-path CI list once those files are committed.
7. **P2: Converge artifact contracts.** Introduce a common versioned task/artifact envelope across Blender, build123d, upload, lithophane, and `TaskRuntime`, with explicit conversion reports. Keep each geometry authority separate while reusing identity, hashes, ownership, and provenance.
8. **P2: Narrow optional dependency extras and tests.** Define reproducible extras for lithophane, reconstruction, and optimizer paths; discover Blender's actual version at runtime; exercise end-to-end export/reload of each supported geometry path.
9. **P2: Promote features only with feature-level evidence.** For build123d beyond primitives, map spatial comments to named features/dimensions and test regenerated geometry. For lithophanes, qualify variants through real slicer import and measured optical wedges before changing blocked gates.

## 17. Glossary

| Term | Meaning in this repository |
|---|---|
| **MCP** | Model Context Protocol; FastMCP is the model-facing tool server. Blender bridge is a separate local socket service inside Blender. |
| **Geometry authority** | The source whose state defines the actual model: active Blender scene, build123d parametric build artifact, or uploaded task mesh, depending on path. |
| **Evaluated mesh** | Blender's dependency-graph result after transforms/modifiers; used for preview and verification, distinct from editable source mesh. |
| **Scene/artifact revision** | Digest identifying the geometry/state used for a selection or plan. Blender scene, build123d manifest, upload mesh, and runtime integer revisions have different schemes. |
| **Surface pin** | Object ID + triangle index + barycentric coordinates, with radius and coordinate-space tag. It locates a comment/edit on a specific revision. |
| **Barycentric coordinates** | Three non-negative weights summing to 1 that locate a point inside a triangle. |
| **Geodesic radius** | Distance along connected mesh edges from a surface pin; prevents direct crossing through disconnected nearby geometry. |
| **Surface offset** | Weighted movement of selected vertices along their normals, signed in mm. Current direct mesh edit primitive. |
| **Checkpoint / pending edit** | Recoverable scene/mesh state waiting for accept or undo. Not a complete version-control system. |
| **BREP** | Boundary representation solid geometry used by build123d/OpenCASCADE reconstruction experiments; different from triangle STL. |
| **PartSpec / BuildSpec / ReconstructionSpec** | Different historical schemas; same-sounding fields do not imply direct interchangeability. |
| **Evidence provenance** | VERIFIED/MEASURED/OBSERVED/INFERRED/ASSUMED/UNKNOWN label describing how a datum was obtained. |
| **Gate** | Requirement decision PASS/FAIL/BLOCKED/NOT_APPLICABLE. A gate result needs method, evidence and current artifact/requirements to be credible. |
| **STL** | Triangle mesh export with no intrinsic units; the repo's active portal contracts interpret coordinates as millimetres. |
| **3MF** | Container for 3D model/project data. Writing one is not equivalent to proving a target slicer loaded its settings. |
| **Lithophane** | Image encoded as variable thickness for backlighting. Optical model quality depends on actual filament and light. |
| **IoU** | Intersection over union of two binary silhouettes; used in bounded reference-revolve comparisons. |
| **FDM** | Fused deposition modeling 3D printing; local geometry checks do not certify print/fit/strength. |
| **Task-owned artifact** | File under an isolated `artifacts/<task>/...` path, with identity and often a content hash. |

## 18. Quick Reference for AI Agents and Developers

### Find the right authority

| Intent | Start here | Avoid this pitfall |
|---|---|---|
| Inspect or change active Blender model | `mcp/blender_server.py` → `mcp/bridge_protocol.py` → `mcp/blender_bridge_server.py` → `modeling/scene.py`; UI `ModelingStudio.jsx` | Do not infer scene geometry from README or a screenshot; call `snapshot()` and obey revision/scale/editability limits. |
| Add a safe Blender direct-edit operation | `modeling/scene.py::plan/apply/finish`, `modeling/geometry.py`, `tests/blender_modeling_integration.py` | Preserve originals and unrelated objects, recheck actual evaluated output, leave unsupported semantics blocked. |
| Add a Blender primitive/reference build | `modeling/planner.py`, `modeling/build.py`, `BuildPanel.jsx` | Text description is not an executable feature specification. Keep plan digest, render evidence, bounded attempts. |
| Extend portal parametric CAD | `build123d_backend.py`, `Build123dStudio.jsx`, `test_build123d_backend.py` | Current comments do not modify CAD; map intent to named parameters and verify regenerated STL. |
| Extend uploaded mesh edit | `user_model_backend.py`, `UserModelStudio.jsx`, `test_user_model_backend.py` | Current region uses Euclidean distance; do not claim a watertight flag proves edit quality. |
| Change viewer/picking | `modelGeometry.js`, `ModelPreview.jsx`, `frontend/tests/modelGeometry.test.js` | Keep drawing/picking coordinate convention aligned; verify large-mesh behavior and ambiguous overlaps. |
| Add API route | `scripts/web_ui.py` and `frontend/src/api.js` | Apply token/body/path bounds; distinguish HTTP response shape from MCP response envelope. |
| Modify lithophane quality | `lithophane/spec.py`, `optical_dsp.py`, `mesh_engine.py`, `qa.py`, `runtime/web_api.py`, `scripts/blender_lithophane_validate.py` | Check both generated and exported geometry; only promote gated variants after slicer/physical evidence. |
| Work on task evidence/gates | `runtime/contracts.py`, `schemas/`, `store.py`, `lifecycle.py`, `evaluators.py` | `PASS` requires direct evidence and current artifact/requirement hashes. |
| Understand old optimizer/templates | `optimizer/`, `tools/print_opt/`, `paramacraft/`, `codegen/` | They are retained reference/experimental paths; do not treat synthetic slicing or source emission as supported production output. |

### Common change checklist

1. Identify which of the three supported geometry authorities owns the request and what units/coordinate space it uses.
2. Obtain a current snapshot/task revision; keep source geometry and unrelated objects intact.
3. Define a bounded operation and make its plan inspectable before applying it. Require a fresh revision at mutation time.
4. Check the actual evaluated/exported geometry, including dimensions and protected regions; attach hashes and honest `BLOCKED` results for unavailable checks.
5. Add focused tests at the boundary changed: pure geometry helper, backend artifact round trip, HTTP auth/stale request, or real Blender fixture as appropriate.
6. Update scope/API descriptions if a capability is promoted. Keep the output and test evidence tied to the current artifact, not a historical report.

### Current source-of-truth order

For product scope, use `docs/SCOPE.md`, then current executable source/tests, then `README.md`/implementation status, then older architecture audits and subsystem guides. For a specific task's geometry, use its current `.blend` scene or task-owned artifact plus revision/hash; prose is context, not model evidence. If any of these conflict, state the conflict and verify the active path before claiming a capability or successful print.
