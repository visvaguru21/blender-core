---
name: parametric-tdd-and-qa
description: Use when building, changing, reviewing, or releasing OpenSCAD, build123d, or Blender geometry; defines falsifiable feature tests, parameter regressions, export round trips, and artifact-specific quality gates.
---

# Parametric TDD and Geometry QA

Follow `../../AGENTS.md`. Prove that the exported artifact is the requested part,
not merely a watertight object. Keep evidence tied to its hash and spec revision.

## Red, Build, Independently Verify

1. Convert each requirement into an assertion with units, tolerance, and method.
   Demonstrate a meaningful negative fixture fails: missing hole, open shell,
   wrong scale, wrong part count, or out-of-range parameter.
2. Build the smallest geometry satisfying the contract. Separate authoring
   parameters from triangulation resolution and print settings.
3. Load the actual exported file in an independent consumer. Reject missing,
   empty, stale, non-finite, or unreadable artifacts. Inspect scene/assembly
   transforms and units before flattening multiple objects.
4. Run the gates below. Retain raw logs and limitations; never turn an unsupported
   test into a passing result. Re-run affected gates after each repair.

| Gate | Evidence required |
|---|---|
| G1 Specification | Correct consumer schema; critical assumptions approved; feasible parameter relationships |
| G2 Dimensions/features | Measured dimensions and specified features within their individual tolerances; floor/wall sections where relevant |
| G3 Topology | Nonempty finite mesh, edge incidence, boundary edges, winding, signed volume, degenerates, intended connected components |
| G4 Manufacturing | Transformed placement and actual profile envelope; wall/overhang assessment with coverage; verified slicing when print-ready is requested |
| G5 Drawing fidelity | Dimensioned projection compared with source dimensions; file existence is insufficient |
| G6 Visual fidelity | Correct cameras and nonempty registered masks; multiple views and clearly stated comparison limitations |

All printable meshes need G1-G4 regardless of complexity. G5/G6 apply when
drawings/reference matching are deliverables. Render-only work does not require
slicing. A required unavailable check is `BLOCKED`; an irrelevant check is
`NOT_APPLICABLE` with a reason.

## Measure the Right Properties

- `trimesh.is_watertight`, positive signed volume, and consistent winding are
  useful but do not prove absence of self-intersections or dimensional accuracy.
  Do not assume a generic `mesh.is_manifold` property exists.
- Report measurements before cleanup. Vertex welding, hole filling, remeshing,
  and degenerate removal can alter features; repair an export copy and remeasure.
- Test holes by analytic BREP checks, sections, or explicitly validated geometric
  queries. A nominal parameter name, a smooth render, or correct bounding box is
  not evidence that a hole, thread, cavity floor, or snap-fit exists.
- Sampled wall thickness must report method and coverage; a minimum bounding-box
  extent or nearest-vertex distance is not a wall-thickness certificate.
- For Blender, inspect evaluated geometry and world transforms, then independently
  check STL round-trip dimensions. Preserve the editable source modifier stack.
- Test min/default/max valid parameter sets and coupled boundary cases. Assert
  invalid combinations fail clearly. Test determinism with fixed seeds and
  dimensional/feature invariants rather than requiring identical triangulation.

## Repository Tools and Limits

Read `../../../docs/REPOSITORY_ANALYSIS.md` before relying on bundled wrappers.
`tools/model_qa/` has useful topology primitives, but its reporter's G2 label is
not a dimension comparison. The blueprint drawing checker does not establish
drawing fidelity, and the silhouette checker accepts empty/empty masks. Neither
is sufficient release evidence without independent checks.

Run relevant tests explicitly from the repository root:

```bash
python3 -m pytest tests/test_codegen.py
python3 -m pytest tests/print_opt
python3 -m unittest discover -s tools/model_qa/tests
```

Dependencies and external CAD tools may be missing. Root pytest configuration
does not recurse into every QA suite, and codegen string tests do not prove the
generated source executes. Add a real known-size export test for a changed backend.

## Result and Repair Budget

Report assertion, expected range, measured value, method, artifact hash, evidence
path, and `PASS`/`FAIL`/`BLOCKED`/`NOT_APPLICABLE`. On failure change one suspected
cause, rebuild to a new revision, and compare. Stop after three unsuccessful
targeted repairs or earlier if further work requires a user decision. Ship only
the completion level supported by the evidence; hand slicing to
`print-performance-audit` when manufacturing verification is required.
