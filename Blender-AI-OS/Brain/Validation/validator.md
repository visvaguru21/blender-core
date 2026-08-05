# Validation Rules

The Validator acts as the QA engineer. It performs these checks before export:

1. **Dimensions Check:** Do the bounding box dimensions match the specification?
2. **Manifold Check:** Are there any non-manifold edges? (Reject if yes).
3. **Overhang Check:** Highlight faces >45deg. Are supports enabled in spec?
4. **Normals Check:** Recalculate all normals outside.
5. **Floating Geometry Check:** Ensure there is only one continuous mesh shell.
6. **Wall Thickness Check:** Flag any regions thinner than 0.8mm.
7. **Boolean Check:** Verify no failed boolean intersections occurred.
