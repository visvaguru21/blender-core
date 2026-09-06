---
name: fdm-fit-calibration
description: Use when calibrating printed holes, pins, sliding lids, snap interfaces, or mating-part tolerances; designs compact fit coupons and converts measured results into scoped dimensional compensation rather than universal clearance rules.
---

# FDM Fit Calibration

Follow [operating rules](../../AGENTS.md). This is a physical experiment workflow;
the repository does not automatically print, measure coupons, or learn calibrated
clearances. Never populate measurement fields with invented values.

## Define the Interface

Identify hardware or mating-part measurements, material/batch, printer/nozzle,
orientation, intended motion/retention, temperature, and measurement tools. Separate
nominal CAD dimensions, slicer compensation, and observed printed dimensions.

State the clearance convention explicitly:

- Diametral gap: `bore_diameter - pin_diameter`.
- Radial gap: half the diametral gap.
- Per-side rectangular gap: `(opening_width - insert_width) / 2` for centered parts.

Positive clearance is not interference. For press fits, snap latches, threads, or
bearings, material behavior and geometry matter beyond one scalar gap. Use
hardware specifications and expert review when failure could cause harm.

## Design a Small Discriminating Coupon

1. Choose a modest range around the current hypothesis with clearly labeled
   increments larger than the measurement uncertainty. Do not print an enormous
   matrix before establishing the likely range.
2. Reproduce the functional orientation, wall/ligament, engagement length, lead-in,
   layer height, and nearby geometry that influence the real fit. A vertical hole
   coupon does not calibrate a horizontal bore automatically.
3. Include a reference dimension and a sample identifier outside the fit surface.
   Keep labels, brims, and elephant-foot effects from corrupting the interface.
4. Validate coupon geometry with [geometry QA](../parametric-tdd-and-qa/SKILL.md),
   then inspect its actual sliced paths using
   [print audit](../print-performance-audit/SKILL.md).
5. Request physical printing/measurement only with the user's authorization.
   Record settings and artifact hashes so results refer to the actual coupon.

Keep printer, filament conditioning, process, orientation, and measurement method
fixed during a comparison. Use manufacturer-approved handling and wait for parts
to cool/equilibrate consistently before measurement.

## Measure and Interpret

Record multiple measurements/repeats where feasible, sample ID, tool resolution,
insertion/retention behavior, damage, and environmental conditions. Separate a
subjective "slides freely" observation from dimensional or force measurement.

For a first-order local correction, `new_CAD = old_CAD + target - measured` can be
a hypothesis for a comparable feature under unchanged settings. Verify it with
another coupon; it is not a universal shrinkage law. Consider ovality, axis bias,
surface roughness, and measurement uncertainty before applying compensation.

Do not stack CAD clearance and slicer hole/XY compensation without accounting for
both. Use worst-case tolerance stacks for assemblies unless a justified statistical
model and sufficient independent data support another method. Define how contact,
wear, creep, and repeated operation will be evaluated where relevant.

## Deliver a Scoped Calibration Record

Provide coupon source/artifacts, parameters, settings/profile hashes, raw user
measurements, selected allowance, convention, repeatability, and applicability
limits. Revalidate after changes to material, nozzle, orientation, or process.
Handoff verified allowances to [CAD specification](../cad-spec-driven-design/SKILL.md).
Until physical measurements exist, label the result a proposed experiment, not
a calibrated fit or a guaranteed working mechanism.
