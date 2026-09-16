---
name: fdm-fit-calibration
description: >-
  Use for too-tight or too-loose printed interfaces and calibration of holes, pins,
  lids, snaps, or mating allowances. Design representative coupons and interpret
  actual measurements; do not invent physical results or universal clearances.
---

# FDM Fit Calibration

Follow repository-root `AGENTS.md`.

## Workflow

1. Identify actual hardware/mating dimensions, process, orientation, material, temperature, intended motion/retention, and measurement tools.
2. Separate CAD dimensions, slicer compensation, and printed observations.
3. State diametral, radial, or centered per-side gap convention.
4. Choose a compact range around the hypothesis, with increments distinguishable by the measurement method.
5. Reproduce interface orientation, engagement length, wall/ligament, lead-in, layer height, and influential nearby geometry.
6. Add sample IDs/reference dimensions without contaminating fit surfaces.
7. Validate geometry and actual slice paths.
8. Obtain authorization before physical printing; request real measurements after consistent cooling/conditioning.
9. Record repeats, tool resolution, sample IDs, dimensional variation, behavior, damage, and environment. Keep subjective fit observations separate from measured force/dimensions.
10. Propose local compensation only within comparable conditions:

$$
\text{new CAD dimension}=\text{old CAD dimension}+\text{target dimension}-\text{measured dimension}
$$

Verify the correction with another coupon. Account for axis bias, ovality, uncertainty, and both CAD and slicer compensation. Use justified tolerance stacks; fit alone does not qualify snaps, bearings, or structural joints.

## Output

Return coupon artifacts/settings/hashes, raw measurements and provenance, proposed or verified allowance, convention, repeatability, applicability limits, and next validation step.

Without measurements, label the output a proposed experiment. Revalidate after relevant material, nozzle, orientation, or process changes.

### Examples

- Input: “The pin fits vertically printed holes but jams in horizontal ones.”
  Output: Orientation-specific coupons and scoped results, not a universal offset.
- Input: “I haven't printed the coupon yet.”
  Output: Measurement plan with empty/unavailable result fields; no calibrated-fit claim.
