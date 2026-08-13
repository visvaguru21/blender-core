# Bambu Lab P1S Design for Additive Manufacturing (DFAM) Rules

This document specifies physical parameters, material considerations, geometric constraints, and multi-part splitting rules for FDM 3D printing on a Bambu Lab P1S printer.

---

## 1. Machine Constraints & Design Envelope

| Parameter | Nominal Spec | Design Envelope / Limit | Notes |
|---|---|---|---|
| **Build Volume (X×Y×Z)** | 256 × 256 × 256 mm | **250 × 250 × 250 mm** | 6 mm safety buffer from bed boundaries & purge wiper. |
| **Nozzle Diameter** | 0.4 mm standard | Default extrusion width ~0.42 mm | Line width governs min feature details. |
| **Bed Temperature** | Up to 100°C | PEI textured / smooth plate | Enclosed chamber supports ABS/ASA/PC/PLA/PETG. |
| **Layer Height Range** | 0.08 mm – 0.28 mm | 0.20 mm standard | Governs Z detail and vertical stair-stepping. |

---

## 2. Wall Thickness & Feature Thresholds

- **Recommended Min Wall Thickness:** **≥ 1.20 mm** (3 wall perimeters at 0.42 mm line width).
- **Absolute Floor Wall Thickness:** **0.86 mm** (2 wall perimeters minimum).
- **Minimum Horizontal Pin / Peg Diameter:** **≥ 2.0 mm**.
- **Minimum Vertical Pin / Boss Diameter:** **≥ 1.5 mm**.
- **Embossed / Engraved Text Detail:**
  - Font height: ≥ 4.0 mm.
  - Engrave depth / Emboss height: 0.4 mm – 0.8 mm.

---

## 3. Overhangs, Bridges & Bed Contact

### Overhang Angle Rule
- **≤ 45° from vertical:** Self-supporting. No support structure required.
- **> 45° from vertical:** Requires FDM supports or chamfer/fillet redesign.
- **Remediation Strategy:** Replace steep 90° overhangs with 45° chamfers or tear-drop hole profiles to eliminate supports.

### First Layer Footprint & Aspect Ratio
- **Bed Contact Area:** Minimum bed contact area = 100 mm² unless brim/raft is explicitly enabled.
- **Aspect Ratio Limit:** Height-to-base ratio ($H/D$) must be **≤ 4:1**. If $H/D > 4$, flag tipping risk during fast print head movement.

---

## 4. Multi-Part Splitting & Alignment Joints

When a single part exceeds the 250 mm design envelope:

1. **Splitting Strategy:** Split along flat functional planes or natural geometric seams.
2. **Alignment Joints:**
   - **Dowel Pins:** Include 3.0 mm or 4.0 mm diameter blind holes for alignment dowels.
   - **Dovetail Joints:** Provide 0.15 mm – 0.20 mm clearance allowance for press-fit assembly.
   - **Interlocking Laps:** Half-lap joint with 0.15 mm clearance gap.

---

## 5. Slicer Profile Configuration File

Per workspace default settings:
- Machine Profile: `/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json`
