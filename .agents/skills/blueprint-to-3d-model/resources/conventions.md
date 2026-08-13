# Conventions Specification

This document defines standard coordinate systems, unit scales, origin placements, naming conventions, determinism policies, and artifact manifest structures for 3D model authoring.

---

## 1. Units & Scale Contract

- **Canonical Unit:** Millimetres (`mm`).
- **CAD Standard:** `build123d` operates in `Unit.MM` natively.
- **Blender Unit Setting:**
  - Length Unit: `MILLIMETERS`
  - Unit Scale: `0.001` (1 Blender Unit = 1 Metre, scaled so 1 mm = 0.001 m).
- **Import/Export Conversion:**
  - STL/STEP/3MF: Exported natively in millimetres.
  - glTF / GLB: Automatically handles mm-to-m unit transformation during export.

---

## 2. Coordinate System & Orientation

- **World Axes:**
  - **+Z:** Up (gravity axis).
  - **+Y:** Forward / Front facing.
  - **+X:** Right.
- **Alignment Rules:**
  - `build123d` and `Blender` share Z-up natively.
  - glTF format uses Y-up; conversion matrix must be applied on import/export.
- **Part Origin:**
  - **FDM Print Parts:** Base-center at `Z = 0`. The bottom-most flat face must lie flush on the `XY` plane (`Z = 0`).
  - **Symmetric Parts:** Centered on origin `(0, 0, 0)` along symmetry axes.
  - **Assembly Components:** Origin positioned at main mounting feature or pivot axis.

---

## 3. Object State & Transform Integrity

1. **Applied Transforms:** Location must be reset or anchored, Rotation set to zero, and Scale set to `(1.0, 1.0, 1.0)`. No unapplied scale or rotation modifiers before export.
2. **No Negative Scale:** Negative scale vectors (e.g. mirrored via `-1.0` scale) flip face normals and break STL manifoldness. Use explicit geometry mirroring operations instead.
3. **Clean Modifiers:** All Blender modifiers (Subdivision, Bevel, Boolean) must be evaluated and applied before final mesh export.

---

## 4. Naming Conventions

- **Parts:** `<assembly>_<part_name>_<nnn>` (e.g. `main_housing_001`, `bracket_mount_002`).
- **Features:** `<part>_<feature_type>_<nnn>` (e.g. `bracket_hole_001`, `housing_fillet_003`).
- **Collections:** Group by sub-assembly or functional module (e.g. `Collection_Enclosure`, `Collection_Fasteners`).
- **Materials:** `MAT_<material_name>` (e.g. `MAT_P1S_Black_PLA`, `MAT_Aluminum_6061`).

---

## 5. Determinism & Reproducibility

- **Single Build Driver:** All parametric geometry must be authored in a single, re-runnable script (`scripts/build_part.py` or `parts/<name>/part.py`).
- **No GUI Dependency:** Geometry creation and export must not require manual Blender GUI button clicks or unscripted viewport interactions.
- **Fixed Seeds:** Random number generators (for procedural noise or organic perturbations) must use fixed integer seeds (e.g. `seed = 42`).
- **Version Recording:** Software versions (`build123d`, `trimesh`, `Blender`, `Python`) must be captured and written to `manifest.json`.

---

## 6. Artifact Manifest Structure (`manifest.json`)

Every completed build must emit a `manifest.json` in `artifacts/<task-id>/`:

```json
{
  "task_id": "task-2026-0813-001",
  "timestamp": "2026-08-13T16:15:00Z",
  "tool_versions": {
    "python": "3.14.5",
    "build123d": "0.6.0",
    "trimesh": "4.4.0",
    "blender": "4.2.0"
  },
  "source_files": [
    {
      "path": "blueprints/bracket.png",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    }
  ],
  "deliverables": [
    {"format": "STEP", "path": "artifacts/task-001/bracket.step", "sha256": "..."},
    {"format": "STL", "path": "artifacts/task-001/bracket.stl", "sha256": "..."},
    {"format": "3MF", "path": "artifacts/task-001/bracket.3mf", "sha256": "..."},
    {"format": "SVG", "path": "artifacts/task-001/drawing.svg", "sha256": "..."}
  ],
  "provenance": {
    "authoring_pipeline": "PARAMETRIC_BUILD123D",
    "ai_models_used": [],
    "licenses": ["MIT", "Apache-2.0"]
  }
}
```

---

## 7. Temporary Asset Routing & Git Hygiene Policy

- **Output Isolation:** All task deliverables (`model.step`, `model.stl`, `model.3mf`, `drawing.svg`), intermediate Blender `.blend` snapshots, multi-view render PNGs, and task-specific Python scripts MUST be written into `artifacts/<task-id>/` or `scratch/`.
- **Git Exclusion:** `artifacts/`, `assets/models/`, `assets/renders/`, `export_bambu/`, `blueprints/`, `scratch/`, and `*.blend` files are strictly excluded from source control via `.gitignore`.
- **Remote Protection:** Heavy 3D binaries, rendered images, and temporary task scripts will not pollute git commit history or bloat GitHub Actions workflows.

