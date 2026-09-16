---
name: print-failure-diagnosis
description: >-
  Use after observed FDM defects such as warping, stringing, shifts, poor bonding,
  missing details, or failed fit. Rank evidence-backed hypotheses and small tests;
  not preprint certification or autonomous printer operation.
---

# Print Failure Diagnosis

Follow repository-root `AGENTS.md`.

## Establish Evidence

Identify exact G-code/project/source, machine/nozzle, material conditioning, profiles, orientation, plate, supports, onset layer/time, and repetition pattern. Request relevant photos, layer views, messages, or measurements.

Distinguish modeled-feature absence, slicer omission, and physical failure.

For smoke, overheating, collision, or electrical/mechanical danger, stop experiments and recommend safe shutdown and manufacturer guidance. Do not bypass interlocks, improvise hazardous maintenance, or start jobs without authorization.

## Diagnose and Test

| Symptom | Candidate causes | First discriminating evidence |
|---|---|---|
| Poor first layer | Plate/profile, contamination, leveling, extrusion | Actual paths and deposition |
| Warping | Thermal gradients, adhesion, geometry, cooling | Lift onset and contact area |
| Stringing | Moisture, temperature, travel/retraction | Conditioning and controlled travel test |
| Weak bonding | Flow, obstruction, temperature, orientation | Deposition/fracture and flow evidence |
| Shifts | Collision, adhesion loss, motion fault | Onset and machine messages |
| Missing details | Source defect, thin geometry, path generation | Source sections versus sliced layer |
| Fit failure | Geometry, compensation, process bias | Interface measurements and coupons |

Rank plausible causes with supporting and counter-evidence. Change one factor with a predicted observable outcome and abort criteria, using a small representative test where possible.

Stay within printer, plate, and material guidance. Do not prescribe universal temperatures, solvents, retraction, or strength ratios.

Obtain real observations after authorized tests. Stop after three unsuccessful targeted tests or earlier for safety, cost, or missing evidence.

Inspect `optimizer/job_store.py` before relying on its filtering/persistence. Verify readback; stored suggestions are not a trained adaptive controller.

## Output

Return symptom/job identity, ranked hypotheses, proposed/executed tests, raw observations, demonstrated correction if any, applicability limits, and next useful check. No physical observation means a provisional diagnosis.

### Examples

- Input: “One wall disappears at exactly the same place every print.”
  Output: Compare source section and exact sliced layer before changing temperature.
- Input: “There was smoke from the printer.”
  Output: Stop experimentation and give safe-shutdown/manufacturer-guidance direction.
