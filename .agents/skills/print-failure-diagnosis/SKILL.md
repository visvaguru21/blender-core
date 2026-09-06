---
name: print-failure-diagnosis
description: Use when diagnosing failed FDM prints such as warping, poor first layers, stringing, layer shifts, weak bonding, or missing features; correlates photos and actual job settings to bounded experiments without treating heuristics as confirmed causes.
---

# Print Failure Diagnosis

Follow [operating rules](../../AGENTS.md). Use this after an observed print defect,
not as a substitute for preprint [slicing audit](../print-performance-audit/SKILL.md).
Photos suggest hypotheses; they rarely prove a single root cause.

## Establish What Actually Happened

Identify the exact printed G-code/project and source hashes, machine/nozzle,
material and conditioning, profiles, orientation, plate type, supports, and time
or layer of failure. Ask for relevant photos, slicer layer views, messages, and
whether the defect repeats at the same location. Distinguish a missing modeled
feature from a slicing omission and from a physical printing failure.

For collision, overheating, smoke, or electrical/mechanical danger, stop automated
experiments and recommend safe shutdown and manufacturer guidance. Do not bypass
interlocks, invent maintenance procedures, or modify firmware to mask a defect.
Never start a printer job without explicit authorization.

## Form Competing Hypotheses

| Symptom | Plausible causes | Cheapest useful check |
|---|---|---|
| Poor first layer | Contamination, leveling/offset, extrusion, wrong plate/profile | First-layer paths, plate/profile identity, observed deposition |
| Lifted corners/warping | Thermal gradients, geometry, adhesion, cooling | When/where lift starts; compare contact area and material guidance |
| Stringing | Moisture, temperature, travel/retraction, oozing | Conditioning history and small controlled travel test |
| Weak bonding/under-extrusion | Flow limit, obstruction, temperature, material, orientation | Actual speed/flow and fracture/deposition evidence |
| Layer shifts | Collision, adhesion loss, motion fault, aggressive dynamics | Shift onset, obstructions and machine errors |
| Missing walls/details | Invalid source, too-small geometry, path generation | Compare source sections with the exact sliced layer |
| Dimensional fit failure | Geometry, compensation, orientation, process bias | Measure the interface and use a representative fit coupon |

Do not prescribe universal temperatures, retraction distances, cleaning solvents,
or strength ratios. Stay within the specific printer, plate, and material maker's
guidance. A repeated failure in history establishes correlation, not its cause.

## Run a Bounded Experiment

Choose one likely cause and one change with a predicted observable outcome. Use a
small representative coupon or safe partial test if it preserves the relevant
failure conditions. Record the baseline, changed factor, expected signal, settings,
and abort criteria. Keep other variables fixed and preserve original profiles.

Inspect source geometry and actual G-code first when the problem is deterministic
at one feature. Do not repeatedly change hardware settings to compensate for a
missing floor or unsupported island. Use
[mesh repair](../mesh-repair-and-retopology/SKILL.md) or
[fit calibration](../fdm-fit-calibration/SKILL.md) when the evidence points there.

After each authorized test, obtain the real observation and compare it with the
prediction. No available physical result means the diagnosis remains provisional.
Stop after three unsuccessful targeted tests or earlier for safety, cost, or missing
evidence; do not spiral into arbitrary profile changes.

## Keep Honest History

`optimizer/job_store.py` stores feedback and generates simple text suggestions;
it is not a trained adaptive controller. Its current insight filtering uses material
without reliably isolating the requested printer, and persistence errors can be
silent. Do not treat its advice as a calibrated fix or its save call as proof that
the record persisted. Keep raw task evidence separately and verify readback if used.

Deliver the observed symptom, ranked hypotheses with supporting/counter-evidence,
tests and results, selected correction if demonstrated, and remaining uncertainty.
Scope the conclusion to the actual machine/material/process. A corrected print
does not establish structural qualification for the part.
