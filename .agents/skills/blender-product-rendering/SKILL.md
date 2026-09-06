---
name: blender-product-rendering
description: Use when creating Blender product renders, material studies, turntables, or presentation images; develops composition and lighting through low-cost previews while preserving model geometry and reproducible color settings.
---

# Blender Product Rendering

Follow [operating rules](../../AGENTS.md) and
[verified Blender workflow](../blender-verified-workflow/SKILL.md). This is an
art-direction workflow, not a replacement for neutral QA views or mesh validation.
The bundled workbench view helper is not a photorealistic rendering pipeline.

## Establish the Visual Brief

Inspect the actual model, references, brand/style constraints, target aspect ratio,
output resolution/format, intended background, and required views. Identify the
feature the image must communicate: silhouette, material, surface detail, interface,
or assembly. Reuse the existing visual language when one is provided.

Confirm whether materials are illustrative or intended to depict a specific
physical finish. Do not imply a rendered texture or color is present in a single-
material STL. Use only assets with verified rights; get approval before uploading
private models or references to external services.

## Separate Presentation from Engineering

Work on a unique presentation scene or copy. Protect source geometry, units,
modifiers, and manufacturing exports. Styling bevels, displacement, exploded views,
or hidden parts must not silently replace the verified engineering model. Label
cutaways and illustrative assemblies, and retain the original placement.

Create task-owned cameras, lights, materials, and staging. Check shared datablocks
before modifying them. Avoid overwriting source materials or global render settings
in the user's live scene without approval and a checkpoint.

## Iterate from Structure to Detail

1. Compose with a neutral clay material first. Choose a deliberate camera angle,
   focal length/projection, negative space, and framing at the final aspect ratio.
   Avoid perspective distortion when dimensional understanding matters.
2. Establish key illumination, readable fill, and controlled edge separation.
   Tune light size/direction using actual scene scale. Inspect highlights and
   contact shadows before adding more lights or increasing samples.
3. Develop material response using the installed shader API. Set color textures
   and non-color data maps appropriately; verify normal-map convention, UV/texture
   scale, roughness, and metallic intent. Do not infer physical calibration from
   a pleasing shader alone.
4. Use low-resolution previews with a fixed camera and seed where supported.
   Change one major factor at a time. Resolve composition, exposure, and material
   readability before costly resolution/sample increases.
5. Choose a supported render engine/device after probing availability. Record
   color management/view transform, exposure, output encoding, sampling, denoising,
   and alpha settings. More samples cannot fix a bad camera or missing texture.

## Final Checks

Inspect the rendered image at final size for clipping, blown highlights, hidden
features, excessive blur, denoising loss, texture seams, shadow artifacts, missing
dependencies, and transparent-edge halos. Confirm the file can be reopened and
matches the requested resolution/format. File existence alone is insufficient.

For a turntable, test a few representative frames before a full sequence. Check
frame range/FPS, pivot, full-rotation framing, output paths, temporal noise, and
whether lighting should remain world-fixed. Preserve a recoverable frame sequence
when appropriate and verify playback after encoding. Discover encoder availability;
do not assume the repository provides one.

## Deliver

Provide final images/animation, editable presentation scene, dependency/license
record, render settings, and reproduction command. Distinguish beauty renders
from [reference fidelity checks](../blueprint-to-3d-model/SKILL.md). Rendering-only
tasks do not need a printer/slicer gate unless manufacturing is also requested.
