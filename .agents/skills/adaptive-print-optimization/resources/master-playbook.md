# Master Playbook: Adaptive Print Optimization (`print-optimizer`)

Welcome to the **Adaptive Print Optimization Master Playbook**. This guide walks you through operating the optimization engine on your **Bambu Lab P1S**, from rapid one-line CLI execution to multi-zone parameter tuning and Bambu Studio GUI inspection.

---

## Table of Contents
1. [Core Philosophy & How It Works](#1-core-philosophy--how-it-works)
2. [Quickstart: Golden Execution Paths](#2-quickstart-golden-execution-paths)
3. [The 5 Core Real-World Use Cases](#3-the-5-core-real-world-use-cases)
   - [Use Case 1: High-Load Functional Bracket](#use-case-1-high-load-functional-bracket)
   - [Use Case 2: Organic Decorative Bust](#use-case-2-organic-decorative-bust)
   - [Use Case 3: Mixed Enclosure & Device Housing](#use-case-3-mixed-enclosure--device-housing)
   - [Use Case 4: Ultra-Fast Draft Prototyping](#use-case-4-ultra-fast-draft-prototyping)
   - [Use Case 5: Orientation Optimization & Support Reduction](#use-case-5-orientation-optimization--support-reduction)
4. [Bambu Studio GUI Integration & Verification](#4-bambu-studio-gui-integration--verification)
5. [Understanding Generated Artifacts](#5-understanding-generated-artifacts)
6. [Interactive Parameter Tuning & Constraints](#6-interactive-parameter-tuning--constraints)
7. [Troubleshooting & Validation Gates](#7-troubleshooting--validation-gates)

---

## 1. Core Philosophy & How It Works

Standard 3D slicer presets apply **uniform settings** across the entire volume of a part. This causes two widespread failures in FDM 3D printing:
- **Under-printing critical zones:** Default 2–3 walls at bolt holes or thin mechanical necks result in premature cracking and pull-through.
- **Over-printing bulk interiors:** 20% dense grid infill inside non-loaded internal cores wastes hours of print time and hundreds of grams of filament.

`print-optimizer` solves this by **reallocating slicer resources per-region**:

```mermaid
graph LR
    A["Raw STL / 3MF"] --> B["Geometric Analysis & Intent"]
    B --> C["9-Zone Segmentation"]
    C --> D["Watertight Modifier Synthesis"]
    D --> E["Bambu 3MF Assembly"]
    E --> F["Headless BambuStudio Slice"]
    F --> G["Measured Savings Report"]
```

> [!CAUTION]
> **Engineering Disclaimer**: Strength ratings are geometric heuristics based on wall perimeter coverage, section modulus, and layer orientation. They do NOT predict certified failure loads for safety-critical service.

---

## 2. Quickstart: Golden Execution Paths

### Path A: One-Line Autonomous Optimization (Recommended)

Run the full end-to-end pipeline with automatic intent classification, zoning, 3MF generation, and closed-loop slicing:

```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  path/to/model.stl \
  --outdir artifacts/task_my_part
```

### Path B: Step-by-Step Modular Pipeline

For granular control over each phase:

```bash
# 0. Preflight check
python .agents/skills/adaptive-print-optimization/scripts/doctor.py

# 1. Analyze geometry and detect features
python .agents/skills/adaptive-print-optimization/scripts/analyze.py \
  path/to/model.stl -o artifacts/task_my_part/analysis_report.json

# 2. Synthesize zoning strategy & plan
python .agents/skills/adaptive-print-optimization/scripts/plan.py \
  path/to/model.stl -p functional-structural -o artifacts/task_my_part/optimization_plan.json

# 3. Assemble baseline.3mf and optimized.3mf
python .agents/skills/adaptive-print-optimization/scripts/build_3mf.py \
  path/to/model.stl artifacts/task_my_part/optimization_plan.json -o artifacts/task_my_part

# 4. Verify via headless BambuStudio slicing
python .agents/skills/adaptive-print-optimization/scripts/verify_slice.py \
  artifacts/task_my_part/baseline.3mf artifacts/task_my_part/optimized.3mf
```

---

## 3. The 5 Core Real-World Use Cases

### Use Case 1: High-Load Functional Bracket

**Scenario:** You designed a motor mount or L-bracket with M4 bolt holes and a 90° corner. You need maximum fastener pull-out resistance and corner rigidity without making the whole print 100% solid.

#### 1. Command
```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  models/motor_bracket.stl \
  --outdir artifacts/bracket_optimized \
  --profile functional-structural
```

#### 2. What the Engine Does
- **Detects Fastener Holes:** Locates cylindrical bores (e.g. Ø4.5mm clearance for M4).
- **Generates Collar Modifiers:** Wraps a cylinder around each hole ($r = r_{\text{hole}} + 3 \times \text{line\_width} + 1\text{mm}$).
- **Applies Overrides:** Sets 5 wall loops and 60% cubic infill around the holes.
- **Lightens Core:** Drops bulk interior to 10% gyroid infill.

#### 3. Expected Result
- **Fastener Region:** 5 continuous wall perimeters resisting bolt shear and clamping torque.
- **Overall Print Time:** **10% to 20% faster** than uniform 4-wall printing.
- **Filament Savings:** **15% to 25% less material** used.

---

### Use Case 2: Organic Decorative Bust

**Scenario:** Printing a detailed character sculpt, statue, or decorative vase. Exterior aesthetics must be flawless, but printing dense infill inside the torso/head is a waste of time.

#### 1. Command
```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  models/warrior_bust.stl \
  --outdir artifacts/bust_optimized \
  --profile decorative-display
```

#### 2. What the Engine Does
- **Classifies Intent:** Detects continuous curvature and zero planar mating faces $\implies$ `decorative` (Confidence $\ge 0.95$).
- **Preserves Cosmetic Skin:** Outer wall count set to 2 with untouched outer wall speed to prevent ringing.
- **Synthesizes Lightning Core:** Injects 5% lightning infill into the interior volume.
- **Ray-Casts Top Surfaces:** Verifies $\ge 4$ solid top shell layers to prevent pillowing.

#### 3. Expected Result
- **Print Time:** **30% to 45% faster** on your Bambu Lab P1S.
- **Filament Savings:** **35% to 50% material reduction**.
- **Surface Quality:** Identical to stock 0.20mm Standard preset.

---

### Use Case 3: Mixed Enclosure & Device Housing

**Scenario:** An electronics enclosure with delicate snap-fit latches, internal PCB mounting bosses, and a large aesthetic top dome.

#### 1. Command
```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  models/smart_hub_case.stl \
  --outdir artifacts/case_optimized \
  --profile mixed
```

#### 2. What the Engine Does
- **Per-Zone Assignment:**
  - Screw standoffs $\implies$ 5 wall loops, 60% infill.
  - Snap latch cantilever $\implies$ 4 wall loops.
  - Exterior cosmetic shell $\implies$ 2 wall loops, smooth surface finish.
  - Thick wall bases $\implies$ 6% lightning infill.

#### 3. Expected Result
- Screw bosses withstand thread-forming screws without delamination.
- Thin exterior walls print with clean cosmetic finish.
- Overall time/filament reduced by **25% to 35%**.

---

### Use Case 4: Ultra-Fast Draft Prototyping

**Scenario:** You need a physical part on the build plate in under 30 minutes to check geometric clearances before running final production.

#### 1. Command
```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  models/prototype_part.stl \
  --outdir artifacts/draft_run \
  --profile decorative-draft \
  --max-time 1800
```

#### 2. What the Engine Does
- Sets global layer height to 0.28 mm coarse.
- Sets global infill to 3–5% lightning.
- Drops top/bottom shells to 3/2.
- Verifies that print duration is under the 1800s (30 min) budget constraint.

---

### Use Case 5: Orientation Optimization & Support Reduction

**Scenario:** A cantilevered bracket or tall hook where printing vertically causes failure along layer lines and requires extensive support towers.

#### 1. Command
```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  models/hook.stl \
  --outdir artifacts/hook_optimized \
  --profile functional-structural
```

#### 2. What the Engine Does
- Evaluates 6 primary candidate rotations ($0^\circ, \pm 90^\circ X, \pm 90^\circ Y, 180^\circ$).
- Computes tensile load vector alignment against the build plate.
- Ranks orientations and selects the configuration aligning tensile force in the XY plane while minimizing overhang support area.

---

## 4. Bambu Studio GUI Integration & Verification

All 3MF archives produced by `print-optimizer` are natively compatible with **Bambu Studio** and **Orca Slicer**.

### How to Open & Inspect in Bambu Studio

1. **Launch Bambu Studio** on your Mac (`/Applications/BambuStudio.app`).
2. Go to **File > Open Project...** and select `artifacts/<task-id>/optimized.3mf`.
3. In the left panel, switch from **Global** to **Objects** tab.
4. Expand your object in the tree. You will see:
   - `[Part] <model>_body` (Normal Part)
   - `[Modifier] mod_zone_fastener_1` (Modifier Part)
   - `[Modifier] mod_zone_bulk_interior` (Modifier Part)
5. Click on any modifier: In the settings pane below, you will see the exact custom settings (e.g. `Wall loops: 5`, `Sparse infill density: 60%`, `Gyroid`) applied specifically to that region!
6. Click **Slice Plate** (or press `Ctrl/Cmd + R`):
   - In the **Preview** tab, select **Color Scheme > Feature Type** or **Line Type**.
   - Notice the dense purple/green perimeters around bolt holes and the lightened infill in the core!
7. Click **Print Plate** to send directly to your **Bambu Lab P1S**.

---

## 5. Understanding Generated Artifacts

Each optimization task generates a clean, self-contained directory in `artifacts/<task-id>/`:

| File | Description |
|---|---|
| `analysis_report.json` | Geometric features, thickness statistics, holes, sections, overhangs, and classification evidence ledger. |
| `optimization_plan.json` | Verifiable intermediate plan containing all zone definitions, synthesized parameters, and 12-gate validation results. |
| `baseline.3mf` | Unmodified 3MF project with stock standard presets (used for baseline benchmark). |
| `optimized.3mf` | Fully assembled 3MF project containing all watertight modifier meshes and parameter overrides. |
| `optimization_report.json` | Final closed-loop report comparing baseline vs. optimized slice time, filament grams, and budget compliance. |

---

## 6. Interactive Parameter Tuning & Constraints

You can enforce hard physical budgets or override profiles directly from the CLI:

### Setting Time & Filament Budgets
```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  models/part.stl \
  --outdir artifacts/budget_task \
  --max-time 3600 \
  --max-filament 80.0
```
- If the first slice exceeds 3600s (1 hour), the closed loop automatically iterates and lightens non-critical bulk parameters to satisfy your budget.

### Forcing Intent Profiles
- `--profile functional-structural`: Maximum strength at load paths, gyroid/cubic infill.
- `--profile functional-precision`: Tight tolerances, monotonic surfaces, slowed outer walls.
- `--profile decorative-display`: Flawless exterior finish, lightning infill core.
- `--profile decorative-draft`: 0.28mm coarse layer height, ultra-fast prototyping.
- `--profile mixed`: Per-zone structural reinforcement on functional bosses + lightened cosmetic shell.

---

## 7. Troubleshooting & Validation Gates

The optimizer enforces **12 Silent Failure Gates** before writing or slicing. Here is how common issues are handled:

### 1. `Gate 1: Modifier does not intersect mesh`
- **Cause:** Modifier coordinates land outside parent mesh bounding box.
- **Resolution:** The engine verifies intersection volume $> 0$ using signed distance queries. Non-overlapping volumes are rejected immediately.

### 2. `Gate 2: Modifier smaller than extrusion width`
- **Cause:** Feature is thinner than $2 \times \text{line\_width}$ (~0.84mm).
- **Resolution:** Clamped to minimum printable dimension or converted to `detect_thin_wall` setting.

### 3. `Gate 4: Illegal parameter key at volume scope`
- **Cause:** Attempting to assign `layer_height` or `brim_type` inside a modifier volume.
- **Resolution:** Whitelist validation moves `layer_height` to `layer_config_ranges.xml` and rejects invalid keys.

### 4. `Gate 8: Malformed modifier mesh`
- **Cause:** Open or non-manifold modifier CAD mesh.
- **Resolution:** Every modifier generated by `tools/print_opt/modifiers/shapes.py` is guaranteed watertight and manifold (`is_watertight=True`).
