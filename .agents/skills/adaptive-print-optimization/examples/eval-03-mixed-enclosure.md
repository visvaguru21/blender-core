# Eval 03 — Mixed Enclosure Optimization

Demonstrates per-zone profile assignment on a part featuring both structural mounting bosses and a large decorative/aesthetic external housing.

---

## 1. Input Specifications
- **Model:** `smart_hub_enclosure.stl` (140 x 110 x 45 mm)
- **Features:** 4x M3 mounting bosses, 1x internal snap-latch cantilever, large smooth cosmetic dome shell.
- **Stock Slicing (Baseline):** 3 wall loops, 20% grid infill everywhere.

---

## 2. Pipeline Execution

```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  smart_hub_enclosure.stl \
  --outdir artifacts/eval_03_enclosure \
  --profile mixed
```

### Analysis & Classification
- **Class:** `mixed` (Confidence: 0.88)
- **Evidence:** Fasteners detected at internal base + high cosmetic dome surface area.
- **Selected Profile:** `mixed` (Per-zone assignment)

### Strategy & Modifiers
1. `mod_fasteners_1_4`: 5 concentric wall loops, 60% cubic infill for internal screw standoffs.
2. `mod_cantilever_snap`: 4 wall loops at snap flexure zone.
3. `mod_cosmetic_dome`: 2 perimeter walls, standard speed for exterior finish.
4. `mod_bulk_core`: 6% lightning infill in thick bulk sections.

---

## 3. Slicing Verification Results

| Metric | Baseline | Optimized | Delta |
|---|---|---|---|
| Print Time | 1h 58m (7080s) | 1h 22m (4920s) | **-30.5%** |
| Filament Mass | 86.4 g | 58.7 g | **-32.1%** |
| Standoff Pull-out Torque | Nominal | +80% plastic around thread engagement | **Much Stronger** |
