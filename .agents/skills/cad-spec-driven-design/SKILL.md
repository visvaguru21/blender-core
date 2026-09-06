---
name: cad-spec-driven-design
description: Use when specifying a CAD part, Blender model, enclosure, bracket, or parametric template; resolves dimensions, fit, uncertainty, backend support, and measurable acceptance criteria before geometry creation.
---

# CAD Spec-Driven Design

Follow `../../AGENTS.md`. Turn intent into a testable contract, not an exhaustive
questionnaire. For already specified edits, retain the existing constraints and
ask only about consequential gaps.

## Specify Before Building

1. Inspect the existing model, drawing, template, and task context. Identify the
   target object, excluded props, intended use, and requested output formats.
2. Record dimensions with units, datum, internal/external meaning, tolerance,
   evidence source, and `OBSERVED`, `INFERRED`, or `ASSUMED` classification.
   A photograph without a trusted scale anchor cannot establish millimetres.
3. Resolve critical unknowns: mating hardware, load direction/magnitude, material,
   temperature, assembly motion, and mandatory dimensions. Offer explicit options
   when the user lacks measurements; do not silently substitute convenient values.
4. Define feature assertions before implementation: hole count/diameter/position,
   floor continuity/thickness, usable cavity volume, thread geometry, minimum
   clearance, part count, and required motion. A bounding box is insufficient.
5. Select the smallest supported backend. Check its source or build a minimal
   probe for unusual features before promising exports or backend equivalence.

| Need | Preferred route | Boundary |
|---|---|---|
| Precise solids, mating parts, genuine STEP | build123d / verified Fusion bridge | Inspect exported BREP; bridge is external |
| Existing OpenSCAD template customization | ParamaCraft/OpenSCAD | Validate parameter relationships and actual output |
| Organic mesh, scene edits, visualization | Blender | Mesh export is not editable BREP STEP |
| Photo reconstruction | Blueprint skill, then chosen backend | Hidden geometry and scale remain uncertain |

The codegen `PartSpec`, blueprint `BuildSpec`, optimizer `PartSpec`, and
`Blender-AI-OS` specification are different schemas. Read the selected consumer
and schema. Never pass one to another because they share the word "spec".

## Fit and Manufacturing Decisions

- Default to P1S/0.4 mm only when the user has not specified another machine.
  Check actual placement, support, brim, and exclusion regions before splitting.
- Record clearance convention. For a bore and pin, diametral clearance is
  `bore_diameter - pin_diameter`; radial clearance is half that. Positive clearance
  is not interference. A reliable press fit requires calibration and material data.
- Example starting hypotheses, not guarantees: a 3.3 mm M3 clearance hole or
  0.2-0.3 mm per-side sliding allowance. Hardware standards, orientation, shrinkage,
  and calibration may require different values. Do not infer tap drills from a
  universal "bolt diameter minus 0.2 mm" formula.
- Derive wall targets from material, load, actual line width, and slicer behavior.
  Nozzle diameter is not extrusion width; perimeter count is not proof of strength.
- Make parameter constraints relational: `2 * wall < outer_width`, floor below
  total height, hole edge distance, positive remaining ligament, valid fillet
  radius. Reject invalid combinations instead of silently clamping geometry.

## Output Contract

For substantial work, write a short `implementation_plan.md` and the selected
consumer's spec in `artifacts/<task-id>/<revision>/`. Include:

| Field | Required content |
|---|---|
| Goal | Intended use, exclusions, deliverables |
| Evidence | Dimension, unit, tolerance, source, confidence category |
| Parameters | Type, bounds, step, default, dependencies |
| Interfaces | Datums, hardware, clearance convention, motion |
| Process | Backend, versions, material, printer, coordinate units |
| Acceptance | Assertion, measurement method, threshold, required/optional |
| Unknowns | Impact, decision owner, approval evidence |

For blueprint `BuildSpec`, validate with
`python3 .agents/skills/blueprint-to-3d-model/scripts/validate_spec.py <spec-path>`.
Its current validator requires approval on each `ASSUMED` dimension as well as
assumption records. Never mark approval on the user's behalf. Schema acceptance
does not establish geometric feasibility or feature completeness.

Handoff to the authoring skill with the approved constraints and assertions.
For a simple change, the same contract can be a few lines in task notes.
