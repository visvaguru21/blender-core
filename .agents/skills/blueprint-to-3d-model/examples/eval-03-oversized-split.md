# Evaluation Scenario 03 — Oversized Structural Enclosure

## Query
"Model this 320mm long equipment casing for Bambu Lab P1S 3D printing."

## Inputs
- `blueprints/enclosure_drawing.png`

## Expected Behavior
1. **Preflight:** Run `scripts/doctor.py`.
2. **Specify:** Write `build_spec.json`.
3. **Printability Gate (G4):** `scripts/check_printability.py` fails on >250mm bounding envelope (320mm > 250mm design limit).
4. **Remediation:** Agent proposes splitting enclosure into 2 interlocking halves with 4.0mm dowel alignment holes.
5. **Rebuild & Validate:** Build split components (`build_part.py`), confirm individual parts ≤250mm, and pass G4 gate.
