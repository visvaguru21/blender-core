---
name: adaptive-print-optimization
description: >-
  Use for requests to reduce predicted print time or filament, reinforce selected
  regions, or test orientation and regional modifiers. Compare real slices under
  controlled conditions; not physical strength certification or defect diagnosis.
---

# Adaptive Print Optimization

Follow repository-root `AGENTS.md`. Run bounded geometric/process experiments; do not treat repository heuristics as certified optimization.

## Workflow

1. Identify the exact mesh/project, revision, units, transforms, material, machine, nozzle, functional constraints, and objective.
2. Verify source geometry with `parametric-tdd-and-qa`. Preserve the baseline and resolve printer, filament, process, supports, and placement.
3. Choose one hypothesis and define quality thresholds, budgets, and meaningful improvement before generating candidates.
4. Inspect feature detection and sampling coverage. Nearest-vertex spacing is not measured wall thickness.
5. Discover the installed optimizer and inspect help/source before using the documented candidates:

       python3 .agents/skills/adaptive-print-optimization/scripts/doctor.py
       python3 .agents/skills/adaptive-print-optimization/scripts/optimize.py <mesh-path> --outdir <task-revision-dir> --profile functional-structural

6. Verify whether `PrintOptimizerPipeline.run_optimization` is the actual execution path. Do not assume lifecycle wrappers, `max_iterations`, or named gate counts implement equivalent behavior.
7. Confirm any recommended orientation is applied to packaged geometry. Check modifier topology, useful width, coverage, protected surfaces, supported setting keys, overlap precedence, object IDs, triangle indexing, units, build transforms, and slicer interpretation.
8. Reject reductions in walls or supports that violate requirements. ZIP/XML validity alone does not establish 3MF compatibility.
9. Slice baseline and candidate with `print-performance-audit`. Verify regional settings actually change the intended toolpaths.

Compute percentage savings only from comparable values with a valid positive baseline:

$$
\text{savings percent}=100\frac{\text{baseline}-\text{candidate}}{\text{baseline}}
$$

Preserve negative savings as regressions. Missing, zero, simulated, stale, or wrong-job metrics cannot establish improvement.

## Decision and Output

Return hypothesis, controlled settings, changed factor, baseline/candidate hashes, raw metrics and units, gate table, tradeoffs, selected artifact, and physical-test limitations.

Keep the verified baseline when a candidate fails or evidence is blocked. Stop after three unsuccessful targeted revisions or when gains fail the predefined meaningful-improvement criterion. Material savings do not prove preserved strength or finish.

Consult relevant resources only as needed: `resources/physics.md`, `zones.md`, `strategies.md`, `3mf-format.md`, `failure-modes.md`, and `toolchain.md`.

### Examples

- Input: “Can this use less filament without changing the outside?”
  Output: Protected exterior contract, one controlled internal-settings experiment, actual slice comparison, no strength guarantee.
- Input: “The candidate reports zero seconds.”
  Output: Invalid metric flagged; comparison `BLOCKED`, not 100% savings.
