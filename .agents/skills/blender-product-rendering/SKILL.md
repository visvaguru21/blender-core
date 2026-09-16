---
name: blender-product-rendering
description: >-
  Use for Blender product images, lighting/material studies, presentation scenes,
  and turntables, including “make this look like a studio photo.” Not engineering
  validation or proof that a rendered material exists in the manufactured part.
---

# Blender Product Rendering

Follow repository-root `AGENTS.md` and `blender-verified-workflow`.

## Workflow

1. Inspect the actual model and references. Establish aspect ratio, resolution, format, background, required views, and the feature to communicate.
2. Separate illustrative materials from claimed physical finishes. Verify asset rights and seek approval before external uploads.
3. Use a task-owned presentation scene or collection within the approved project. Do not create another `.blend` automatically.
4. Preserve engineering geometry, modifiers, units, source materials, and verified exports. Label cutaways, displacement, exploded placement, or illustrative changes.
5. Compose in neutral clay at final aspect ratio. Establish camera, framing, light direction, contact shadows, and exposure before detail.
6. Use installed shader APIs; check color/data texture handling, UV scale, normals, roughness, and metallic intent.
7. Iterate with low-cost previews, changing one major factor at a time.
8. Probe available render engines/devices. Record color management, exposure, encoding, sampling, denoising, and alpha settings.
9. Inspect reopened final images for clipping, blur, missing textures, seams, denoising loss, and transparent-edge artifacts.
10. For turntables, test representative frames, pivot, full-rotation framing, frame range/FPS, temporal noise, and encoder availability before a full run.

## Output

Return requested images/animation, editable presentation state, render settings, dependencies/licenses, reproduction steps, and limitations. Identify beauty renders separately from neutral QA evidence.

If rendering/encoding is unavailable, report the affected output `BLOCKED`; do not substitute file existence or a viewport screenshot for the requested final render.

### Examples

- Input: “Make a premium-looking render of this enclosure.”
  Output: Presentation-only changes, verified final image, unchanged engineering export.
- Input: “Show a turntable with every side visible.”
  Output: Representative-frame framing checks before the full sequence and verified playback afterward.
