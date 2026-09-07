# Runtime Architecture Implementation Status

This branch implements the first incremental slice of the attached architecture
plan. It is intentionally not a claim that Blender Core is production-certified
or that every legacy backend is now evidence-safe.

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
- Lifecycle transition enforcement, evidence-separated gate results, direct
  evidence requirements for PASS, ship blockers, failure taxonomy, bounded
  repair attempts, changed action fingerprints, and advisory recovery memory.
- `cad discover`, `cad status`, `cad evidence`, and `cad gate` commands, plus
  revision-aware `cad new/spec/generate/build/test/review/ship` behavior.
- Benchmark scenario definitions and metric aggregation for the plan's
  recovery, confidence, intervention, efficiency, latency, regression,
  repeated-action, and blocked-task measures.

## Not yet implemented / still blocked

- Existing OpenSCAD, build123d, Blender, Fusion, and slicer executors are not
  all routed through the new `CommandPolicy`; generated Python remains an
  explicit trust boundary and is not a full sandbox.
- The HTTP services and template catalog still need the complete localhost,
  authentication, resource-limit, and symlink-safe hardening pass.
- Legacy ParamaCraft and optimizer paths still produce some root-level outputs,
  synthetic slice/FEA results, and heuristic QA; they are not automatically
  converted into passing artifact-specific gates.
- Independent dimensional, feature, topology, manufacturing, drawing, and
  visual evaluators still need implementation and real exported-artifact tests.
- Optimizer `PartSpec`, blueprint `BuildSpec`, Blender-AI-OS templates, and
  backend-specific requests still need audited adapters beyond the initial
  codegen/blueprint boundary.
- The benchmark list is a contract for evaluation; it does not yet execute all
  ten scenarios against real CAD/slicer binaries or physical prints.
- CI/dependency installation and the broader pytest suites still need to be
  wired into a reproducible environment. Blender and slicer checks remain
  `BLOCKED` when those tools are unavailable.
