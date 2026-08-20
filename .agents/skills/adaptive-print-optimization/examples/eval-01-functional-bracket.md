# Eval 01 — Functional Bracket Optimization

Demonstrates optimization of a high-load structural mounting bracket with bolt holes, planar mounting face, and a thin neck.

---

## 1. Input Specifications
- **Model:** `bracket.stl` (100 x 50 x 20 mm)
- **Features:** 2x M4 fastener clearance holes (Ø4.5mm), 1x neck transition, planar base.
- **Stock Slicing (Baseline):** 3 wall loops, 20% grid infill across entire volume.

---

## 2. Pipeline Execution

```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  bracket.stl \
  --outdir artifacts/eval_01_bracket \
  --profile functional-structural
```

### Analysis & Classification
- **Class:** `functional` (Confidence: 0.94)
- **Evidence:** Fastener holes detected, 2 parallel planar mounting faces, prismatic geometry.
- **Selected Profile:** `functional-structural`

### Strategy & Modifiers
1. `mod_fastener_1` & `mod_fastener_2`: 5 concentric wall loops, 60% cubic infill around bolt bosses.
2. `mod_neck`: 5 wall loops, 50% gyroid infill at bottleneck cross-section.
3. `mod_bulk_interior`: 2 wall loops, 10% gyroid infill for central body core.

---

## 3. Slicing Verification Results

| Metric | Baseline | Optimized | Delta |
|---|---|---|---|
| Print Time | 25m 55s (1555s) | 22m 10s (1330s) | **-14.5%** |
| Filament Mass | 38.2 g | 31.4 g | **-17.8%** |
| Critical Load Capacity (Proxy) | Baseline (3 walls) | +66% walls at load paths | **Significantly Higher** |
| Validation Gates | 12 / 12 Passed | Status: PASS | — |
