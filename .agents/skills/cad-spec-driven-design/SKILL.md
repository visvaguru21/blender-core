---
name: cad-spec-driven-design
description: Interactive requirements interrogation and constraint specification for 3D parametric CAD, Blender geometry, and FDM manufacturing before generating code.
---

# CAD Spec-Driven Design

> **Core Principle:** Spec before code. Never generate CAD geometry without establishing explicit physical dimensions, fit tolerances, print envelope limits, mechanical load directions, and material constraints.

---

## 🎯 When to Use
Use this skill when:
- Designing a new 3D model, mechanical bracket, enclosure, organizer, or parametric assembly from scratch.
- The user gives a broad or underspecified prompt (e.g., *"build me a phone stand"*, *"create an M3 screw sorting box"*, *"make a wall mount bracket"*).
- Creating custom OpenSCAD or build123d parametric scripts that require defined slider ranges and defaults.

---

## 🚦 The 5-Axis CAD Specification Framework

Before writing any CAD code, interrogate and document these 5 critical axes:

```
                  ┌─────────────────────────────────────┐
                  │      5-AXIS CAD SPECIFICATION       │
                  └─────────────────────────────────────┘
                                     │
     ┌───────────────┬───────────────┼───────────────┬───────────────┐
     ▼               ▼               ▼               ▼               ▼
1. ENVELOPE     2. FIT & TOL    3. STRENGTH     4. PRINTABILITY 5. PARAMETERS
Bambu P1S Bed   Slip (0.2mm)    Z vs XY Shear   Overhangs <45°  Min/Max/Step
256x256x256mm   Press (0.1mm)   Wall >1.6mm     Bridging limits Defaults & Unit
```

### 1. Build Envelope & Printer Constraints
- Target 3D Printer: **Bambu Lab P1S** (Build Volume: $256 \times 256 \times 256\text{ mm}$, Nozzle: $0.4\text{ mm}$).
- Single-part or multi-part assembly? If parts exceed $240\text{ mm}$, segment into interlocking sub-assemblies.

### 2. Fit Tolerances & Mechanical Clearances
| Interface Type | Recommended Clearance (FDM $0.4\text{mm}$ nozzle) | Application |
| :--- | :--- | :--- |
| **Tight / Press Fit** | $+0.08\text{ mm}$ to $+0.12\text{ mm}$ | Magnet pockets, dowel pins, bearings |
| **Sliding / Slip Fit** | $+0.20\text{ mm}$ to $+0.25\text{ mm}$ | Lids, sliding drawers, alignment tabs |
| **Hinge / Rotation Pin** | $+0.30\text{ mm}$ to $+0.40\text{ mm}$ | Print-in-place or pinned hinges |
| **Fastener Clearance Hole** | Bolt Dia $+ 0.3\text{ mm}$ (e.g. M3 = $3.3\text{ mm}$) | Screw pass-through holes |
| **Fastener Tap Hole (Plastic)**| Bolt Dia $- 0.2\text{ mm}$ (e.g. M3 = $2.8\text{ mm}$) | Direct thread-forming screws |

### 3. Load & Structural Orientation
- Determine primary mechanical stress vector:
  - FDM layer lines are weakest in the Z-axis (inter-layer adhesion).
  - High-stress arms/brackets must be oriented so tensile stress runs along XY filament extrusions.
  - Minimum structural wall thickness: $\ge 1.6\text{ mm}$ (4 perimeter walls on $0.4\text{mm}$ nozzle).

### 4. Overhangs & Support Elimination
- Target self-supporting geometry (overhang angles $\le 45^\circ$ from vertical).
- Chamfers ($45^\circ$) preferred over fillets on bottom build-plate edges to avoid elephant foot and support overhangs.
- Teardrop or diamond profiles for horizontal cylindrical holes larger than $10\text{ mm}$ diameter.

### 5. Parameter Definitions (MakerWorld / ParamaCraft Schema)
- Define parameter name, human-readable label, type (`slider`, `choice`, `boolean`, `string`), unit, min, max, step, and default.
- Group into logical sections: `/* [Dimensions] */`, `/* [Tolerances] */`, `/* [Hardware & Fasteners] */`, `/* [Hidden] */`.

---

## 🚫 Common Rationalizations & Red Flags

| 🚩 Red Flag / Bad Habit | ✅ Enforcement Rule |
| :--- | :--- |
| *"I'll just pick a 50mm size and code it right away."* | **Stop.** Ask the user for specific inner/outer dimensions or provide standard presets. |
| *"Nominal screw holes (e.g. 3.0mm for M3) will work."* | **Stop.** M3 bolts will bind in a 3.0mm FDM hole. Always add $+0.3\text{mm}$ clearance. |
| *"Supports can fix any crazy overhang."* | **Stop.** Design out supports using $45^\circ$ chamfers whenever possible. |
| *"I'll put the model in git root directory."* | **Stop.** Adhere to temporary file hygiene: output STL/STEP/3MF to `artifacts/` or `scratch/`. |

---

## 📋 Spec Output Template

```markdown
### 📐 CAD Feature Specification: [Part Name]
- **Target Machine:** Bambu Lab P1S (0.4mm Nozzle)
- **Bounding Dimensions:** [X] × [Y] × [Z] mm
- **Critical Interfaces:**
  - Fastener / Pin: [e.g. M3 countersunk clearance 3.3mm]
  - Mating Lip / Snap: [e.g. 0.25mm slip clearance]
- **Minimum Wall Thickness:** [e.g. 2.4mm / 6 perimeters]
- **Print Orientation:** [e.g. Flat on base, zero supports needed]
- **Parametric Controls:**
  - `inner_length`: 40 to 180 mm (default: 80 mm)
  - `wall_thickness`: 1.6 to 4.0 mm (default: 2.4 mm)
```
