# Reusable Philips JoyVision lithophane workflow

The optional `philips_joyvision_27_32_v1` profile generates one fused photo panel,
connecting base, and collar for the Philips JoyVision 0.5 W LED night lamp used
in the original fit project. Each new photograph requires printing a new complete
assembly. The adapter is off by default; ordinary flat and curved panels retain
their existing generation path.

## Supported first profile

- Image area: 90 × 120 mm; 120° curved arc.
- External frame: 3 mm wide and 3 mm thick; total panel height 126 mm.
- Sampling: 0.25 mm standard or 0.35 mm draft.
- Relief: existing monochrome thickness/tone processing, maximum thickness 3 mm.
- Fixed collar: 27 mm lower opening, 32 mm upper opening, 3 mm height,
  26.2 mm outer radius, 5 mm legs and 1.2 mm entry lead-ins.
- Units: millimetres, Z up. The collar remains centered at Y = 38 mm.

These limits prevent accidental scaling of the fitted interface. Other panel
sizes, bend angles, lamps and detachable inserts need a separate adapter profile
and validation. The new base joins the bottom frame; it must not cover photo pixels
or close the lamp opening. The image reads normally from the outer relief side.

## Studio

1. Upload the new PNG, JPEG or WEBP photograph.
2. Choose **Philips JoyVision lamp panel**, or enable the Philips adapter option.
3. Choose preserve/crop, tone and thickness settings. The compatible panel
   dimensions are fixed while the adapter is enabled.
4. Generate the model. The job runs Blender assembly and geometry checks.
5. Download the STL or geometry 3MF and the resolved settings JSON. Keep the
   job's adapter audit alongside the export when reusing the settings.

Choose an ordinary preset or disable the adapter to return to ordinary panels.
Never scale the completed lamp assembly in a slicer: that also scales the collar.

## CLI

```sh
.venv/bin/python scripts/generate_lithophane.py \
  --image /absolute/path/photo.png --shape curved_arc \
  --width 90 --height 120 --arc-angle 120 --pitch 0.25 \
  --mount frame_border --lamp-adapter philips_joyvision_27_32_v1 \
  --blender --outdir artifacts/my-lamp-panel
```

API clients pass the same profile as `spec.lamp_adapter_id` to the existing
`/api/lithophane/generate` endpoint. Python clients use
`generate_lithophane_job(image_bytes, spec, repo_root, run_blender=True)`.
Incompatible settings fail before generation. A mesh-only call must not return a
bare panel when an adapter was requested.

## Provenance and trade-offs

The collar reproduces the selected 27/32 mm coupon in the original
`philips-lamp-lithophane-base` project. Its older `params.json` and generator use
an obsolete 24 mm collar and are not the fit baseline. The reusable implementation
does not load or modify that project's Blender scene or photographs.

The base consumes extra filament and adds assembly time. Fixing the first panel
envelope limits customization but keeps the lamp interface predictable. A fused
piece cannot swap photographs without reprinting. Preserve/crop remains explicit
because photos with other aspect ratios need padding or cropping.

Geometry audits check topology, the protected collar interface and the photo.
They do not establish physical strength, retention, heat tolerance, lighting
uniformity or print quality. The prior collar fit is historical physical evidence;
the newly generated full assembly still needs a physical check on the same lamp.
Use only the specified LED lamp, inspect the slice, and print a representative
assembly before producing repeated copies. Generated 3MF files contain geometry,
not a certified or automatically sliced printer job.
