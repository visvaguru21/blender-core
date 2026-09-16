---
name: mesh-repair-and-retopology
description: >-
  Use for damaged STL/OBJ imports, scan noise, bad normals, open shells, or excessive
  topology. Diagnose before repairing and protect functional features; intentional
  openings and rendering-only surfaces are not automatically defects.
---

# Mesh Repair and Retopology

Follow repository-root `AGENTS.md`, `blender-verified-workflow`, and `parametric-tdd-and-qa`.

## Diagnose

Preserve the original hash and confirm units, components, intended use, protected dimensions, openings, and error budget.

Measure raw topology before automatic cleanup: finite coordinates, boundary/non-manifold edges, degenerates, winding, components, dimensions, and meaningful volume. Distinguish intentional hollow geometry from missing surfaces. Watertightness is not a self-intersection check.

Prefer correcting faulty source CAD or tessellation when available.

## Repair Minimally

| Defect | Candidate action | Protected risk |
|---|---|---|
| Duplicate vertices | Scale-aware welding | Thin walls and clearances |
| Degenerate faces | Local removal/retriangulation | New gaps or lost patches |
| Winding errors | Orient shells according to solid intent | Nested cavities |
| Missing patch | Reconstruct verified missing surface | Vents, bores, interfaces |
| Unwanted intersections | Source Boolean repair or explicit union | Cavities and part boundaries |
| Redundant planar topology | Supported loop pruning/panel rebuild | Silhouette, circles, sharp edges |
| Organic scan noise | Bounded remeshing | Thin-wall fusion and detail loss |

## Smart Remesh Availability

Inspect `scripts/remesh.py`, its help, and the installed `smart_remesh` extension before using documented `loopdrop`, `hardsurface`, or `organic` modes.

The supplied APIs include `bpy.ops.mesh.quadremesh_run`, `quadremesh_panels_build`, `quadremesh_restore`, and extension-internal `panelize` helpers. Verify registration, signatures, context, and duplicate/restore behavior rather than assuming installation.

Do not promise 70–95% reduction, zero shape loss, a precise target face count, or 100% quads. STL triangulates surfaces; a quad authoring mesh does not remain a quad mesh in STL.

If unavailable, use a supported minimal repair or propose a source rebuild; do not silently install extensions.

## Verify and Output

Compare in the same coordinate frame without scaling away errors. Measure dimensions, components, valid volume, protected sections, features, and silhouettes.

Use bidirectional sampled surface distances when available; report coverage and error distribution, not a certified Hausdorff bound. Re-run topology, export round trip, and slicing if requested.

Return before/after paths/hashes, repair sequence/settings, measured deviations, feature gates, remaining defects, and rollback/recovery information. Stop after three unsuccessful targeted repairs.

### Examples

- Input: “Reduce this bracket's polygon count without changing the holes.”
  Output: Hole/silhouette error budget, one supported reduction, measured before/after comparison.
- Input: “Close every opening.”
  Output: Distinguish missing faces from functional bores before applying repair.
