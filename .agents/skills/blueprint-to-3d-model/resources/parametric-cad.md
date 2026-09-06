# Parametric CAD Authoring

Use build123d for actual BREP solids when STEP or mechanical interfaces are
required. Inspect the installed API/version before relying on export or projection
recipes; the current toolkit does not make all backends feature-equivalent.

Blueprint `BuildSpec.dimensions` is an array, not a dictionary:

```python
dims = {item["name"]: item["value"] for item in spec["dimensions"]}
outer_width = dims["outer_width"]
wall = dims["wall_thickness"]
assert outer_width > 2 * wall > 0
```

Validate duplicate names, required dimensions, units, and dependent parameter
ranges before use. Bind dimensions to named parameters. Represent actual design
intent: a bin needs a floor-preserving cavity subtraction, a thread needs thread
geometry, and a hole needs its specified diameter, location, depth, and opening.

Build primary solids and interfaces before fillets and decorative features. Check
sections and remaining ligament thickness after each significant subtraction.
Test min/default/max parameter sets and invalid coupled cases. Keep tolerances
for tessellation separate from functional dimensions and print clearance.

Export STEP from the BREP, mesh it to STL with deliberate tessellation tolerance,
and reload both in appropriate consumers. Compare dimensions, component count,
and required features. A geometry 3MF from `Mesher` is not proof of manifoldness or
a configured Bambu print project. Check the result independently.

For drawings, use the installed build123d projection API, explicit front/top/right
views, and correct scale. Compare dimensioned projections against the spec;
`compare_drawing.py` currently cannot establish this just by finding an SVG.

Avoid the generic `build_part.py` fallback for nontrivial specifications: it only
creates basic primitives and does not fulfill arbitrary feature lists. Author a
trusted task script or use an inspected catalog template. The source script,
parameters, actual exports, and validation evidence together form the deliverable.
