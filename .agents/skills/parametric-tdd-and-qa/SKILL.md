---
name: parametric-tdd-and-qa
description: >-
  Use to verify changed or released CAD/Blender geometry, parametric variants, and
  exports, including “is it really printable?” or “prove the feature exists.”
  Bind evidence to artifacts; watertightness alone is not specification compliance.
---

# Parametric TDD and Geometry QA

Follow repository-root `AGENTS.md`.

## Test Before Trust

1. Convert requirements into assertions with units, tolerances, and measurement methods.
2. Exercise meaningful negative fixtures: missing hole, wrong scale, empty mesh, open shell, invalid parameter, or wrong component count.
3. Build the smallest valid geometry.
4. Independently reload the actual export; reject missing, stale, unreadable, empty, or non-finite outputs.
5. Inspect units and assembly transforms before flattening.
6. Re-run affected assertions after each geometry/settings change.

| Gate | Required evidence |
|---|---|
| G1 Specification | Correct schema, approved critical assumptions, feasible constraints |
| G2 Dimensions/features | Measured dimensions and functional features within tolerances |
| G3 Topology | Finite nonempty geometry, edge incidence, boundaries, winding, degenerates, components, meaningful volume |
| G4 Manufacturing | Actual process/envelope fit, relevant walls/overhangs, and verified slicing for print-ready claims |
| G5 Drawing fidelity | Measured compatible projections against source dimensions |
| G6 Visual fidelity | Nonempty registered comparisons with appropriate views and limitations |

Evaluate G1–G4 for printable deliverables, distinguishing geometry-level manufacturing assessment from completed slicing. Apply G5/G6 when reference fidelity is in scope. Do not require printing gates for rendering-only work.

## Measurement Discipline

- Analytic features, sections, or validated queries establish holes and walls; parameter names and bounding boxes do not.
- Preserve pre-cleanup measurements; repairs can change the part.
- Report wall and surface sampling coverage.
- Do not assume `mesh.is_manifold` exists or equate watertightness with self-intersection freedom.
- Test min/default/max and coupled parameter cases, plus invalid inputs.
- Scope determinism to dimensional/feature invariants and fixed seeds; identical triangulation is not always required.

Inspect `docs/REPOSITORY_ANALYSIS.md` and relevant checker source. Verify whether reporter labels measure what they claim, including dimension checks and empty-mask rejection.

Candidate suites, subject to repository inspection:

    python3 -m pytest tests/test_codegen.py
    python3 -m pytest tests/print_opt
    python3 -m unittest discover -s tools/model_qa/tests

String-generation tests do not prove CAD execution. Add a real known-size backend export test when changing a backend.

## Output

Return assertion, expected range, observation, method, artifact hash/revision, evidence path, and gate status. Preserve failing evidence and stop after three unsuccessful targeted repairs.

Keep one working `.blend`; new exported/test revisions do not require new live Blender project files.

### Examples

- Input: “QA says G2 passes, but it never measured the bore.”
  Output: Bore-specific independent assertion; G2 remains blocked until measured.
- Input: “Both silhouettes are blank and similarity is perfect.”
  Output: Invalid comparison rejected and negative-fixture regression added.
