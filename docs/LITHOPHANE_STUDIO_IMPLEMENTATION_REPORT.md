# Lithophane Studio quality implementation report

Updated 2026-09-20. This report records the implementation authorized after the review in `LITHOPHANE_STUDIO_QUALITY_PLAN.md`.

## Implemented release boundary

The released Studio path is monochrome `flat` and `curved_arc` photo panels. Cylinder, globe, fitted mounts, modeled fins/ears, and CMYW remain visible as gated roadmap capabilities rather than silently approximated output.

Implemented:

- Strict `spec_version=2` parsing: unknown settings, non-finite values, invalid combinations, unsupported mounts, and excessive grids fail before image processing.
- Required real image input with actual PNG/JPEG/WEBP validation, decoded-size limits, correct source extension, SHA-256 provenance, EXIF transpose, alpha-on-white composition, best-effort ICC-to-sRGB conversion, and endpoint-inclusive sampling.
- Explicit aspect handling: preserve with padding or center crop. Stretching is unavailable in the v2 Studio.
- Linear-light Rec. 709 luminance and one Beer–Lambert thickness mapping for generation and the browser estimate. Deconvolution and thickness quantization default off and are labeled experimental.
- External panel frames. A frame no longer overwrites the photograph's relief pixels.
- Arc radius derived from total arc width and angle, eliminating the competing width/radius controls in beginner mode.
- Calibration-card winding regression fixed and asserted.
- Independent array QA and published-STL reload QA: finite data, face indices, degenerates, edge incidence, winding, component count, per-component signed volume, and dimensions.
- Web generations run through a task-owned headless Blender scene, audit evaluated geometry, save `lithophane_checked.blend`, export the evaluated arrays, then reload and hash the STL.
- Root and revision state manifests, normalized-image evidence, artifact sizes/hashes, and explicit PASS/BLOCKED gates.
- Threaded local web server so status/catalog requests are not inherently serialized behind generation.
- Shared CLI/REST generation service. CLI defaults and available options now match the quality-gated release.
- 12 complete selectable photo presets, 3 calibration entries, 5 gated advanced entries, and 4 read-only legacy IDs.
- Generic Lithophane White PLA is the default material profile with 0.8–3.0 mm starter bounds and an explicit uncalibrated-spool warning.
- Guided React workflow with deterministic whole-preset application, photo-fit choice, visible total dimensions/derived radius, advanced settings, token recovery, stale-response protection, and evidence-backed result badges.

## Verification evidence

### Automated checks

```text
23 lithophane optical/mesh/color/quality tests: PASS
Headless Blender integration test: PASS (outside sandbox)
Python compilation: PASS
Vite production build: PASS
git diff --check: PASS
```

The Python environment does not currently contain `pytest`, so pytest-only dashboard suites were not executed. Equivalent HTTP boundary behavior relevant to Lithophane Studio was exercised directly below; this does not replace the unavailable full pytest run.

### HTTP and Blender end-to-end fixture

Request path: Vite `127.0.0.1:5173` → authenticated proxy → backend `127.0.0.1:8080` → headless Blender → published artifacts.

Task: `litho_d52afbb0`

- Catalog: 24 total entries; 12 selectable photo presets.
- Missing token: JSON `401 Authentication required`.
- Specification, image normalization, topology/dimensions, evaluated Blender export, and STL reload: PASS.
- STL download: HTTP 200, `model/stl`, 35,084 bytes.
- STL SHA-256: `dbfeae4bccd0bc1e08f8f175af6f988674290afa9144b96c8640ece12da7bba1`.
- Checked Blend SHA-256: `7159049e2dbea98585ca9d73c6fe29cfeaaec763b5653599f5e96c5f50acd96e`.
- Blender audit: 352 vertices, 700 faces, zero boundary/non-manifold/inconsistent edges, zero degenerates, positive signed volume, 10 × 2.178 × 15 mm bounds.

The fixture is deliberately small and synthetic; it proves pipeline identity and checks, not photographic or physical print quality.

## Remaining gates

- Robust self-intersection validation: BLOCKED; no configured validator with adequate coverage.
- Target-slicer import and layer inspection: BLOCKED. The 3MF is labeled geometry-only and is not presented as a configured Bambu project.
- Physical optical calibration: BLOCKED pending printed/measured wedge data for a specific spool, process, lamp, and viewing setup.
- Browser screenshot automation: BLOCKED because no controllable browser was available in this session. The frontend compiled and the proxy/API path passed, but no screenshot is claimed.
- Tone-ramp/detail calibration generators, cylinders, globes, fitted mounts, and CMYW: still gated by their feature-specific acceptance tests.
- Durable asynchronous worker queue, cancellation, and restart recovery remain future work. The server is threaded and the frontend guards stale responses, but generation is still one synchronous request per job.

The service must continue to display the blocked gates. A watertight mesh or successful HTTP response does not promote the slicer, calibration, or physical gates.

## Reproduction

```sh
./.venv/bin/python -m unittest \
  tests.test_lithophane_optical \
  tests.test_lithophane_mesh \
  tests.test_lithophane_color \
  tests.test_lithophane_quality -v

./.venv/bin/python -m unittest tests.test_lithophane_blender -v

cd frontend && npm run build
```

Run the services:

```sh
./.venv/bin/python scripts/web_ui.py --host 127.0.0.1 --port 8080
cd frontend && npm run dev -- --host 127.0.0.1
```

The backend prints a session token. Save that token in Studio's Backend connection panel before generation.
