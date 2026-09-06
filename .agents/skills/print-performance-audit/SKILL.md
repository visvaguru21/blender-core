---
name: print-performance-audit
description: Use when auditing Bambu P1S print preparation, slicer time, filament, flow limits, or optimization budgets; verifies job identity, applied profiles, real slicing evidence, and comparable estimates without fabricating physical measurements.
---

# Print Performance Audit

Follow `../../AGENTS.md`. Measure the right job before optimizing. A successful
process, available JSON file, or plausible number alone does not prove this model
was sliced using the requested settings.

## Preflight and Job Identity

Record the actual input path/hash/revision, units, part count, orientation and
placement, printer/nozzle, filament, process profile, layer height, support/brim,
and modifier settings. Verify the profile inheritance is resolved and applicable
to the installed Bambu Studio version. Probe the binary's `--help` before choosing
flags; CLI options and metric schemas vary. Do not copy an unverified command.

Default macOS binary candidate:
`/Applications/BambuStudio.app/Contents/MacOS/BambuStudio`.
The profile candidate is in `../../AGENTS.md`. Use discovered paths on other
systems. Do not start a physical print or send files to a printer unless asked.

## Trust Boundaries in This Checkout

- `optimizer/slicer_bridge.py` may return `SIMULATED` heuristic telemetry after
  failure. The web slicing routes can substitute a box instead of the uploaded
  mesh, and settings/rotation are not reliably applied. These are not job evidence.
- `src/blender_core/slicer/bambu_ai_slicer.py` includes `--scale 0.8`. Do not use
  that legacy path for dimensionally faithful output without correcting and testing it.
- Other bridges can omit a machine profile, ignore failures, or report zero metrics.
  Inspect the executed command and raw files, not just the bridge return object.
- A mesh-containing 3MF is not necessarily a printer-configured Bambu project.
  Verify the slicer recognizes profiles, components, placement, and modifiers.

## Run and Verify

1. Slice to a fresh task revision directory with explicit absolute paths and a
   bounded timeout. Capture command, return code, stdout/stderr, tool version,
   input hash, and resolved profile identities.
2. Require successful exit plus fresh nonempty G-code/slice artifacts. Verify the
   toolpath belongs to the intended part and its dimensions/placement are correct.
3. Parse the actual installed-version output schema. Preserve source field names
   and units; normalize time to seconds, mass to grams, and length to metres.
   Missing values are unavailable, not zero. An empty print is not a fast success.
4. Inspect warnings and layer previews for missing thin walls, unsupported islands,
   absent features, support accessibility, bad first layer, and modifier effects.
   The slicer may not emit a reliable warning for every geometric problem.
5. Check all requested budgets against valid metrics. If slicing fails, report
   `BLOCKED` and the diagnostic; do not substitute heuristic success.

## Interpretation and Comparison

Label software predictions `SLICER_ESTIMATE`; label manual/model-based predictions
`HEURISTIC_ESTIMATE`; reserve `PHYSICAL_MEASUREMENT` for actual print observations.
Do not call slicer output exact print time or measured spool consumption.

For comparisons hold printer, nozzle, filament, process, geometry, placement, and
support policy fixed except the declared experimental variable. If orientation
changes, record it and the resulting support tradeoff. Report absolute and
percentage deltas, including regressions; never compare cached jobs of unknown identity.

Material cost estimate: `mass_g / 1000 * price_per_kg`. Get spool price/currency
from the user or label the assumption. Density is material/profile-specific.
Report purge/support mass coverage and exclusions where known.

Requested volumetric flow is approximately `line_width * layer_height * speed`
in mm^3/s. Compare to calibrated material/hotend limits, not a universal printer
ceiling. Requested speed is not achieved speed; acceleration, cooling, minimum
layer time, travel, and flow limits can dominate. Do not weaken functional walls
or supports merely to reduce estimates.

## Report

Provide artifact hash/path, slicer/version, profile identities, actual settings,
evidence paths, estimate type, time/mass/layers/cost with units, budget status,
warnings, comparison deltas, and unresolved checks. Distinguish "sliced with
reviewed settings" from "physically tested" and from structural qualification.
