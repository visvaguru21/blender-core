# Lithophane production gap audit

Updated 2026-10-01. This ledger applies the supplied production implementation
plan to the existing `blender-core` lithophane path. A software pass is not a
physical-print qualification. The current repository scope still treats the
dashboard and lithophane path as development tooling; this audit does not
promote it to a released product.

The implementation batch has now passed its lithophane-focused software checks.
Statuses below describe the evidence available and do not imply physical
qualification.

## Current implementation

- Python/NumPy/Pillow compute normalized image and optical thickness;
  `mesh_engine.py` creates supported flat or arc meshes, with separately labeled
  experimental forms. The React/Vite dashboard submits authenticated local
  child-process jobs. No browser worker or native macOS package exists.
- Inputs: PNG, JPEG, WebP, at most 24 MiB compressed and 40 megapixels decoded.
  EXIF orientation, ICC-to-sRGB when Pillow can convert, alpha-on-white, preserve
  or center crop, quarter-turn rotation, horizontal mirror, and linear-light
  Rec.709 luminance are implemented.
- Outputs: binary STL and geometry-only 3MF, task `state.json`, source and
  normalized image, and optional headless Blender scene/evidence. The 3MF is not
  a configured slicer project. The job records source/settings hashes and QA.
- Image dimensions, thickness, pitch, and feature combinations are bounded by
  `LithophaneSpec`. Its resource estimate covers the regular panel mesh and STL
  size, before a fitted adapter or working-memory overhead.
- Generic filament optical parameters are labeled uncalibrated. A step-wedge
  generator and simple extinction fit exist; no measured spool/backlight profile
  is supplied here.

## Gap ledger

Statuses use `verified`, `partial`, `missing`, `unknown`, or `not-applicable`.
Evidence is scoped to what was actually checked.

| ID | Status | Evidence / remaining gate |
|---|---|---|
| A01 | verified | Black/white endpoints and monotonic ramp in `test_lithophane_optical.py`. Physical print remains A10/A11. |
| A02 | partial | EXIF, alpha, ICC, crop/preserve, rotation, mirror, and reversible tone controls exist. Cross-runtime parity and a full color-profile corpus remain. |
| A03 | partial | Numeric flat-panel bounds and STL round trip pass tests. A measured print/coupon remains unavailable. |
| A04 | partial | In-memory and reloaded STL topology checks pass. Robust self-intersection and target-slicer repair behavior are unavailable. |
| A05 | partial | Mapping endpoint/range assertions and spec bounds pass. Thin-region print strength remains unmeasured. |
| A06 | partial | Backlight, grayscale, thickness, and neutral relief shading views come from the final normalized image/thickness field. Browser estimates before generation still need parity tests; relief shading is not a full 3D render. |
| A07 | partial | Bounded child-process jobs, stage polling, cancel, watchdog heartbeat, and restart recovery are implemented. Repeated-edit, sleep/wake, crash-recovery, and responsiveness tests remain. |
| A08 | partial | Core processing is local; task files require a token, loopback host is enforced, and remote font requests were removed. Offline journey/network inspection remain. |
| A09 | partial | Exact regular-grid triangle/STL estimate, 4-million-point admission gate, and approximate fitted source pixels/mm warning exist. Measured memory limits and printer-specific resolution guidance remain. |
| A10 | partial | 12-patch transmission coupon, measurement form, monotone LUT mapping, and tone coupon are implemented. No physical readings or verified profile are available. |
| A11 | partial | User-initiated installed-slicer handoff and a local Bambu Studio CLI adapter with full profiles and auditable output are implemented. Bambu Studio 02.08.02.61 `--info` loaded both generated formats as one manifold part with matching extents. Slices completed with compatible P1S machine + 0.20 mm process profiles and both the installed Generic PLA and Bambu PLA Basic filament profiles. The embedded G-code reports 270 layers. That stock process uses 20% sparse infill, so the solid cross-section gate remains blocked; local 100% infill variants were rejected by slicer profile validation. |
| A12 | partial | Bounded ZIP project save/open, source/normalized hashes, material snapshot, local draft recovery, and delete action are implemented. Interruption/migration tests remain. |
| A13 | partial | Numeric controls and error messages exist. Keyboard, screen-reader, zoom, and failure-state audit remains. |
| A14 | not-applicable | No native macOS package is shipped by this path. |
| A15 | partial | Curved arc has prior software tests. Circular flat mesh and opt-in cylinder/globe exports are now implemented experimentally; new geometry, seam, slicer, and physical validation remain. |
| A16 | partial | Sequential bounded batch, adaptive shared-line sampling, a separate slotted stand, a timestamped/exportable low-voltage lightbox checklist, and independently discoverable five-channel color diagnostics are implemented. Stand fit/temperature, adaptive optical comparison, and printable multi-material color remain gated. |

## Verification run — 2026-10-01

- Lithophane-focused Python and API tests: **86 passed, 1 skipped**. This
  includes project archive integrity, calibration mapping, job lifecycle,
  geometry, color diagnostics, adaptive sampling, stand, and security/API
  checks. One skipped item is the existing browser end-to-end test.
- Two headless Blender integration tests initially crashed inside the sandbox
  with the host Blender/USD cache-line assertion. Both passed when rerun outside
  the sandbox; this is an execution-environment limitation.
- Frontend Node tests: **23 passed**. Vite production build completed.
- Python syntax compilation completed for the lithophane package, worker, and
  web UI entry point.
- A fresh gradient fixture completed the actual monochrome job with Blender
  disabled. Generated STL and geometry-only 3MF both passed topology checks;
  expected dimensions were 38 × 3 × 54 mm, with a watertight single component
  and no degenerate faces. The 3MF audit confirmed millimeter units and one build
  item. Robust self-intersection and profile/toolpath slicing gates remain blocked.
- Bambu Studio 02.08.02.61 CLI `--info` independently loaded both generated
  exports in an isolated temporary data directory. It reported one manifold
  part for each and matching 30 × 3 × 38 mm extents. This is a slicer parser /
  geometry import check only; no printer profile was applied and no toolpaths
  were generated.
- A profile-driven Bambu Studio slice completed using its installed P1S 0.4 mm
  machine profile, 0.20 mm process profile listed as compatible with P1S, and
  both P1S Bambu PLA Basic and Generic PLA filament profiles. Both resulting
  3MF files contain
  `Metadata/plate_1.gcode`; each reports 270 layers and preserves the model's
  54 mm Z extent. The process settings record 20% sparse infill and two wall
  loops, so these toolpaths do not establish a solid image-bearing section.
  Four isolated 100% infill profile variants were rejected by Bambu Studio's
  profile validation; no 100% infill result is claimed. The successful
  profile-specific audits are in
  `artifacts/playwright_screenshots/bambu-cli-p1s-validation-matched/slicer_audit.json`
  and `artifacts/playwright_screenshots/bambu-cli-p1s-generic-pla/slicer_audit.json`.
- Playwright Chromium 153.0.8010.12 ran the complete dashboard E2E and an
  expanded Lithophane Studio journey: upload synthetic image, generate a local
  job, assert task identity and visible topology/STL gates, download both
  exports, reload the STL and confirm watertightness, then delete the test job.
  Evidence screenshot and downloaded test exports are in
  `artifacts/playwright_screenshots/`.
- Bambu Studio is installed, but no matching user-supplied machine/process/
  filament profile set was available for this task. Profile-driven slicing and
  toolpath inspection are not claimed.
- No physical print, transmission measurement, stand-fit, temperature, or
  illumination test was performed.

## Next release gates

1. Resolve a Bambu-compatible solid-fill profile for the intended machine, then
   inspect the generated section and solid image layers in the slicer GUI. The
   P1S CLI candidate already confirms format import, scale, and G-code creation,
   but uses sparse infill and is not ready to print as a lithophane.
2. Print the existing wedge and representative image with recorded material,
   printer, settings, and diffuser; measure transmission with fixed exposure.
3. Run the combined asynchronous cancel/recovery, offline, accessibility, and
   save/open/re-export journeys before claiming the plan's minimum product.
4. Keep native packaging and advanced shapes gated until their own device,
   slicer, geometry, and physical checks pass.
