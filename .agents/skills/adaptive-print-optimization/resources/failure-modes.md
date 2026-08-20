# Silent Failure Modes & Validation Gates

Every 3MF file must pass all 12 validation gates before slicing. Failure in any gate halts the pipeline to prevent invalid or silent no-op modifiers.

---

## The 12 Silent Failure Gates

| # | Gate / Failure Mode | Root Cause | Detection & Enforcement Gate |
|---|---|---|---|
| **1** | **Modifier does not intersect mesh** | Modifier placed outside mesh bounds. | `overlap_volume > 0` (**Hard Fail**) |
| **2** | **Modifier smaller than extrusion width** | Tiny bounding box $(< 2 \times w_{\text{line}})$. | $\min(\text{dim}) \ge 2 \times w_{\text{line}}$ (~0.84mm) |
| **3** | **Overlapping conflicting modifiers** | Intersecting modifier volumes with conflicting keys. | Explicit priority ordering or disjoint partitioning. |
| **4** | **Illegal parameter key at volume scope** | Using global keys like `layer_height` or `brim_type` inside a modifier. | Strict whitelist validation (`VOLUME_LEGAL_KEYS`). |
| **5** | **Infill change in thin solid region** | Changing infill where $t < 2 \times \text{walls} \times w_{\text{line}}$. | Warn & omit redundant infill override. |
| **6** | **Wall loops exceed available thickness** | Requesting 8 walls in a 1mm thin section. | Clamp loops to printable count based on thickness. |
| **7** | **Infill reduced under top surface** | Density cut under large horizontal flat ceiling. | Require $\ge 4$ top shells or switch to lightning infill. |
| **8** | **Malformed modifier mesh** | Non-manifold, self-intersecting or open modifier mesh. | Must be watertight and manifold (`is_watertight=True`). |
| **9** | **Triangle index collision** | `firstid`/`lastid` overlapping across volumes. | Contiguous, disjoint triangle index allocation. |
| **10** | **Transform mismatch** | Centroid in wrong coordinate space. | Centroid must fall inside parent bounding box. |
| **11** | **Savings claimed but not achieved** | Optimizer assumes theoretical savings. | **Closed-loop slicing verification** with real deltas. |
| **12** | **Support time swamping savings** | Re-orientation cuts layer count but doubles support. | Track support volume delta in baseline vs optimized. |
