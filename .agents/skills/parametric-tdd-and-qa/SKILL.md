---
name: parametric-tdd-and-qa
description: 3D Test-Driven Development and closed-loop geometry verification for build123d, OpenSCAD, and Blender meshes with manifoldness, overhang, wall thickness, and Bambu slicing gates.
---

# Parametric 3D Test-Driven Development & QA

> **Core Principle:** Red-Green-Refactor applied to 3D solid geometry. A CAD model is only complete when it passes automated geometry assertion gates and slices cleanly in Bambu Studio CLI.

---

## 🎯 When to Use
Use this skill when:
- Authoring, updating, or reviewing build123d Python or OpenSCAD parametric scripts.
- Verifying 3D models before exporting production STEP, STL, or 3MF manufacturing archives.
- Preventing non-manifold geometry, self-intersections, inverted normals, or extreme overhang failures.

---

## 🔄 3D TDD Workflow (Red-Green-Verify)

```
   1. SPECIFY ASSERTIONS (RED)
   ┌────────────────────────────────────────────────────────┐
   │ Define test script:                                    │
   │ • Expected volume > 0 cm³                              │
   │ • Bounding box fits Bambu P1S (<256mm)                 │
   │ • is_watertight == True, is_manifold == True           │
   └────────────────────────────────────────────────────────┘
                               │
                               ▼
   2. IMPLEMENT GEOMETRY (GREEN)
   ┌────────────────────────────────────────────────────────┐
   │ Write build123d or OpenSCAD script.                    │
   │ Execute parametric generation into scratch/ STL.       │
   └────────────────────────────────────────────────────────┘
                               │
                               ▼
   3. CLOSED-LOOP QA GATES (VERIFY & REFINE)
   ┌────────────────────────────────────────────────────────┐
   │ Run Trimesh + Bambu CLI Headless Slicer:               │
   │ • Pass: Zero non-manifold edges                        │
   │ • Pass: Normal vector consistency                      │
   │ • Pass: Bambu CLI returns 0 error code & valid G-code  │
   └────────────────────────────────────────────────────────┘
```

---

## 🛡️ The 4 Closed-Loop Geometry Gates

### Gate 1: Solid & Manifold Integrity (Trimesh Gate)
```python
import trimesh

mesh = trimesh.load("scratch/model.stl")
assert mesh.is_watertight, "FAIL: Mesh has boundary open edges!"
assert mesh.volume > 0, "FAIL: Inverted normals or zero volume!"
assert mesh.is_winding_consistent, "FAIL: Inconsistent facet winding!"
```

### Gate 2: Machine Envelope Fit (Bambu Lab P1S)
```python
bounds = mesh.extents  # [dx, dy, dz] in mm
assert bounds[0] <= 256.0 and bounds[1] <= 256.0 and bounds[2] <= 256.0, \
    f"FAIL: Dimensions {bounds} exceed Bambu P1S bed envelope (256x256x256mm)!"
```

### Gate 3: Wall Thickness & Geometric Quality
- No geometry features thinner than $1.2\text{ mm}$ (3 perimeters on $0.4\text{mm}$ nozzle).
- No floating disconnected vertices or zero-area degenerate triangles (`mesh.remove_degenerate_faces()`).

### Gate 4: Headless Slicing Verification (Bambu Studio CLI)
```bash
/Applications/BambuStudio.app/Contents/MacOS/BambuStudio \
  --slice 0 \
  --load-machine "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json" \
  --export-slicedata "$(pwd)/scratch/slicedata" \
  --output "$(pwd)/scratch/plate_1.gcode" \
  "$(pwd)/scratch/model.stl"
```
Verify `result.json` contains:
- `total_time` $> 0$
- `total_filament_weight` $> 0$
- Zero severe unsupported overhang errors.

---

## 🚫 Anti-Rationalization Checklist

| 🚩 Rationalization | ✅ Fact & Rule |
| :--- | :--- |
| *"The 3D render looks smooth on screen, so it must be solid."* | **False.** Self-intersecting boolean meshes look visually fine but fail slicing. Always run `mesh.is_watertight`. |
| *"OpenSCAD didn't throw a terminal error, so it's good."* | **False.** OpenSCAD will happily export empty or self-intersecting STLs. Inspect file size and mesh properties. |
| *"We can fix slicing warnings later in Bambu Studio GUI."* | **False.** Catch all errors automatically in the agent loop before delivering to the user. |
