---
name: cad-spec-driven-design
description: >-
  Use to turn CAD/model intent into measurable dimensions, fit, parameter constraints,
  and backend/output choices, including “make this fit my hardware.” Do not delay
  fully specified small edits with an exhaustive questionnaire.
---

# CAD Spec-Driven Design

Follow repository-root `AGENTS.md`. Produce a testable contract before geometry.

## Workflow

1. Inspect the request and actual existing model, drawing, or template.
2. Record target, purpose, exclusions, and requested formats.
3. Classify dimensions as `OBSERVED`, `INFERRED`, or `ASSUMED`, with units, datums, internal/external meaning, tolerance, and source.
4. Resolve critical fit, hardware, load, material, temperature, or motion unknowns. Offer explicit options without treating assumptions as approval.
5. Define feature assertions: hole count/positions/diameters, floor/wall continuity, cavity size, threads, part count, clearance, and motion.
6. Choose the smallest supported backend:
   - build123d or a verified external Fusion bridge for precise BREP/STEP.
   - Existing OpenSCAD/ParamaCraft template for supported customization.
   - Blender for meshes and visualization.
   - Blueprint skill for reconstruction evidence.
7. Inspect the selected consumer schema. Codegen `PartSpec`, blueprint `BuildSpec`, optimizer `PartSpec`, and `Blender-AI-OS` specifications are not interchangeable.
8. Validate finite values, types, and relational constraints. Reject invalid combinations rather than silently clamping.

## Fit and Manufacturing

Apply the default machine only if none is specified. Account for transformed placement and print footprint.

State clearance convention. Positive bore-minus-pin diameter means diametral clearance, not interference. Treat example allowances as starting hypotheses, never universal fit rules. Do not derive tap drills from arbitrary subtraction.

Separate nozzle diameter, actual line width, wall geometry, and strength. Use calibrated fit coupons where needed.

## Output

For substantial work, return/write the approved task-owned plan and the selected consumer's specification containing:

| Field | Content |
|---|---|
| Goal | Use, exclusions, deliverables |
| Evidence | Dimension, unit, tolerance, source, classification |
| Parameters | Types, defaults, bounds, dependencies |
| Interfaces | Datums, hardware, clearance, motion |
| Process | Backend/version, material, machine, units |
| Acceptance | Assertion, method, threshold, applicability |
| Unknowns | Impact, owner, approval evidence |

Use concise notes for small edits. Schema validation is not proof of feasibility.

### Examples

- Input: “Make this lid slide smoothly.”
  Output: Mating geometry and per-side allowance contract, with calibration need explicit.
- Input: “Change only the height to the supplied dimension.”
  Output: Scoped height assertion and preserved existing constraints; no redundant interview.
