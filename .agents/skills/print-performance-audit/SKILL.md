---
name: print-performance-audit
description: >-
  Use to verify print preparation, slicer estimates, filament/cost budgets, flow
  assumptions, or optimization comparisons. Confirm the actual job and profiles;
  not physical time measurement or permission to send a print.
---

# Print Performance Audit

Follow repository-root `AGENTS.md`.

## Preflight and Slice

1. Record input path/hash/revision, units, components, transforms, placement, machine/nozzle, filament, process, supports/brim, and modifiers.
2. Discover slicer binary/version and inspect help. On macOS, the supplied candidate is `/Applications/BambuStudio.app/Contents/MacOS/BambuStudio`.
3. Resolve actual profile inheritance and compatibility.
4. Inspect bridges for simulated fallback, substituted geometry, ignored settings, omitted profiles, zero metrics, or unintended scaling. Specifically review the supplied warning about `--scale 0.8` in `src/blender_core/slicer/bambu_ai_slicer.py`.
5. Slice to fresh task output with explicit destinations, timeout, complete command, return code, and logs.
6. Require successful execution and fresh nonempty toolpaths belonging to the intended geometry.
7. Parse confirmed output fields; preserve raw names/units and normalize only documented conversions.
8. Inspect layers/warnings for missing details, unsupported islands, accessibility, first-layer problems, and modifier effects.

## Interpret

Label software results `SLICER_ESTIMATE`; missing metrics are unavailable. Simulated or heuristic output cannot satisfy a real-slicing gate.

Compare jobs under controlled conditions except the declared experimental variable. Report absolute and percentage deltas, including regressions and uncertainty about coverage.

If cost is requested:

$$
\text{estimated cost}=\frac{\text{mass in grams}}{1000}\times\text{price per kilogram}
$$

Obtain price/currency or label assumptions. State support/purge coverage.

Approximate requested volumetric flow:

$$
\text{flow in mm}^{3}\!/\text{s}=\text{line width}\times\text{layer height}\times\text{speed}
$$

Compare with relevant calibrated limits. Requested speed is not achieved speed.

## Output

Return artifact identity, slicer/version, profiles/settings, raw evidence, time/mass/layers/cost when available, estimate type, budgets, warnings, comparisons, and unresolved gates.

If execution fails, distinguish demonstrated requirement failures from unavailable slicing evidence. Never substitute a heuristic success. Do not send files to a printer unless explicitly authorized.

### Examples

- Input: “Will this stay under my filament budget?”
  Output: Exact-job slice mass with units, budget status, and purge/support coverage.
- Input: “The bridge returned SIMULATED.”
  Output: Real-slicing gate `BLOCKED`; no fabricated toolpath or savings claim.
