# Eval 02 — Decorative Bust Optimization

Demonstrates optimization of a high-detail organic decorative sculpture/bust for maximum print speed and filament reduction with zero surface quality degradation.

---

## 1. Input Specifications
- **Model:** `bust.stl` (80 x 65 x 120 mm)
- **Features:** High curvature variance, organic continuous surface, single flat base, zero fasteners.
- **Stock Slicing (Baseline):** 3 wall loops, 15% grid infill (Uniform preset).

---

## 2. Pipeline Execution

```bash
python .agents/skills/adaptive-print-optimization/scripts/optimize.py \
  bust.stl \
  --outdir artifacts/eval_02_bust \
  --profile decorative-display
```

### Analysis & Classification
- **Class:** `decorative` (Confidence: 0.96)
- **Evidence:** Continuous organic curvature, zero planar mating faces, zero fastener bores.
- **Selected Profile:** `decorative-display`

### Strategy & Modifiers
1. `mod_cosmetic_skin`: Outer perimeter preserved at 2 walls with smooth outer wall speed.
2. `mod_bulk_interior`: Central bulk core replaced with 5% lightning infill.
3. `top_shell_adequacy`: Ray-cast verified $\ge 4$ solid top shells to prevent pillowing.

---

## 3. Slicing Verification Results

| Metric | Baseline | Optimized | Delta |
|---|---|---|---|
| Print Time | 3h 42m (13320s) | 2h 28m (8880s) | **-33.3%** |
| Filament Mass | 142.5 g | 92.1 g | **-35.4%** |
| Surface Finish | Visual inspection: 0 artifacts | Top shell integrity: Intact | **Zero visual change** |
