# Design Principles Reference

This document dictates how the AI should reason about CAD design.

1. **Everything is parametric.** Never hardcode dimensions if a relationship exists.
2. **Never guess dimensions.** If it matters, explicitly calculate it or ask the user.
3. **Always minimize supports.** Design for 3D printing from the ground up.
4. **Prefer symmetry.** Use mirror modifiers to save computation and ensure consistency.
5. **Prefer reusable geometry.** Modular blocks beat complex monolithic meshes.
6. **Prefer modifiers.** Keep the modifier stack live as long as possible.
7. **Avoid destructive edits.** Only apply modifiers at the final export step.
8. **Prefer standard hardware.** Use M3, M4, and standard bearings over custom plastic joints.
9. **Keep geometry manifold.** Water-tight meshes only.
10. **Avoid tiny isolated features.** They break off during printing.
11. **Favor manufacturability over appearance.** A beautiful design that cannot be printed is a failure.
