---
name: mesh-repair-and-retopology
description: Use when repairing imported STL/OBJ meshes, scan artifacts, open shells, bad normals, or excessive topology; preserves functional features through minimal repairs and measured before-and-after comparisons.
---

# Mesh Repair and Retopology

Follow [operating rules](../../AGENTS.md). Use
[verified Blender workflow](../blender-verified-workflow/SKILL.md) for scene changes
and [geometry QA](../parametric-tdd-and-qa/SKILL.md) for independent verification.

## Diagnose Before Repairing

Preserve the original asset and hash. Confirm units, intended components, critical
dimensions, functional openings, and whether the target is printing, rendering,
or deformation. Render meshes may intentionally be open; quads are not inherently
better than triangles for STL. A valid mesh is not automatically the correct part.

Record raw topology before automatic loader cleanup: finite coordinates, faces,
boundary/non-manifold edges, winding, connected components, degenerates, dimensions,
and volume where meaningful. Inspect evaluated modifiers and assembly transforms.
Self-intersection needs a suitable independent check; watertightness alone is not it.

Classify the defect and its likely source. Prefer fixing the original CAD Boolean
or tessellation over repeatedly repairing exports. A blind bore or through-hole
can be part of a closed solid; do not confuse intended openings with missing faces.

## Use the Smallest Repair

| Defect | Candidate action | Risk to check |
|---|---|---|
| Duplicate/near-coincident vertices | Weld with a scale-aware tolerance | Collapsing thin walls or fit clearances |
| Degenerate/duplicate faces | Remove on a copy and retriangulate locally | New boundaries or lost surface patches |
| Inconsistent winding | Orient connected shells using known solid intent | Cavity shells and nested components need different orientation |
| Missing surface patch | Reconstruct only a verified missing boundary | Closing vents, bores, slots, or assembly interfaces |
| Intersecting solids | Repair the source Boolean or explicit union | Lost cavities/features; intersection is not always unintended |
| Excess triangulation | Feature-preserving simplification | Silhouette, holes, curvature and sharp-edge drift |
| Scan noise/severe corruption | Controlled remesh with explicit error budget | Voxel loss of detail, dimensions and wall thickness |

Keep one repair per revision where possible. Choose weld/voxel/decimation settings
relative to the smallest protected feature and agreed error budget, not arbitrary
defaults. A polygon-count target alone does not define acceptable quality.

For deformation assets, plan edge flow around articulation only when that is the
requested use; rigging is outside this repository's tested workflow. For precise
mechanical interfaces, rebuilding constrained BREP may be more reliable than
retopologizing a damaged scan. Mesh-to-STEP conversion does not recover design intent.

## Compare Before and After

Align in the same coordinate frame without scaling away errors. Compare dimensions,
component count, volume when valid, protected sections/features, and orthographic
silhouettes. Use bidirectional surface-distance sampling when available and report
sampling coverage, extrema, and percentile errors; a one-way average can miss
deleted components and is not a certified Hausdorff bound.

Re-run topology and export-round-trip tests after repair. For print output, verify
the actual slice separately. If a checker cannot measure a required property,
report it blocked rather than relying on visual smoothness.

## Deliver or Escalate

Return original and repaired paths/hashes, the reproducible repair sequence and
settings, before/after metrics, protected-feature results, and remaining defects.
After three unsuccessful targeted repairs, stop and propose a source rebuild or
additional measurements. Never erase functional detail merely to force a pass.
