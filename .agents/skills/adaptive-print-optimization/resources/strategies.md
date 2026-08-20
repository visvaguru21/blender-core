# Optimization Strategies & Parameter Matrices

Starting parameter matrices mapped by intent profile and zone type. Values are validated against the BambuStudio whitelist and tuned during closed-loop verification.

---

## 1. Functional — `functional-structural`

Focus: Reinforces critical mechanical load paths while stripping bulk material.

| Zone | `wall_loops` | `sparse_infill_density` | `sparse_infill_pattern` | `top/bottom shells` |
|---|---|---|---|---|
| `fastener` | 5 | 60% | cubic / concentric | 5 / 4 |
| `neck` | 5 | 50% | gyroid | 5 / 4 |
| `stress_riser` | 4 | 40% | gyroid | — |
| `cantilever` | 4 | 30% | gyroid | — |
| `bulk_interior` | 2 | **10%** | gyroid | — |
| *global* | 3 | 15% | gyroid | 4 / 3 |

---

## 2. Functional — `functional-precision`

Focus: Tight dimensional tolerance at mating faces and bearing mounts.

| Zone | `wall_loops` | `sparse_infill_density` | `outer_wall_speed` | `top_surface_speed` |
|---|---|---|---|---|
| `fastener` | 4 | 40% | 100 mm/s | — |
| `bearing_surface` | 4 | 30% | 80 mm/s | 60 mm/s |
| `bulk_interior` | 2 | 12% | standard | standard |
| *global* | 3 | 20% | standard | standard |

---

## 3. Decorative — `decorative-display`

Focus: Flawless exterior appearance with maximum interior mass reduction.

| Zone | `wall_loops` | `sparse_infill_density` | `sparse_infill_pattern` | Notes |
|---|---|---|---|---|
| `cosmetic` | 2 | — | — | Outer wall speed preserved |
| `bulk_interior` | 2 | **5%** | lightning | Primary time/filament savings |
| `thin_wall` | 2 | — | — | `detect_thin_wall = 1` |
| *global* | 2 | 5% | lightning | Top shells $\ge 4$ |

---

## 4. Decorative — `decorative-draft`

Focus: Rapid prototyping and draft speed.
- 2 wall loops globally.
- 3–5% lightning infill.
- 0.28 mm coarse layer height via height range or global profile.

---

## 5. Mixed

Per-zone assignment: Functional bosses receive §1 rows; cosmetic shells receive §3 rows.
