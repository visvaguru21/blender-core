# Domain Knowledge: The Physics of Adaptive 3D Print Optimization

Adaptive print optimization allocates slicing resources (perimeters, infill, layer thickness) non-uniformly across a model based on physics and geometry.

---

## 1. The Strength Hierarchy

Ordered by **strength gained per gram and per minute added**. Always exhaust higher tiers first:

| Rank | Lever | Physical Rationale | Cost |
|---|---|---|---|
| **1** | **Part Orientation** | Inter-layer adhesion is 40–60% of in-plane strength. Tensile loads must be aligned with continuous extruded strands in the XY plane. | Free (may affect support needs) |
| **2** | **Wall Loops (Perimeters)** | Walls are continuous, unbroken load paths along outer contours. They provide the highest strength-to-weight ratio in FDM. | Low |
| **3** | **Top/Bottom Shells** | Solid skin layers close the structural sandwich core, preventing torsion delamination and local buckling. | Low |
| **4** | **Infill Pattern** | Gyroid and 3D Cubic provide isotropic 3-axis load resistance. Grid and rectilinear are directional and shear-weak. | Free |
| **5** | **Infill Density** | Diminishing structural returns above 35–40%. Adding 2 extra wall loops provides more bending resistance than jumping from 40% to 80% infill. | High |

> **Rule:** Never propose >40% infill density without first maximizing wall loops.

---

## 2. The Speed Hierarchy

Ordered by **print time saved per unit quality preserved**:

| Rank | Lever | Effect | Key Constraint |
|---|---|---|---|
| **1** | **Layer Height** | Direct linear reduction (0.20mm → 0.28mm is ~28% faster). | Uses Z height-range or global profile. |
| **2** | **Infill Density + Lightning** | Lightning infill generates branched tree struts supporting only top surfaces; dramatic material reduction for bulky solids. | Requires adequate solid top shells. |
| **3** | **Wall Loops Reduction** | 3 → 2 walls reduces perimeter travel on tall aesthetic models. | Floor at 2 walls for surface integrity. |
| **4** | **Top/Bottom Shells** | Fewer solid flat layers. | Must avoid pillowing under flat ceilings. |
| **5** | **Print Acceleration / Speed** | Higher toolhead speeds. | Last resort; causes ringing/ghosting on cosmetic skins. |

---

## 3. Physics Interaction Rules

1. **Top Surface Pillowing**: Reducing infill density below 15% directly beneath large horizontal top faces causes sagging and pillowing. Must maintain $\ge 4$ top shells or use lightning infill.
2. **Perimeter Saturation**: If $2 \times \text{loops} \times w_{\text{line}} \ge t_{\text{local}}$, the region is already solid. Adding more wall loops does nothing.
3. **Minimum Printable Extrusion**: Features $< 2 \times w_{\text{line}}$ (~0.84mm) cannot be reinforced by slicing alone; require geometry adjustments or `detect_thin_wall`.
4. **Fastener Hole Expansion**: FDM extrusions shrink inward into bores. Reinforcement collars must start outside the nominal bore diameter.
