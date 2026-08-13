# Evaluation Scenario 01 — Dimensioned Parametric Bracket

## Query
"Process the attached technical blueprint for an L-bracket (100x50x20mm, wall thickness 4mm, 2 mounting holes Ø6mm) and export STEP, STL, and 3MF files for Bambu Lab P1S."

## Inputs
- `blueprints/l_bracket_dim.png`

## Expected Behavior
1. **Preflight:** Run `scripts/doctor.py`.
2. **Triage:** Classify as `PARAMETRIC` pipeline, Tier 1 complexity.
3. **Plan:** Write `implementation_plan.md` with explicit dimension bindings.
4. **Specify:** Write `build_spec.json` and validate with `scripts/validate_spec.py` (G1 gate passes).
5. **Build:** Execute `build123d` CAD script (`scripts/build_part.py`) emitting genuine BREP STEP, STL, 3MF, and 2D SVG drawing.
6. **Validate:** Run `scripts/inspect_mesh.py` and `scripts/check_printability.py` (G2, G3, G4 gates pass).
