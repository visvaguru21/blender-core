# Blender Operations Reference

This document maps CAD concepts to specific deterministic Blender workflows.

## Create Primitive
- **Purpose:** Base building blocks.
- **Inputs:** Dimensions, location.
- **Outputs:** Base mesh.

## Boolean (Modifier)
- **Purpose:** Add/subtract/intersect meshes.
- **Inputs:** Target object, Cutter object, Operation type.
- **Limitations:** Fails if geometry is non-manifold or normals are flipped.

## Bevel (Modifier)
- **Purpose:** Create fillets and chamfers non-destructively.
- **Inputs:** Width, Segments, Limit Method (Angle or Weight).
- **Typical Use:** Rounding sharp edges to improve ergonomics and strength.

## Solidify (Modifier)
- **Purpose:** Give thickness to flat surfaces.
- **Inputs:** Thickness, Offset.
- **Typical Use:** Creating enclosures from single-plane faces.

## Array (Modifier)
- **Purpose:** Duplicate geometry linearly or radially.
- **Inputs:** Count, Relative/Constant Offset.
- **Typical Use:** Generating grills, gear teeth, or repeating mounting holes.
