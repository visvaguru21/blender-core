---
name: lithophane-generation
description: >-
  Use for image-to-lithophane models, backlit photo panels, curved lamps, and
  multi-material translucent relief. Verify image mapping, closed geometry,
  stability, and slicer behavior; do not claim optical calibration or certification
  from fixed shader values or untested material profiles.
---

# Image-to-Lithophane Generation Workflow

Follow repository-root `AGENTS.md` and inspect `docs/SCOPE.md` when present. Use Blender as the geometry authority within this workflow; verify the actual generator and supported parameters before promising a result.

## Specify Image, Form, and Process

1. Inspect image dimensions, aspect ratio, dynamic range, orientation, and crop intent.
2. Establish physical size, viewing/backlight direction, material, nozzle/process, requested outputs, and illumination/mounting constraints.
3. Select a supported form: `flat`, `curved_arc`, `cylinder`, or `globe`. Verify actual seam, pole, bottom-opening, and socket behavior.
4. Identify support footprint and stability from geometry and print orientation. A height/width threshold or arc angle alone does not establish stability.
5. Inspect actual filament profiles, including candidate IDs `bambu_pla_basic_white` and `bambu_petg_translucent`. Treat optical coefficients as empirical only when measurement provenance exists.
6. Establish thickness bounds from material, backlight, geometry, and process evidence. The original 0.72–3.00 mm range is a candidate starting range, not a universal requirement.
7. Confirm mounting geometry. Existing options `frame_border`, `chamfer`, and `dual_rail_rebate` need measured dimensions and verified mating compatibility.
8. Confirm actual material/channel count and extruder mapping. CMYKW denotes five named channels; do not silently label four shells as a complete CMYKW implementation.

## Image-to-Thickness Mapping

Inspect `scripts/generate_lithophane.py` and supported arguments. Do not claim deconvolution, dithering, color separation, or geometry modes merely because this guide describes them.

- Handle source color space and alpha deliberately.
- Verify dark/light thickness polarity with a simple grayscale fixture.
- Use transmission mapping only within a stated model:

$$
T=e^{-\mu t}
$$

- Identify coefficient source, assumptions, clipping, thickness limits, and numerical handling near zero transmission.
- Treat Beer–Lambert mapping as an approximation for scattering printed polymers, not complete optical prediction.
- Apply Richardson–Lucy deconvolution only with a justified PSF and bounded iterations; inspect ringing and noise amplification.
- Do not assume an optical gamma near 2.0 is universally correct.
- Match any quantization/dithering to the actual thickness-production axis. A vertical panel's thickness is not automatically quantized by Z layer height.

## Geometry and Print Preparation

Build a closed printable solid around the relief, with finite coordinates, intended components, consistent winding, and nondegenerate faces. A physical socket opening still needs properly closed material surfaces.

Check local thickness, relief detail, borders, seams, mount features, and export scale independently. Use buttresses, bases, mouse ears, or brims only when justified and authorized; disclose additions that affect appearance or mounting.

For multi-material output, verify channel/body identities, registration, intended contact, absence of unintended gaps/overlaps, and actual slicer interpretation.

## Optical Evidence

Use a task-owned collection; reuse `COLLECTION_LITHOPHANE` only if it is already task-owned.

Create requested relief, backlit, and thickness/exposure diagnostic views. Candidate filenames are `evidence_relief.png`, `evidence_backlit.png`, and `evidence_heatmap.png`.

Label shader/backlight results as illustrative unless calibrated against measured material, thickness, illumination, and exposure. Fixed SSS radii, anisotropy, or a 6500 K light do not establish calibration. A heatmap is not a thickness measurement unless it is generated from verified thickness data.

## Output and Gates

Return source image provenance, crop/mapping settings, profile provenance, thickness range, editable project, requested STL/3MF, hashes, geometry checks, stability rationale, and preview limitations.

Verify target-slicer import, profiles, orientation, material mapping, and real paths before claiming print preparation. Solid infill and brim widths are process candidates, not universal guarantees. Never label a project “certified Bambu/OrcaSlicer 3MF.”

For lamps, require suitable illumination and thermal safety guidance; do not infer that a plastic shade is safe around an open flame.

### Examples

- Input: “Turn this portrait into a backlit curved panel.”
  Output: Aspect-preserving mapping, verified thickness polarity/scale, supported curve geometry, illustrative backlight view.
- Input: “Make a four-color CMYKW lamp.”
  Output: Explicit channel-count clarification or labeled proposed mapping before generating bodies; no claimed five-channel result from four shells.
