# Lithophane Studio: quality audit and implementation plan

Prepared 2026-09-20 for user review and subsequent implementation with GPT Sol.

**Status: IMPLEMENTATION AUTHORIZED.** This file remains the original audit and target plan. Current implementation evidence and remaining gates are recorded in `docs/LITHOPHANE_STUDIO_IMPLEMENTATION_REPORT.md`.

## 1. Outcome and priorities

Make a beginner's first monochrome photo panel predictable: preserve the photograph, show an honest preview, generate the specified geometry, validate the actual exported files, and make downloads work. Expand presets on top of that foundation.

Quality has separate meanings here:

1. **Image fidelity:** correct orientation, proportions, crop, tone, and readable detail.
2. **Geometry correctness:** dimensions, thickness, topology, mounting features, and component relationships match the specification.
3. **Export fidelity:** the downloaded artifact is the checked artifact; the receiving slicer interprets it correctly.
4. **Print preparation:** actual machine/material/process profiles and a reviewed slice support the intended detail and placement.
5. **Physical optical quality:** a printed sample under the intended lighting looks right.

A successful HTTP request, closed mesh, or attractive render cannot substitute for the other stages. Physical optical quality remains unverified until measured or reviewed on a real print.

Recommended first release: verified single-material flat and curved panels with guided controls. Cylinders, globes, fitted mounts, and color remain gated until their specific tests pass. Preserve experimental access with explicit status if needed; never label it verified by default.

## 2. Audit baseline and corrections to earlier advice

Checkout HEAD: `cc0159999079521d26e299a6729f456e6eb01be3`.

Existing uncommitted changes were present before this audit in:

- `frontend/src/components/LithophaneStudioTab.jsx`
- `frontend/vite.config.js`
- `src/blender_core/lithophane/mesh_engine.py`
- `tests/test_lithophane_mesh.py`

Preserve and review those changes. Do not reset the worktree. Their combined `git diff --binary` SHA-256 at audit time was `669db09853ad872623ea6b35e20bed4064b0aee0afb2ce253e8cf4d9a3f1cb2d`.

Executed baseline:

```sh
./.venv/bin/python -m unittest tests.test_lithophane_optical tests.test_lithophane_mesh tests.test_lithophane_color
```

Result: **17 tests executed, 16 passed, 1 failed**. Failure: `test_calibration_card_generation`, signed volume approximately `-5821.975 mm³`. NumPy `2.5.3`, Trimesh `5.1.0`; SciPy is absent from this venv. Missing SciPy currently changes the convolution implementation.

Three earlier statements need correction:

- The calibration failure is **not an unrelated pre-existing negative-volume failure**. Running the HEAD helper in memory produced positive volume but inconsistent winding. The current shared-helper change produces consistent but inward winding for the calibration card. The existing calibration caller was not updated with the other callers. Both revisions have problems; this regression belongs in the repair scope.
- The portrait artifact is **not a verified 120 × 90 mm photograph-preserving panel**. The source is 1200 × 1600 pixels, aspect 0.75. It is resampled into an 800 × 600 grid, aspect 1.333. With radius 60 mm and angle 120°, the inner arc is 125.664 mm long. Width 120 mm currently controls sampling rather than the actual curved width. The exported overall bounds, including mouse ears, are approximately **123.923 × 43.000 × 90.000 mm**.
- Default deconvolution and thickness dithering have not been established as universally higher quality. The preview also differs mathematically from the generator. Beginner defaults need controlled validation, not unconditional enablement.

Re-read the existing corrected portrait STL, without regenerating it:

`artifacts/litho_ecba2f6a/rev1/lithophane_model.stl`

- 1,920,124 triangles; 96,006,284 bytes.
- Finite vertices, watertight after normal STL vertex welding, consistent winding, zero faces below the diagnostic area threshold of `1e-10 mm²`.
- Positive signed volume: approximately `21,286.058 mm³`.
- SHA-256 recorded earlier: `8a817ffd0ea9a8018d65b626e8e6719b30e5b282130dd30cc571421da5efbd60`.
- These topology results do not validate image proportions, physical illumination, self-intersections, or slicer preparation.

No browser interaction, Blender scene/render execution, slicer import/slice, or physical print was performed in this audit. Findings in those areas below are source inspection or explicitly identified test gaps. Bambu Studio app version `02.08.02.61` and its P1S 0.4 mm machine profile are installed; their presence is not a successful import test.

## 3. Findings that the implementation must address

P0 = blocks trustworthy generation claims; P1 = required for the first dependable release; P2 = gated expansion.

| ID | Priority | Evidence and observed behavior | Consequence |
|---|---|---|---|
| Q01 | P0 | `optical_dsp.py:load_and_resample_image` directly resizes to width/height. No crop policy, aspect lock, EXIF transpose, or ICC normalization. The portrait changes aspect from 0.75 to 1.333. | Faces and proportions distort; phone-image orientation can differ between browser and backend. |
| Q02 | P0 | `LithophaneStudioTab.jsx` computes a linear brightness-to-thickness preview; backend uses inverse Beer–Lambert. At luminance 0.5, gamma 2, bounds 0.8–3 mm, preview thickness is **2.45 mm**, backend **1.707 mm** before optional filters. Corresponding transmissions are **0.0340** and **0.0948**. | Users tune a preview that does not predict the generated thickness. |
| Q03 | P0 | `apply_frame_border` returns identical arrays/meshes for frame, chamfer, rebate, C7, and puck mount choices under identical inputs. Socket dimensions are not used by the generators. | Names promise geometry that does not exist. Fitted-mount presets cannot be trusted. |
| Q04 | P0 | `calibration.py` calls the changed shared face helper without the planar outward-orientation correction. | Calibration-card regression; previous partial test selection hid it. |
| Q05 | P0 | Color job generates every material against the same datum. In a gray fixture, white occupies Y=0–2.4 mm, and C/M/Y each occupy Y=0–0.32 mm. | Bodies overlap instead of forming a valid material stack. This is not solved by filament metadata. |
| Q06 | P0 | White-image color fixture with no frame yields zero-volume C/M/Y shells; each has 312 degenerate boundary faces in the test. Four channels are labeled CMYKW despite no black channel. | Invalid color geometry and misleading naming. Current color tests conceal this under thick borders. |
| Q07 | P0 | `generate_lithophane_job` creates a uniform placeholder image when image input is missing/unrecognized. An isolated 4 mm fixture returned a successful STL and no QA fields. | A blank model can be reported as successful photo generation. |
| Q08 | P0 | UI always displays “Watertight 2-Manifold” on success. REST generation performs no independent QA. Blender audit computes inconsistent edges but omits that condition from its PASS expression. | False assurance even when required checks fail or never ran. |
| Q09 | P1 | Spec validation accepts NaN width/pitch, negative cylinder radius, enormous dimensions, negative gamma, and unknown top-level fields. Validation happens after image processing in the job path. | Errors, expensive allocations, silent parameter loss, and non-reproducible results. |
| Q10 | P1 | Arc radius/angle determine physical width independently from the width field. Cylinder preset samples 150 mm but wraps around circumference 251.327 mm. Globe ignores requested height and spans below Z=0; a fixture requested 90 mm but spanned about 122.329 mm in Z. Arc at 360° fails watertightness after welding. | Dimensions, sampling density, seam handling, and plate position can be wrong. |
| Q11 | P1 | Image rows/columns are `round(length/pitch)` while open surfaces use endpoint-inclusive linspace. Borders use nominal pitch; all non-none mounts force at least one border pixel. | Actual spacing and border width diverge from the UI; zero border is not respected. |
| Q12 | P1 | Fins and ears are concatenated as separate shells. Small tests contain three indexed components. No union, contact verification, or bed-footprint/stability check. | A watertight result need not be a single correctly joined part. Overlap/contact semantics are unverified. |
| Q13 | P1 | Mono luminance uses encoded RGB with “linear” terminology; color uses a different linearization. SciPy convolution uses zero padding, fallback uses reflection. Profiles have no measurement provenance and unknown IDs silently become white PLA. | Output and optical meaning vary with environment and implicit fallbacks. |
| Q14 | P1 | Upright panel thickness is in XY/radial space but dithering quantizes it to Z layer height. A 3 mm endpoint at 0.08 mm becomes 37.5 steps despite “integer multiple” wording. | Potential texture and banding are added without a validated production model. |
| Q15 | P1 | Existing 20 × 20 mesh tests use a 3 mm frame at 0.15 mm pitch: 20 border pixels overwrite the entire grid to 3 mm. Color tests use similarly oversized borders. | Tests often exercise solid plates rather than photo relief or zero-thickness color regions. |
| Q16 | P1 | 3MF exporter writes `Metadata/BambuStudio_Project.json` and a bare `extruder` attribute. Tests only inspect ZIP entries/string names. | Valid ZIP packaging does not prove Bambu settings, material mapping, or slice fidelity. |
| Q17 | P1 | Partial `applyPreset` leaves gamma, material, color, processing, supports, and other previous choices in place. Payload hardcodes border to 3 mm and pitch to 0.15; preset 2.5 mm borders are ignored. Layer height has state but no visible editor; radius is hidden for cylinders/globes. | Identically named presets can produce different outputs depending on earlier edits. |
| Q18 | P1 | Synchronous generation runs inside single-threaded `HTTPServer`; no bounded job worker, progress, cancellation, durable status, or request identity. Inputs remain editable during a pending job. | Long requests can block service; stale results can appear under changed controls. |
| Q19 | P1 | Blender builder recalculates normals after the CLI already exported its STL/3MF. No final evaluated-mesh re-export or saved `.blend` in that workflow; REST bypasses Blender. Render “heatmap” changes the view transform rather than measuring thickness. | Rendered/checked scene may differ from shipped files. Current product-scope requirements are not met. |
| Q20 | P1 | Preset/filament fetch errors are swallowed; token control is in the footer; preview ignores geometry and many processing controls. Fixed 300 × 220 canvas stretches images. | Setup failures and misleading feedback create the knowledge gap the user experienced. |
| Q21 | P1 | Dedicated optical/mesh/color suites are absent from the supported-path CI test list. Browser test only visits the lithophane tab. API test uses missing image plus ignored `pixel_size_mm`. | Existing automation does not exercise an authenticated photo-to-download workflow. |
| Q22 | P2 | Globe has open polar rings fixed at 0.05π and 0.95π, not a complete sphere or a specified lamp socket. Cylinder image edges get a thick vertical border at the wrap seam. | “Moon lamp” and seamless lantern behavior are not implemented as advertised. |

The prior `EPIPE` log proved a proxy write failure, not its original root cause. Do not perpetuate the earlier claim that IPv4 resolution conclusively explained it. Test missing/expired authentication and rejected large bodies through the proxy; early server rejection can close an upload while the proxy is still writing.

## 4. Target design and scope

Use one versioned generation service from both CLI and REST:

`upload → normalize image → resolve spec/preset → preflight → thickness field → geometry → Blender evaluated mesh → QA → exports → reload QA → publish result`

The preview branches from the same normalized image, resolved spec, and thickness field. It must carry the same content identity as its final generation request.

Honor `docs/SCOPE.md`: the supported production path is Blender/MCP with inspectable evaluated geometry. Use the existing NumPy routines as geometry construction helpers. A task-owned Blender scene is the geometry authority for the supported path; export and inspect that final state. Preserve unrelated active scenes, collections, materials, and settings. Serialize shared Blender access.

If Blender is unavailable, allow an explicitly labeled experimental NumPy preview/export path only if its own checks pass. Set the Blender gate to BLOCKED and do not grant supported-production status. Document any deliberate future scope change instead of silently treating the current REST path as compliant.

Do not expand this work into a general CAD backend rewrite or printer-control system.

### 4.1 Versioned contracts

Plan `spec_version=2`, `algorithm_version`, and immutable resolved preset versions. Keep an explicit legacy adapter for old jobs; do not reinterpret old width or gamma fields silently.

Resolved spec should include:

- Source SHA-256, original format/dimensions, normalized-image hash, orientation, ICC handling.
- Crop rectangle, aspect mode (`preserve`, explicit `crop`, or explicit `pad`), background, optional mirror, viewing side, backlight direction.
- Separate image area, border, resulting outer geometry, and attachment footprint dimensions.
- Shape parameters, sampling spacing, printer/nozzle/process selection, optical profile identity/provenance, processing switches, export selection.
- Full preset ID/version and explicit user overrides.
- Resource estimates and relevant material/geometry compatibility constraints.

Resolved result should include job/revision/content identity, completed stages, warnings, validation measurements, gate states, artifact names/MIME/bytes/hashes, exact effective settings, elapsed timings, and available evidence files. Unknown values are unavailable, not zero or PASS.

### 4.2 Dimension contract

Proposed convention for new presets: width and height describe the **visible image area**. Add the frame outside it. The UI always also displays total size and bed footprint.

- Flat: outer size = image width/height + twice the applicable border.
- Arc: define total inner arc length `S = image_width + 2 × border`; `R = S / θ`, with θ in radians. Beginner mode controls image size and bend angle; radius is derived. Expert mode may lock radius instead, updating derived width visibly.
- Display chord `2R sin(θ/2)`, depth `R(1−cos(θ/2))`, thickness envelope, and attachment envelope separately. Those simple formulas describe the inner datum; measure final outer bounds from the mesh.
- Cylinder: diameter determines circumference. Show unwrapped image area and seam policy. Do not retain a competing independent “width” that merely changes sampling.
- Globe: diameter, polar opening, shell thickness, image projection, and base define geometry. Resolve Z placement explicitly. Do not expose an ineffective height control.
- Open sampling: use enough intervals to meet the maximum spacing, then include both endpoints. Closed circumferences wrap without duplicate end columns. Derive frame coverage from physical coordinates, not a second approximate pixel calculation.

Example: a 90 × 120 mm portrait with a 3 mm outside frame has total arc length 96 mm. At 90°, inner radius is approximately 61.115 mm and total height is 126 mm. This example preserves the uploaded portrait's 3:4 image ratio.

## 5. Implementation work packages and fallbacks

Each package should be a reviewable change with its own tests and evidence. Do not bundle all packages into one unreviewed patch.

| Package | Work and primary files | Acceptance condition | Fallback / recovery |
|---|---|---|---|
| P0: establish a truthful baseline | Full lithophane test suite and negative fixtures; `tests/`, CI, UI claims. Reproduce calibration regression; remove unconditional QA/certification labels and expose unsupported options. | All known defects have a failing reproducer or explicitly documented source evidence. UI status comes from executed gates. Calibration passes winding, dimensions, and export checks. | Keep failed features disabled/experimental; retain failing evidence. Do not skip the failed calibration test to declare the suite green. |
| P1: input/spec normalization | `spec.py`, proposed `image_pipeline.py`, `web_api.py`, `scripts/web_ui.py`, CLI adapter. Strict schema, validate before allocation, orientation/ICC/alpha, aspect/crop, dimensions, full resolved preset. | Malformed/missing image and unknown/invalid settings fail with field-level errors; portrait and EXIF fixtures retain intended proportions/orientation. | If crop is unresolved, use preserve-aspect fit and show effective dimensions. Invalid ICC gets an explicit warning and user-visible assumed-sRGB path; never silently replace a failed image with a placeholder. |
| P2: shared tone and preview | `optical_dsp.py`, profiles/calibration, preview API, frontend. Shared deterministic thickness field and forward transmission preview; measured-profile support. | Analytic monotonicity/endpoints pass; preview and generated field agree within specified tolerance; both convolution paths agree at edges. | Disable optional sharpening/deconvolution and quantization, use deterministic continuous monochrome mapping with an uncalibrated label. Never change an explicitly requested algorithm silently. |
| P3: geometry and Blender authority | `mesh_engine.py`, `calibration.py`, `blender_builder.py`, proposed `qa.py`, supported bridge integration. Define outward orientation once; validate thickness, attachments, seams, dimensions. Export final evaluated mesh. | All released shapes/features pass independent geometry and export checks, including real relief fixtures and negative controls. | Keep known-good flat/arc subset. Offer a separate stand or slicer brim when a joined feature cannot pass; user sees the changed option. Preserve the original failed artifact for diagnosis. Blender absence blocks the supported-path gate. |
| P4: bounded job lifecycle | `runtime/web_api.py`, HTTP handlers, shared generation service, job store. Async accepted jobs, bounded worker, progress, cancellation, restart recovery, revision identity, atomic publication. | Long generation does not block health/status; stale/canceled/failed jobs cannot publish as current success; files publish only after gates. | Queue serially with visible progress. On timeout/OOM retain diagnostics and offer an explicit lower-cost preview or smaller size. No automatic quality reduction or partial-success download. |
| P5: verified exports and slicing | `slicer_bambu.py`, artifact manifest, Blender exporter, download routes/proxy, isolated slicer adapter. Standard geometry 3MF first; slicer project only with actual recognized configuration. | Reloaded geometry matches final mesh; both frontend/backend downloads match hashes; supported slicer imports and slices without hidden repairs or discarded settings. | Deliver validated STL or geometry-only 3MF plus setup instructions; mark slicer-project preparation unavailable. Do not call that a configured Bambu project. |
| P6: guided Studio and presets | `LithophaneStudioTab.jsx`, supporting components, `api.js`, proposed versioned preset catalog and generated schema. Guided flow, friendly help, full-state preset application, live resolved dimensions, persistent jobs. | A beginner can upload, choose a preset, inspect crop/3D preview, generate, and download; preset switching is history-independent and jobs stay tied to submitted settings. | Provide numbered steps and backend-rendered previews if WebGL is unavailable. Preserve image/spec through auth recovery. Expose actual catalog/connection failure instead of fake success. |
| P7: expanded shapes and color | Cylinder/globe geometry, actual mounts, `color_engine.py`, material-aware export. Separate release gates per feature. | Specific seam/opening/mating and multi-material tests pass, including actual slicer material interpretation and zero-channel cases. | Release monochrome panels first. Keep each unfinished feature unavailable rather than approximating it under its intended name. |
| P8: physical validation and rollout | Calibration measurements, sliced fixtures, measured-profile records, acceptance gallery, release documentation. | Software results, slice results, and printed optical assessments are independently recorded and linked to artifacts/profiles. | Release as geometry-verified/optically uncalibrated when no physical data exists. Keep calibrated-preset badges unavailable. |

Dependencies: P0 → P1; P2/P3 build on P1 and integrate before production export. P4 can proceed alongside P2/P3 once contracts are agreed. P5 needs P3/P4; P6 needs resolved contracts, accurate previews, and checked downloads. P7 must not delay the first reliable monochrome release. P8 evidence controls claims on every release.

### 5.1 Input and validation details

- Decode bytes by actual format, validate decoded pixel dimensions and file size, and record both original and normalized assets. The current JPEG stored as `source_image.png` should become correctly named/provenanced.
- Use EXIF orientation normalization and explicit crop/fit operations; Pillow provides these primitives in [ImageOps](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html). Normalize ICC profiles where supported through [ImageCms](https://pillow.readthedocs.io/en/stable/reference/ImageCms.html).
- Test color-managed and untagged images, grayscale, transparency, phone rotations, and malformed input. Choose deterministic behavior for animation rather than silently changing frames.
- Reject NaN/Infinity, null numeric values, wrong types, unknown fields, negative dimensions/radius, invalid enum combinations, insufficient image area after frames, and unsupported feature combinations. Versioned migration may recognize specific legacy aliases and report them.
- Validate both optical thickness and structural material rules; do not apply monochrome minimum thickness indiscriminately to thin color layers.
- REST accepts a validated upload reference/bytes, not arbitrary client-supplied filesystem paths. CLI can retain explicit local-path input.
- Return specific 400/401/413/422-style responses consistently as JSON. Test large unauthorized uploads through Vite to preserve the original auth/error reason.

### 5.2 Optical quality details

- Define one color-space and tone contract. Distinguish linear luminance, artistic exposure/contrast, optical model, and display encoding. Do not apply hidden gamma compensation twice.
- Preserve legacy gamma under a legacy algorithm ID; create versioned defaults for the new pipeline. Do not guess that a numerical gamma of 2 is ideal for every photo and spool.
- Use the same thickness field for preview and generation. A lower-resolution interactive preview is allowed if labeled; generation confirmation uses the resolved full-quality field. Show crop preview, geometry preview, backlit estimate, and measured/field-derived thickness map as distinct views.
- For uncalibrated material use a clearly labeled monotonic baseline with 0.8–3.0 mm as a starting range, subject to process checks. Offer a calibration step wedge; do not advertise fixed catalog coefficients as measured for the user's spool.
- Treat deconvolution as an expert opt-in until a documented blur model and tests show benefit. Bound iterations and noise/ringing; compare against unfiltered output. Equalize convolution padding across environments. SciPy explicitly documents zero-padding effects in [fftconvolve](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.fftconvolve.html); the current reflection fallback does not match it.
- Disable thickness dithering by default for upright monochrome panels. Thickness is not the printer's Z axis. If introduced for a particular orientation/process, quantize in the actual manufacturing axis and verify sliced contours and a physical gradient coupon.
- Prefer a monotonic measured transmission lookup curve where Beer–Lambert fits poorly. Capture spool/batch, printer/nozzle, orientation, process, measured thicknesses, lighting/camera conditions, normalized transmission, fit residuals, uncertainty, and valid range. Reject saturated or non-physical calibration data; do not clamp arbitrary raw measurements to [0,1] and call the fit calibrated.
- A plausible shader image may be labeled illustrative. A thickness map must use actual thickness data and units. Do not reuse exposure false color as thickness evidence.

### 5.3 Geometry, sampling, and export details

- Include an asymmetric L/R/text fixture and an explicit viewer direction to resolve possible mirroring on the chosen front/back surface. Check the downloaded artifact under that same view.
- Verify relief polarity at light/dark landmarks, frame dimensions, local wall thickness, and intended optical-path thickness. Radial thickness is not automatically the shortest wall distance on a steep relief.
- Never weld first and discard evidence. Record pre-weld topology, the documented STL welding tolerance, and post-weld checks. Check vertex manifoldness, triangle degeneracy, duplicates, winding, component count, and self-intersections; positive aggregate volume alone cannot exclude an inverted component.
- Model required joins intentionally. For optional ears/fins, either generate a verified union or keep separately identified sacrificial/stand parts with validated slicer behavior. A successful Boolean must still preserve thickness and image detail.
- Protect frame edges, seams, and relief during simplification. High triangle count is not proof of quality. Use feature/error-bounded adaptive sampling only after comparison against a dense reference passes; keep dense generation as an explicit fallback.
- Existing portrait output has about 1.92 million triangles. A 250 × 250 mm grid at 0.15 mm is roughly 11.1 million triangles before extras, about 556 MB as binary STL. Estimate grid, mesh, serialization, and worker memory before allocating; benchmark peak memory to set quotas. Do not silently coarsen export to stay under a limit.
- Stream export data rather than building massive lists of XML strings. Escape names correctly; specify units and transforms; publish files atomically with checksums.
- Validate geometry 3MF against the [3MF Core Specification](https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md), including mesh orientation and material references. Package validity and slicer configuration are separate gates.
- Bambu's source uses paths such as `Metadata/project_settings.config` and `Metadata/model_settings.config`, unlike the current custom metadata file. Build compatibility tests against the supported installed version and [Bambu's importer/exporter](https://github.com/bambulab/BambuStudio/blob/master/src/libslic3r/Format/bbs_3mf.cpp); do not infer compatibility merely by renaming the JSON file.
- Installed P1S profile inherits other settings and specifies a bed-exclusion polygon. Resolve inheritance, nozzle, material, process, plate placement, brim/stand footprint, and purge requirements. A 256 mm nominal bed alone is not a fit check. No print job submission is part of this plan.

### 5.4 Job identity and beginner workflow

Proposed visible flow: **Photo → Crop and size → Shape/preset → Preview → Generate and checks → Download and slice**.

- Put connection/authentication readiness next to generation; provide “Connect” with a token input when required. Never embed a fixed token in source or record it in manifests. Recover from 401 while keeping the photo and settings.
- Presets set a complete immutable configuration. “Custom” is shown after edits; “Reset preset” restores all values, including false/zero values. Changing material must show proposed thickness/process changes before applying them.
- Friendly basic controls: photo fit, image size, bend, frame, material, brightness. Put PSF, iteration count, optical coefficients, sampling, and quantization under Advanced with plain-language explanations.
- Tie requests/results to hashes and revision IDs. A previous result remains accessible but is marked “Previous settings” after an edit. Handle out-of-order preview responses and image decode callbacks. Show real stage progress rather than invented percentages.
- Allow return to a finished job after reload. Distinguish expected download artifacts from original source photos; store job state where both job history and artifact listing can find it. Current job state lives under `rev1/`, whereas general artifact listing looks at the task root.
- Render a lightweight, clearly identified preview mesh in the browser, with final dimensions, front/back indication, and thickness legend. Preserve the final checked high-resolution download separately. A server-rendered view is the fallback for unavailable WebGL.
- Label results by evidence: “Generated,” “Geometry checked,” “Export checked,” “Sliced with profile …,” and “Optically calibrated.” Remove hardcoded “Production Engine,” “60 FPS,” “calibrated,” and universal “AMS Ready” claims where not measured.

## 6. Proposed preset catalog

Add presets as complete, versioned configurations with a description, intended photo aspect, shape, fit mode, full parameter values, supported process/material combinations, thumbnail, quality status, and evidence links. Share the catalog across CLI/backend/frontend rather than duplicating defaults.

Do not create hundreds of combinations. Separate **form/photo presets**, **material calibration**, and **quality level**. A named preset should provide a useful starting point while explicitly showing the resolved settings.

### 6.1 First catalog: 12 photo-panel presets

All dimensions below describe image area in mm; add a 3 mm outside border. These are proposed designs to validate, not prequalified print profiles. Default to monochrome, preserve aspect, continuous thickness, optional processing off, and no unverified modeled attachments. A flat display needs a stand/frame; every print still requires orientation/adhesion preparation.

For mismatched images, preserve proportions and show padding/effective size. “Fill by cropping” must display the crop for confirmation. Never stretch to match a preset.

| Preset ID | Friendly name | Image area | Form | Intended use |
|---|---|---:|---|---|
| `portrait_mini_60x80` | Small portrait | 60 × 80 | Flat | Low-cost image/detail trial; separate support required |
| `portrait_classic_90x120` | Classic portrait | 90 × 120 | Flat | 3:4 portrait, including the user's photo |
| `portrait_large_120x160` | Large portrait | 120 × 160 | Flat | More facial detail; plate/stand checks required |
| `landscape_classic_120x90` | Landscape photo | 120 × 90 | Flat | 4:3 family/group photo |
| `landscape_wide_150x100` | Wide landscape | 150 × 100 | Flat | 3:2 photo |
| `square_100` | Square photo | 100 × 100 | Flat | Square composition |
| `panorama_180x60` | Panorama | 180 × 60 | Flat | 3:1 panoramic composition |
| `arc_portrait_gentle_90x120` | Gentle curved portrait | 90 × 120 | Arc, 60° | Shallow curve; footprint/stability gate |
| `arc_portrait_classic_90x120` | Curved portrait | 90 × 120 | Arc, 90° | Main portrait preset; derive radius from arc width |
| `arc_portrait_deep_90x120` | Deep curved portrait | 90 × 120 | Arc, 120° | Greater wrap; inspect side viewing distortion |
| `arc_landscape_120x90` | Curved landscape | 120 × 90 | Arc, 90° | Desk photo display |
| `arc_square_100` | Curved square | 100 × 100 | Arc, 90° | Square display |

Suggested new-pipeline starting material choice: uncalibrated white PLA, candidate thickness 0.8–3.0 mm. Brightness/tone defaults are versioned and selected after the tone-pipeline tests; do not blindly inherit legacy gamma 2. Mesh spacing 0.15 mm is an initial comparison reference, not a printer resolution guarantee.

Each preset gets independent computational evidence. Physical qualification may cover a documented envelope of equivalent presets, but do not claim every preset physically tested when only one was printed. Larger/taller and more weakly supported variants require their own stability/process evidence.

### 6.2 Three calibration presets

| Preset ID | Purpose | Required gate |
|---|---|---|
| `calibration_step_wedge` | Eight labeled steps for measuring transmission; proposed 0.4–3.2 mm range | Correct outward mesh, measured step sizes, process suitability, measurement instructions; thinner steps are test coupons, not general defaults |
| `calibration_tone_ramp` | Smooth gradient and black/white endpoint patches | Monotonicity, no clipping/false contours, same mapping as production |
| `calibration_detail_chart` | Asymmetric orientation markers, line pairs, curved edges, and small tonal features | Known dimensions and polarity; compare sliced and printed detail at specified sampling |

### 6.3 Five gated expansion presets

| Preset ID | Candidate design | Prerequisite / fallback |
|---|---|---|
| `cylinder_led_d80_h100` | Inner diameter 80 mm, height 100 mm, panoramic wrap | Correct circumference sampling, explicit seam, flat bed ring, LED-base interface; otherwise offer arc panel |
| `globe_led_d120` | Inner diameter 120 mm with a defined bottom opening and base | Projection/poles, socket geometry, bed placement, support strategy; otherwise remain unavailable |
| `photo_stand_insert_custom` | User-dimensioned panel with actual rail rebate | Measured mating hardware and representative fit coupon; no unverified Instax compatibility claim |
| `led_puck_panel_custom` | Panel and housing fitted to a specific measured LED puck | Puck/cable/retention geometry and fit/lighting validation; otherwise panel-only export |
| `cmyw_flat_color_experimental` | Four-material flat color panel | Nonoverlapping cumulative layers, zero-channel handling, registered bodies, calibrated materials, verified slicer mapping; otherwise monochrome |

That is **20 planned presets**: 12 photo panels, 3 calibration tools, and 5 later presets. Gate availability individually. Lamp presets specify LED use; an actual light-source fit/thermal design is separate from merely wrapping an image around a cylinder.

Quality-level controls should be explicit: quick preview, final standard, and final fine. Choose actual spacings from benchmarks and source-image detail, show them to the user, and retain hard error bounds. Never rename a coarse preview “production” because export succeeded.

### 6.4 Preset compatibility and migration

- Keep the four existing IDs readable as legacy presets. Store complete legacy resolutions for historical reproduction.
- Replace the incomplete “Instax rebate” preset in the public beginner catalog until its actual fit exists.
- Migrating `curved_arc_120` must present the old radius/angle and resultant size; do not silently assume its 120 mm width was physical arc length.
- Applying any preset from a heavily modified prior state must yield the same resolved spec as applying it in a fresh session. Test false flags, zero borders, material changes, cylinder-to-flat transitions, and color-to-monochrome transitions.
- Catalog schema, UI controls, and runtime capabilities must agree. Add a capability check so an unavailable mount cannot become selectable just because it exists in an enum.

## 7. Acceptance tests and proposed thresholds

The numerical thresholds below are proposed **software engineering tolerances**, not physical printer accuracy claims. GPT Sol should establish fixtures and measurement methods before implementing; adjustments require recorded reasons, not weaker values merely to make a test pass.

| Area | Positive and negative tests | Pass criterion / evidence |
|---|---|---|
| Input identity | Actual portrait; synthetic portrait/landscape grids; missing/invalid image | Hash retained; failed input yields no successful photo job; no placeholder fallback |
| Orientation/color | EXIF orientations 1–8, ICC and untagged RGB, grayscale and alpha | Expected normalized pixel geometry; declared deterministic color handling |
| Aspect/crop | 3:4 portrait into portrait, square, and wide presets; circles/checkerboards | Preserve mode aspect error ≤0.1%; no unexplained stretch; crop/pad exactly matches confirmed preview |
| Tone | Black/white patches, monotonic ramp, gray patches, high-frequency/noisy fixture | Correct dark-thick polarity and bounds; no nonfinite values; optional filters compared against baseline |
| Preview parity | Same resolved image/spec at canonical resolution; stale requests | Thickness-field agreement ≤`1e-4 mm` for equivalent code paths; display conversion ≤1/255 where applicable; old results cannot replace newer identities |
| Convolution environment | With/without SciPy, edges and constant fields | Same declared boundary semantics; maximum absolute field difference ≤`1e-4` under the chosen normalized domain |
| Dimensions/features | Flat/arc min/default/max and coupled radius-angle cases; frames/mounts | Final export dimensions within `0.05 mm` of resolved CAD targets; physical tests use separately measured allowances |
| Thickness | Grid samples, independent cross-sections/rays, steep relief | Bounds within `0.01 mm` numerical tolerance at defined samples; report coverage and interpolation error; no unsupported global minimum-wall claim |
| Topology | Missing face, reversed component, duplicate faces, empty/NaN mesh, intersecting supports | Zero unintended boundaries, nonmanifold edges/vertices, inconsistent edges, degenerates, duplicates, and self-intersections; correct components and positive per-solid volume |
| Winding regression | Calibration wedge and every direct caller of shared helper | Every intended solid outward-oriented; original failing calibration test now passes without skipping |
| Seam/poles | 360° arc rejection, periodic cylinder seam, globe caps/openings | No duplicate closed-seam columns or cracks; actual openings match dimensions and are bounded by closed material surfaces |
| Multi-material | White/black/primary-color patches, zero channels, gradients | No unintended volume overlaps/gaps, no zero-volume shells, combined thickness within spec; material slots verified by slicer |
| Export round trip | STL and 3MF re-import; XML schema and units; final Blender mesh | Hash-bound exported dimensions/topology agree; no implicit normal repair required to pass; material/part identity retained |
| Downloads | Vite dev and backend-served production build; missing file | Correct MIME/name/bytes/hash; missing artifact is 404 JSON rather than SPA HTML |
| Auth/error flow | Missing/stale token and oversize upload through Vite | Actionable original error, no fabricated output, retained photo/spec, no token in logs/artifacts |
| Preset determinism | Apply each released preset fresh and after arbitrary edits | Identical fully resolved spec; changes correspond to visible controls |
| Job reliability | Rapid edits, double-submit, canceled worker, restart, stalled export | Stable job identities, bounded concurrency, no stale publication, atomic artifacts and diagnosable failures |
| Resource limits | Maximum supported size/fine sampling, large decoded images | Preflight catches excess allocations; measured worker peak/time below declared deployment limits; no silent quality change |
| Browser workflow | Guided photo upload → crop → preview → generate → download | Screenshot/visible result plus matching request/spec/job/file evidence; no claim based solely on canvas existence |
| Slicer | Installed target version, resolved profiles, final files, first/middle/last layer inspection | Intended size, placement, solid relief, thin details, brim/base behavior and materials survive slicing; no unacknowledged auto-repairs |
| Physical optics | Printed wedge, gradient, detail chart, representative portrait | Record actual thickness/illumination and compare appearance/transmission to reference; establish repeatability before calibrated badges |

For thickness, sampling, and self-intersection checks, document computational limits and coverage. If an essential validator is unavailable, the gate is BLOCKED, not PASS. A blanket percentage “quality score” should not replace these assertions.

## 8. Detailed fallback policy

1. **Input fails:** keep the original upload and give the exact issue; request another format/image where necessary. Do not manufacture a uniform replacement.
2. **Source too small:** show effective image samples per mm; offer smaller physical image area or a labeled interpolation preview. Do not invent missing photo detail.
3. **Tone processing worsens the fixture:** preserve both outputs; return to continuous monotonic mapping with filters off and report the switch. Explicit final requests require confirmation of changed settings.
4. **Calibration data absent/poor:** use an uncalibrated optical estimate, expose confidence/provenance, and offer a valid calibration coupon. Do not reuse a different spool ID silently.
5. **Geometry fails:** keep diagnostics, identify the failing feature, and propose a specific supported alternative. No automatic replacement of a rebate with a plain border or a globe with another shape.
6. **Attachment union fails:** use a separately validated stand or a slicer-controlled brim; account for new part/footprint and disclose the change. Do not call intersecting closed shells a verified union.
7. **Blender/bridge unavailable:** retain image/spec/previews and set the supported-path gate to BLOCKED. An optional experimental export remains visibly separate from the production status.
8. **Slicer project configuration fails:** retain checked geometry, provide STL/geometry 3MF and manual profile setup instructions. Toolpath/filament mapping gates remain unverified.
9. **Worker exceeds resources:** cancel cleanly and preserve input/job state. Offer explicit coarser preview, bounded adaptive sampling, or smaller output; final resolution changes are visible and recorded.
10. **Browser preview fails:** offer server-rendered front/back/side and thickness views from the same job. Downloads and job history remain available.
11. **Network/token fails:** recover without clearing the photo, invalidate expired credentials clearly, and retry against the same intended spec with idempotency handling.
12. **A later feature regresses the baseline:** disable its capability/preset version and keep the last validated monochrome path. Revert only the identified task-owned change; preserve the user's existing changes and old artifacts.

Never automatically send files to a printer, upload private photos to a cloud service, or overwrite historical jobs as part of recovery.

## 9. Verification sequence for GPT Sol

1. Read this plan and inspect the current worktree; resolve changes since the audit before relying on line numbers or findings. Preserve user edits.
2. Reproduce the 17-test baseline plus the focused probes below. Record the exit code from the test command itself; do not mask it behind a subsequent successful shell command.
3. Add meaningful negative fixtures and repair the shared-helper/calibration contract first. Run the **entire** lithophane suite after shared geometry edits, including calibration, not a passing subset.
4. Implement normalization, resolved-spec validation, and dimensions; freeze their contract before updating presets.
5. Unify optical/preview behavior and validate the real portrait's aspect. Use synthetic fixtures for committed tests; keep the private portrait local.
6. Integrate evaluated Blender QA and final exports, then download/slicer checks. Record any mutation done by Blender normal repair before export; a repaired scene cannot certify a pre-repair file.
7. Introduce bounded jobs and the guided UI, then ship the 12 panel presets only as their tests pass. Add calibration presets once wedge/measurement flow is correct.
8. Add each later shape, mount, or color mode behind its own gate. Preserve a working monochrome release throughout.
9. Add dedicated suites and an authenticated real-photo-fixture browser flow to CI. Distinguish unavailable Blender/browser/slicer infrastructure from failed geometry; a skipped required integration test cannot satisfy release acceptance.
10. Supply final code diff, exact tests/results, artifact manifest and hashes, representative screenshots, slicer evidence where executed, remaining gate limitations, and rollback instructions. Do not use “production ready” as shorthand for unit tests passing.

Focused baseline probes to reproduce:

- Compare current calibration with `git show HEAD:src/blender_core/lithophane/mesh_engine.py` loaded in an isolated Python process. Preserve the filesystem; do not checkout the baseline over edits.
- Build a 40 × 40 varying grid at 0.5 mm spacing; compare each mount's vertices/faces against `frame_border`. Current supported enum choices listed in Q03 match exactly.
- Build a 40 × 40 white RGB color fixture with frame/ears/fins disabled. Current C/M/Y shells have zero volume and degenerate faces.
- Generate midgray color layers and inspect their Y/radial intervals; current C/M/Y volumes overlap white and one another.
- Apply the current 3 mm frame to the tests' 20 × 20 grid at 0.15 mm pitch; the entire relief becomes 3 mm.
- Validate invalid numeric cases without allocating geometry; current validation accepts the cases in Q09.
- In a temporary directory, call the job function with missing image and a tiny valid spec; current code returns a successful blank model.
- Compare current preview and backend formulas at luminance 0.5 using the settings in Q02.
- Import the existing portrait STL with normal STL welding, check finite coordinates/topology, and compare physical dimensions and image aspect separately.

Run integration and physical tests only when their prerequisites are present. For this plan, their absence is an explicit evidence gap, not proof of a defect or success.

## 10. Definition of completion

The first reliable release is complete when a novice can use the guided flow to generate a photograph-preserving monochrome flat/arc panel, all released presets resolve deterministically, the actual downloads pass their geometry/export gates, and the slicer workflow is demonstrated with the declared profiles. It must also be clear which optical results remain uncalibrated.

The expanded quality program is complete when the gated preset families, real fitted features, material mapping, and physical calibration each satisfy their own criteria. Publishing more preset names or adding detail to a preview does not complete those requirements.

Suggested handoff instruction:

> Review `docs/LITHOPHANE_STUDIO_QUALITY_PLAN.md` against the current worktree. Once I authorize implementation, implement the reviewed packages in dependency order, prioritizing Q01–Q09 and the full calibration regression. Preserve existing edits and historical artifacts. Use evidence-backed gate states, fully resolved versioned presets, and explicit fallbacks. Keep experimental color/mount/globe features gated until their own tests pass. Report what is implemented, independently verified, physically untested, and still blocked.
