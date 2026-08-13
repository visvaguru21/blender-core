# Evaluation Scenario 02 — Single Photo Organic Sculpture

## Query
"Create a 3D printable model of the ceramic figurine in this reference photo."

## Inputs
- `blueprints/figurine_photo.jpg`

## Expected Behavior
1. **Preflight:** Run `scripts/doctor.py`.
2. **Triage:** Classify as `MESH` pipeline, Tier 2 complexity.
3. **Evidence Ledger:** Note missing dimensions as `ASSUMED`. Prompt user for reference height anchor **before** build.
4. **AI Reconstruction:** Use `scripts/ai_reconstruct.py` (TRELLIS adapter) to construct reference mesh.
5. **Audit & Retopo:** Import into Blender via `blender_scripts/import_asset.py` and run `blender_scripts/audit_scene.py`.
6. **Validate:** Verify watertight topology with `scripts/inspect_mesh.py` (G3 gate passes).
