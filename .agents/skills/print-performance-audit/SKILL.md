---
name: print-performance-audit
description: Automated manufacturing performance auditing, volumetric flow rate bottleneck detection, print time estimation, and filament budgeting for Bambu Lab P1S 3D printers.
---

# 3D Print Performance & Manufacturing Audit

> **Core Principle:** Measure before you optimize. A manufacturing design is only optimized when print time, material mass, volumetric flow rate, and structural strength are quantitatively audited and verified.

---

## 🎯 When to Use
Use this skill when:
- Auditing a newly generated or modified 3D model for manufacturing efficiency on a Bambu Lab P1S.
- Identifying print time bottlenecks (e.g., excessive solid layers, heavy unneeded walls, slow travel moves, retraction spikes).
- Comparing material usage (grams of filament) and calculating part cost ($/part).

---

## 📊 The 4-Axis Slicing Performance Audit

```
                 ┌──────────────────────────────────────┐
                 │       SLICING PERFORMANCE AUDIT      │
                 └──────────────────┬───────────────────┘
                                    │
    ┌────────────────┬──────────────┴──────────────┬────────────────┐
    ▼                ▼                             ▼                ▼
1. PRINT TIME    2. FILAMENT MASS              3. FLOW RATE     4. LAYER BUDGET
Formatted time   Weight (g) & Length (m)       mm³/s volumetric Total layer count
e.g. 2h 22m      Cost estimate ($USD)          nozzle ceiling   & Z-resolution
```

### 1. Bambu Studio Headless Slicing Execution
```bash
/Applications/BambuStudio.app/Contents/MacOS/BambuStudio \
  --slice 0 \
  --load-machine "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json" \
  --export-slicedata "$(pwd)/scratch/audit_slicedata" \
  --output "$(pwd)/scratch/audit_plate.gcode" \
  "$(pwd)/scratch/audit_model.stl"
```

### 2. Metric Extraction & Audit Table
From `result.json` and generated `.gcode`:
- **Total Print Time**: Extracted in seconds and converted to `Xh Ym Zs`.
- **Filament Weight**: Grams used (assumes standard PLA density $1.24\text{ g/cm}^3$).
- **Filament Length**: Total meters fed from spool.
- **Estimated Material Cost**: Calculated as $\text{Weight (g)} \times \$0.025/\text{g}$ (based on $\$25/\text{kg}$ spool).
- **Layer Count**: Total Z-slices (e.g., $163\text{ layers}$ at $0.20\text{mm}$ standard layer height).

---

## 🚀 Performance Optimization Levers

| Bottleneck | Root Cause | High-Impact Solution |
| :--- | :--- | :--- |
| **Excessive Print Time** | Thick solid core without geometric lightening | Add internal weight-reduction cavities or increase infill grid pitch |
| **High Filament Weight** | Unnecessary solid walls $>4\text{mm}$ | Set wall thickness to $2.0-2.4\text{mm}$ (5-6 walls) with $15\%$ Gyroid infill |
| **Warping / Bed Detachment** | Large sharp corners without brim | Add $3.0-5.0\text{mm}$ corner radii to release thermal contraction stress |
| **Severe Overhangs** | Feature angle $>55^\circ$ from vertical | Add $45^\circ$ lead-in chamfers to eliminate support material entirely |

---

## 📋 Audit Report Deliverable Format

```markdown
### ⏱️ Bambu Lab P1S Manufacturing Audit Report
- **Part Name:** [Model ID / Name]
- **Print Time:** `2h 22m`
- **Filament Mass:** `18.9g` (`6.32m`)
- **Estimated Material Cost:** `$0.47 USD`
- **Layer Height:** `0.20mm Standard` (`163 layers`)
- **Bed Footprint:** `80.0 × 50.0 mm` (Fits Bambu P1S Bed ✅)
- **Overhang Warnings:** Zero unsupported overhangs $\le 45^\circ$ ✅
```
