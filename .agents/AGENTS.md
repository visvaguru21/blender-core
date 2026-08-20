# User Preferences & 100X Engineering Standards

## 1. Hardware & Slicing Constraints
- **3D Printer Model:** Bambu Lab P1S
- **Default Machine Setting for Slicer Scripts:** `/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json`
- **Build Plate Size:** 256 x 256 x 256 mm
- When slicing or planning 3D models, always assume the target machine is a Bambu Lab P1S and use its constraints.

## 2. Git Hygiene & Temporary File Routing
- All IDE-generated images, camera renders, Python scripts required for Blender execution, intermediate 3D model exports (STL, STEP, 3MF, GLB), and custom files created for a specific task MUST be saved in git-ignored temporary directories (`artifacts/<task-id>/` or `scratch/`). Never save or stage task-specific temporary scripts or heavy 3D binaries in tracked root directories.

## 3. The 6-Stage Autonomous CAD Engineering Lifecycle
Every 3D modeling and CAD development task must follow the rigorous engineering lifecycle:
```
  DEFINE (/spec)     PLAN (/plan)      BUILD (/build)    VERIFY (/test)    REVIEW (/review)    SHIP (/ship)
 ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────────┐  ┌──────────────┐
 │ Interrogate  │─▶│ Architecture │─▶│ Parametric   │─▶│ Manifold QA  │─▶│ Slicing Audit  │─▶│ Bambu 3MF &  │
 │ Tolerances   │  │ Breakdown    │  │ Code Impl    │  │ & Bed Check  │  │ & Overhangs    │  │ STEP Release │
 └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘  └────────────────┘  └──────────────┘
```

## 4. Anti-Rationalization & Red Flag Guards
- 🚫 **Never assume a model is manifold without proof:** Always run automated `trimesh.is_watertight` validation.
- 🚫 **Never hallucinate slicing metrics:** Always invoke Bambu Studio CLI (`--export-slicedata`) to obtain authentic print time, filament mass, and layer count.
- 🚫 **Never use nominal zero-tolerance fastener holes:** Always apply FDM clearances ($+0.3\text{mm}$ for screw clearance, $+0.1\text{mm}$ for press fit, $+0.25\text{mm}$ for sliding fit).
