# Geometry Principles Reference

This teaches the AI how to construct clean CAD geometry in Blender.

## Primitive Selection
- Start with the simplest primitive that bounds the shape (Cube for boxes, Cylinder for pegs/holes).

## Topology & Modifiers
- **Subdivision:** Use sparingly on mechanical parts; prefer bevels for edge rounding.
- **Booleans:** Keep operands simple. Apply scale before boolean operations.
- **Bevels:** Use angle-based limits or vertex groups to avoid beveling unintended geometry.
- **Arrays & Mirrors:** Use for any repeating feature (holes, teeth, ribs) to maintain parametric control.

## Constructive Solid Geometry (CSG)
- Build complex shapes by unioning positive blocks and differencing negative volumes.
- Keep cutter objects organized and hidden from rendering.

## Text and Extrusion
- Convert curves to meshes before final boolean operations to prevent topology errors.
- Ensure sufficient depth (1-2mm) for text readability.
