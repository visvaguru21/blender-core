---
name: adaptive-print-optimization
description: Use when experimenting with regional modifiers, reinforcement, orientation, or time and filament reduction for STL/3MF prints; validates modifier geometry and compares actual baseline and candidate slicer outputs under controlled settings.
---

# Adaptive Print Optimization

Follow `../../AGENTS.md`. This repository implements experimental geometric
heuristics, not certified mechanical optimization. Its strength scores and
placeholder CalculiX outputs must not qualify load-bearing or safety-critical parts.

## Establish a Controlled Experiment

1. Identify the exact mesh/project, units, component transforms, material, machine,
   nozzle, intent, loads if known, surface constraints, and optimization objective.
   Do not invent a calibrated confidence score or infer safety from appearance.
2. Verify source geometry with `parametric-tdd-and-qa`. Preserve the unmodified
   input and establish a reproducible baseline with resolved printer, filament,
   process, support, and placement settings.
3. Pick one testable hypothesis: reinforce a known hole ligament, reduce bulk
   infill, change orientation, or adjust layer height within surface constraints.
   Set budgets and quality constraints before seeing the result.
4. Inspect detected features and thickness sampling coverage. Heuristic nearest
   vertex spacing is not measured wall thickness; proposed zones need review.

## Run the Implemented Pipeline

Commands run from the repository root; inspect `--help` and source as needed:

```bash
python3 .agents/skills/adaptive-print-optimization/scripts/doctor.py
python3 .agents/skills/adaptive-print-optimization/scripts/optimize.py <mesh-path> --outdir <task-revision-dir> --profile functional-structural
```

The direct optimizer script calls `PrintOptimizerPipeline.run_optimization`.
Do not rely on the lifecycle wrapper as an equivalent verified invocation.
Review these implementation limits before accepting its report:

- The orientation recommendation is not automatically applied to packaged geometry.
  Apply an approved transform explicitly and verify it survives 3MF packaging.
- `max_iterations` is not an implemented automatic optimization loop. Run bounded,
  separately recorded candidate experiments yourself when required.
- Zone detection, generated modifier coverage, and validation are partial. A
  named "12-gate" protocol does not mean all twelve checks ran.
- Pipeline `PASS` does not establish successful slicing or budget compliance.
  Missing metrics can be converted to zeros by comparison code. Treat them as blocked.
- Current thin-wall strategy can reduce walls and disable supports. Reject
  candidate settings that violate the actual geometry/material constraints.

## Verify Every Candidate

Check intended base geometry is unchanged unless redesign was approved. Verify
modifier watertightness, minimum useful width for the chosen line width, overlap
with the intended region, no accidental coverage of protected surfaces, legal
setting keys/values, and precedence of intersecting modifiers. Check 3MF object
IDs, triangle indexing, units, build transforms, metadata, and non-printing modifier
semantics in the target slicer. ZIP/XML validity is not slicer compatibility.

Slice baseline and candidate under controlled settings using
`print-performance-audit`. Keep complete commands, versions, resolved profiles,
logs, G-code/slice data, artifact hashes, and raw metric fields. Inspect that the
intended regional settings actually affect toolpaths. Do not use synthetic box
telemetry or a GUI preview as evidence of a completed slice of this part.

Compute savings only from valid positive baseline metrics with comparable units:
`100 * (baseline - candidate) / baseline`. Report regressions as negative savings.
Slicer-derived time and mass are predictions, not measured real-world performance.
No strength or surface-quality preservation claim follows from saving material.

## Decide and Stop

Accept only a candidate meeting every required quality gate and stated budget.
Keep the baseline if candidates regress or verification is blocked. Stop after
three unsuccessful targeted revisions or when improvement is immaterial relative
to the stated objective. Report the hypothesis, changed settings, evidence,
tradeoffs, selected artifact, and remaining physical-test needs.

## Supporting Resources

These describe candidate strategies, not guarantees of implemented checks:

- [Physics heuristics](resources/physics.md)
- [Zone taxonomy](resources/zones.md)
- [Candidate strategies](resources/strategies.md)
- [3MF structure](resources/3mf-format.md)
- [Failure modes](resources/failure-modes.md)
- [Slicer integration](resources/toolchain.md)

When these resources conflict with installed tools or verified implementation,
use the actual runtime contract and record the discrepancy.
