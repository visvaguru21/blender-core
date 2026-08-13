# Image Reconstruction & Evidence Ledger

This document defines the evidence classification system, scale anchoring rules, occlusion handling, and AI 3D reconstruction adapter contract.

---

## 1. The Evidence Ledger (`OBSERVED` | `INFERRED` | `ASSUMED`)

Every geometric dimension or feature parameter extracted from 2D blueprints or reference photos MUST be recorded in an Evidence Ledger with one of three confidence levels:

| Level | Definition | Handling Rule |
|---|---|---|
| **`OBSERVED`** | Dimension directly written on blueprint, blueprint grid reading, or explicit user specification. | Hard constraint. High priority. |
| **`INFERRED`** | Dimension derived geometrically from trigonometric relationships, scale ratios, or standard hardware specs (e.g. M4 thread clearance hole). | Medium priority. Document derivation formula. |
| **`ASSUMED`** | Dimension estimated due to missing views, image distortion, or unmeasured organic contours. | **MANDATORY REVIEW.** Must be surfaced in `implementation_plan.md` and approved by user before geometry generation. |

```json
{
  "dimensions": [
    {
      "name": "outer_diameter",
      "value": 50.0,
      "unit": "mm",
      "confidence": "OBSERVED",
      "source": "blueprint_front_view.png (dim: Ø50)"
    },
    {
      "name": "wall_thickness",
      "value": 2.5,
      "unit": "mm",
      "confidence": "INFERRED",
      "source": "(outer_diameter - inner_diameter) / 2"
    },
    {
      "name": "fillet_radius",
      "value": 3.0,
      "unit": "mm",
      "confidence": "ASSUMED",
      "source": "Visual estimate from photo angle",
      "approved_by_user": false
    }
  ]
}
```

---

## 2. Scale Anchoring Rules

1. **Explicit Scale Anchor:** A reference photo with no dimensions MUST contain an explicit scale anchor (e.g. coin, ruler, grid paper) or a user-provided reference measurement (e.g. "total length is 120 mm").
2. **No Unanchored Guessing:** If no scale anchor is present, the agent MUST prompt the user for at least one critical bounding dimension before generating CAD geometry.

---

## 3. Occlusion & Symmetry Policies

- **Hidden Surfaces:** Occluded or rear geometry is classified as `INFERRED` (if symmetric) or `ASSUMED` (if asymmetric).
- **Symmetry Assumption:** If bilateral or rotational symmetry is assumed for an occluded side, document the assumption explicitly in `build_spec.json`.

---

## 4. AI 3D Reconstruction Adapter Contract

For organic or single-photo reconstruction tasks, the AI adapter (`scripts/ai_reconstruct.py`) provides automated image-to-3D generation.

### AI Model Registry & Licensing

| Model Name | License | Commercial Usage | Tier | Adapter Method |
|---|---|---|---|---|
| **TRELLIS** | MIT | ✅ Commercial OK | **Tier 1 (Default)** | Hugging Face Space (`gradio_client`) / Colab |
| **TripoSR** | MIT | ✅ Commercial OK | **Tier 3 (Local)** | Local PyTorch MPS/CPU execution |
| **TripoSG** | Open License | Verify Upstream | Optional | HF Space |

> **Removed Non-Commercial Models:** `SV3D` and `Zero123++` are non-commercial research models and are EXCLUDED from default skill registries to avoid legal exposure.

### Provenance Record Schema
For any AI-generated asset, append a provenance record to `manifest.json`:

```json
{
  "model": "TRELLIS",
  "version": "1.0",
  "license": "MIT",
  "commercial_ok": true,
  "source_image_hash": "a1b2c3d4...",
  "seed": 42,
  "generated_at": "2026-08-13T16:14:00Z"
}
```
