---
name: lithophane-generation
description: Use when generating, optimizing, and verifying image-to-lithophane 3D models, translucent photo lamps, curved backlit panels, or multi-material CMYKW lithophanes; enforces optical Beer-Lambert correction, G3 watertightness, print stability, and physical evidence rendering.
---

# Image-to-Lithophane Generation Workflow

Follow `../../AGENTS.md` and `../../../docs/SCOPE.md`. Blender is the geometry authority.
Translucent thermoplastic prints are turbid scattering media; models must be optically
compensated, mechanically stabilized, and independently verified before slicing.

## 1. Discover and Specify

1. Inspect source image dimensions, aspect ratio, and dynamic range.
2. Determine geometry form factor:
   - **Planar (`flat`)**: Flat plate for frames or lightboxes. Check aspect ratio: if
     height / width > 1.2, require rear anti-wobble buttress fins.
   - **Curved Arc (`curved_arc`)**: Self-standing cylindrical arc. Enforce minimum
     arc angle $\theta \ge 60^\circ$ for center-of-gravity balance.
   - **360° Cylinder (`cylinder`)**: Seamless lantern / tea-light lampshade.
   - **Globe (`globe`)**: Spherical moon lamp with bottom socket.
3. Select filament profile:
   - Match profile ID (e.g. `bambu_pla_basic_white`, `bambu_petg_translucent`) to obtain
     empirical extinction coefficient $\mu$, IOR, and recommended thickness bounds.
4. Establish thickness bounds:
   - Minimum thickness $t_{\min} \ge 0.72\,\text{mm}$ (avoids thin blowout).
   - Maximum thickness $t_{\max} \le 3.00\,\text{mm}$ (avoids unilluminated shadow black).
5. Select mounting interface:
   - `frame_border`: 3.0mm solid perimeter rim.
   - `chamfer`: 45° beveled perimeter edge.
   - `dual_rail_rebate`: 1.5mm x 2.0mm tongue compatible with photo stands.

## 2. Optical DSP Pre-Processing

Execute optical pipeline using `scripts/generate_lithophane.py`:
- **Turbid Deconvolution**: Apply Richardson-Lucy PSF deconvolution to counteract
  filament forward scattering blur.
- **Beer-Lambert Mapping**: Apply nonlinear extinction $T = e^{-\mu t}$ and optical
  gamma power law ($\gamma \approx 2.0$) to linearize backlight exposure.
- **Layer Error Diffusion**: Apply Floyd-Steinberg dithering against discrete layer
  heights ($h_L \in \{0.08\,\text{mm}, 0.12\,\text{mm}\}$) to prevent contour banding.

## 3. Geometric Synthesis & Print Stabilization

Generate strictly 2-manifold solid mesh:
- Vectorized quad/triangle topology ensuring zero non-manifold edges, zero boundary edges,
  and outward-pointing consistent normal vectors.
- Anti-wobble rear triangular buttress fins ($\le 15^\circ$ taper) on tall flat models.
- Sacrificial $0.2\,\text{mm} \times 20\,\text{mm}$ mouse-ear brim pads at bed contact points.
- For 4-color prints, execute subtractive CMYKW decomposition producing 4 registered
  non-overlapping shells.

## 4. Blender Optical Validation & Evidence Rig

Run Blender-first inspection:
- Create isolated collection `COLLECTION_LITHOPHANE`.
- Apply physically calibrated Random Walk SSS material (`Principled BSDF v2`) with
  subsurface radius `(0.85, 0.70, 0.55)` and forward anisotropy `0.75`.
- Set up dual-mode lighting rig:
  - Surface relief camera with 45° grazing key light.
  - Backlit camera in enclosed dark chamber with calibrated 6500K LED panel.
- Render triple evidence:
  - `evidence_relief.png`: Surface texture, engraving depth, and border geometry.
  - `evidence_backlit.png`: Optical transmitted image simulation.
  - `evidence_heatmap.png`: AgX false-color exposure distribution.
- Execute evaluated geometry audit:
  - Zero non-manifold edges.
  - Zero boundary edges.
  - Zero degenerate faces.
  - Positive signed volume.

## 5. Manufacturing Packaging & Handoff

- Export watertight binary STL (IEEE 754 float32).
- Export certified Bambu Lab / OrcaSlicer 3MF:
  - Standing vertical orientation aligned with bed axis.
  - 100% rectilinear infill (solid plastic).
  - 8mm - 12mm outer brim.
  - AMS extruder slot mapping for CMYKW multi-volume bodies.
- Record SHA-256 hashes and parameters in task manifest.
