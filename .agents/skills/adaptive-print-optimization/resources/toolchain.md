# Toolchain & CLI Integration Map

Reference guide for execution tools, slicer CLI commands, and environment paths.

---

## 1. Environment & Slicer CLI

- **Default Target Machine:** Bambu Lab P1S (0.4mm nozzle)
- **Bambu Studio Executable:** `/Applications/BambuStudio.app/Contents/MacOS/BambuStudio`
- **Default Machine Profile:** `/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json`
- **Default Process Profile:** `/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/process/0.20mm Standard @BBL X1C.json`
- **Default Filament Profile:** `/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/filament/Bambu PLA Basic @BBL P1S 0.4 nozzle.json`

---

## 2. Headless Slicing CLI Command

```bash
/Applications/BambuStudio.app/Contents/MacOS/BambuStudio \
  --slice 0 \
  --outputdir <output_dir> \
  --export-slicedata <output_dir> \
  <project.3mf>
```

Emits:
- `result.json`: print time (`total_predication`), layer height, feature breakdowns (`feature_type_times`).
- `plate_1.gcode`: G-code comments with total filament length, volume, weight, and layer count.

---

## 3. Skill Scripts

| Script | Purpose |
|---|---|
| `scripts/doctor.py` | Preflight diagnostic check for dependencies and slicer CLI |
| `scripts/analyze.py` | Runs geometric and intent analysis on an input mesh |
| `scripts/plan.py` | Synthesizes optimization zones and strategy plan |
| `scripts/build_3mf.py` | Generates watertight modifier volumes and assembles 3MFs |
| `scripts/verify_slice.py` | Slices baseline and optimized 3MFs and reports delta |
| `scripts/optimize.py` | End-to-end autonomous optimization runner |
