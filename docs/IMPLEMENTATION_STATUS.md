# Runtime Architecture Implementation Status

This branch implements the first incremental slice of the attached architecture
plan. It is intentionally not a claim that Blender Core is production-certified
or that every legacy backend is now evidence-safe.

## Current scope

The implementation status below describes retained runtime infrastructure, not
all supported product workflows. The active product scope includes Blender scene
creation/modification through Blender MCP and the bounded build123d portal path,
as defined in [Supported Scope](SCOPE.md). OpenSCAD, ParamaCraft, print
optimization, and slicer integrations remain out of scope until they have
independent owners and evidence-backed contracts.

## Implemented in this slice

- Versioned JSON contracts and Python records for task state, task events,
  capabilities, evidence, artifact manifests, failures, conversions, and gates.
- Append-only `events.jsonl` plus authoritative `state.json`, with legacy
  `job.json` retained only as a compatibility projection.
- Revisioned task artifacts with SHA-256 manifests and workspace path checks.
- Local capability discovery for repository revision, Python packages, binaries,
  and localhost service ports; all 13 checked-in skills are represented in the
  capability registry and classified per task.
- Explicit PartSpec -> NormalizedPart -> BuildSpec -> BackendRequest adapters
  with conversion reports documenting dropped and generated fields.
- Extended audited adapters: `optimizer_spec_to_normalized_part`,
  `normalized_part_to_optimizer_spec`, `template_params_to_part_spec`, and
  `backend_request_to_executor_args`.
- Lifecycle transition enforcement, evidence-separated gate results, direct
  evidence requirements for PASS, ship blockers, failure taxonomy, bounded
  repair attempts, changed action fingerprints, and advisory recovery memory.
- `cad discover`, `cad status`, `cad evidence`, and `cad gate` commands, plus
  revision-aware `cad new/spec/generate/build/test/review/ship` behavior.
- `CommandPolicy` execution routing: CLI executors, backend compilers, and Bambu
  slicer bridges routed through executable allowlists and resource limits.
- HTTP service and catalog hardening: ParamaCraft server bound to localhost (`127.0.0.1`)
  by default, path-traversal and symlink-escape rejection with `resolve_in_scope`,
  request payload size limits (10MB), and optional token authentication.
- Independent artifact evaluators: `DimensionalEvaluator` (G2 tolerance checks),
  `TopologyEvaluator` (G3 watertight manifold checks), and `ManufacturingEvaluator`
  (G4 print volume and slicer readiness checks) operating directly on task artifacts.
- A build123d portal backend for bounded box/cylinder/sphere generation, hashed
  task-owned STL artifacts, viewer-compatible snapshots, and revision-bound
  spatial comments.
- A task-owned user-model portal path for STL/OBJ/PLY/OFF uploads, explicit
  unit scaling, revision-bound surface comments, and reversible spatial offset
  previews that preserve the original upload.
- Executable benchmark scenarios: `run_benchmark` and `run_all_benchmarks` executing
  all 10 defined benchmark scenarios with real geometric/error signal evaluation
  and automated metric aggregation via `evaluate_runs`.

## Operational Boundaries and Hardware Qualification

- Physical print qualification and real-world FDM fit calibration require physical
  inspection and print coupons; simulated slicer times and geometry passes do not
  constitute physical manufacturing certification.
- Proprietary external cloud CAD backends (e.g. Autodesk Fusion 360) depend on live
  MCP daemon availability and authenticated local session connectivity.
- When Blender or Bambu Studio desktop applications are not installed on a host,
  related rendering and slicing gates resolve explicitly to `BLOCKED`.
