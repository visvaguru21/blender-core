# Quality Gates Specification & Remediation Matrix

This document defines the 6 quality gates (G1–G6), exact numeric thresholds, verification scripts, remediation actions, and escalation policies.

---

## 1. Gate Specification & Threshold Matrix

| Gate | Metric | Threshold | Validator Script | Remediation Action | Escalation Criteria |
|---|---|---|---|---|---|
| **G1 Spec Conformance** | `build_spec.json` Schema Errors | **0 errors** | `scripts/validate_spec.py` | Fix invalid spec fields named in log. | 1 retry fail |
| **G1 Spec Conformance** | Unapproved `ASSUMED` dimensions | **0** | `scripts/validate_spec.py` | Surface unapproved assumptions to user. | Immediate |
| **G2 Dimensional** | Bounding box delta vs spec | **≤ ±0.50 mm** | `scripts/inspect_mesh.py` | Re-check variable dimension bindings. | 3 retries |
| **G2 Dimensional** | Wall thickness | **≥ 1.20 mm** (floor 0.86 mm) | `scripts/check_printability.py` | Thicken wall parameter in build script. | 3 retries |
| **G2 Dimensional** | Minimum feature size | **≥ 0.80 mm** | `scripts/check_printability.py` | Enlarge or thicken feature geometry. | 3 retries |
| **G3 Topological** | Non-manifold edges | **0** | `scripts/inspect_mesh.py` | Merge vertices by distance; re-orient normals. | 3 retries |
| **G3 Topological** | Boundary (open) loops | **0** (for print) | `scripts/inspect_mesh.py` | Cap open planar holes; fix boolean cut. | 3 retries |
| **G3 Topological** | Self-intersections | **0** | `scripts/inspect_mesh.py` | Offset intersecting shells; re-run union. | 3 retries |
| **G3 Topological** | Degenerate faces (0 area) | **0** | `scripts/inspect_mesh.py` | Clean degenerate geometry; dissolve zero-length edges. | 3 retries |
| **G3 Topological** | Watertightness | **`true`** | `scripts/inspect_mesh.py` | Repair mesh topology in `trimesh`. | 3 retries |
| **G4 Printability** | Build Envelope (X×Y×Z) | **≤ 250×250×250 mm** | `scripts/check_printability.py` | Propose split along joint plane. | Immediate consultation |
| **G4 Printability** | Overhang angle from vertical | **≤ 45°** (unsupported) | `scripts/check_printability.py` | Add 45° chamfers or configure support structures. | 3 retries |
| **G4 Printability** | Bed contact area | **≥ 100 mm²** | `scripts/check_printability.py` | Add brim/raft or re-orient part. | 3 retries |
| **G5 Drawing Fidelity** | Generated SVG vs Spec dims | **≤ ±0.20 mm** | `scripts/compare_drawing.py` | Correct parameter drift in CAD script. | 3 retries |
| **G6 Visual Match** | Render vs Silhouette IoU | **≥ 0.90** | `scripts/compare_silhouette.py` | Adjust shape parameters to fit reference image. | 3 retries |

---

## 2. Feedback Loop & Escalation Policy

1. **Automatic Repair Loop:** When a validator script returns `FAIL`, identify the failing metric and apply the specified remediation in code.
2. **Iteration Bounding:** Maximum **3 repair iterations** per gate.
3. **Escalation Trigger:** If a gate fails on the 4th iteration:
   - Stop execution immediately.
   - Surface a summary report to the user including:
     - Failing Gate and Metric
     - Measured value vs numeric threshold
     - Log of the 3 attempted remediations
     - Proposed options for user decision.
