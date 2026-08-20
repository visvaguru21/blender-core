# Zone Taxonomy & Detection Heuristics

The optimization engine segments parts into 9 distinct physical zones, each carrying an assigned criticality rating and targeted treatment.

---

## 1. The 9-Zone Taxonomy

| Zone Type | Criticality | Detection Method | Optimization Treatment |
|---|---|---|---|
| `fastener` | 0.90 | Cylindrical hole fitting (M2–M10 standard diameters) | Concentric wall reinforcement collar ($r = r_{\text{hole}} + 3 w_{\text{line}}$), 5 walls, 60% infill |
| `neck` | 0.95 | Cross-sectional area bottleneck between mass centers | Heavy perimeter envelope (5–6 walls), 50% gyroid infill |
| `stress_riser` | 0.85 | Sharp concave internal corners (dihedral angle > 85°) | Local reinforcement box (4–5 walls, 40% infill) |
| `thin_wall` | 0.70 | Point-wise thickness field $< 4 w_{\text{line}}$ | Enable `detect_thin_wall`, clamp wall loops to local thickness |
| `cantilever` | 0.75 | High aspect ratio protrusion from main body | Increased perimeter loops, orientation review |
| `bearing_surface` | 0.60 | Planar face clustering with large surface contact | Precision speeds, monotonic line top surface, no speed overclocking |
| `cosmetic` | 0.50 | Outward-facing high-visibility contours | Standard perimeters, preserved surface speed |
| `bulk_interior` | 0.10 | Interior volume situated far from boundary features | **Primary reduction zone**: 5–10% lightning/gyroid infill, 2 walls |
| `overhang` | 0.65 | Facet normal angle $> 45^\circ$ from vertical | Support blocker / enforcer placement or re-orientation |

---

## 2. Bulk Interior: The Source of Major Optimization Wins

On typical solid CAD parts and artistic models, **60% to 85% of total volume is non-structural bulk interior**. 
- Uniform presets waste filament and print time filling this interior with heavy 20% grid or 4 walls.
- By targeting `bulk_interior` with 5–10% lightning or gyroid infill while concentrating 5 walls only at `fastener` and `neck` zones, the part becomes **both stronger and 25–40% faster**.
