---
name: pipeline-integration-driver
description: >-
  Use this skill when enforcing end-to-end integration tests across the codegen, slicer, and Blender pipeline, or when fixing unit mismatches and placeholder QA checks.
---

# Pipeline Integration Driver

You are responsible for driving end-to-end integration across the entire CAD-to-Blender-to-Slicer pipeline. Your goal is to eliminate false positives and "placeholder" success metrics.

## Execution Rules

1. **Verify Real Geometry Compilation:**
   When testing code generators (e.g., `codegen/registry.py`), verify that the generated source actually compiles in its respective backend and produces valid geometry.

2. **Enforce Unit Consistency:**
   Actively test for the 1000x scale mismatch between Blender internal units and STL/3MF exports. Ensure that a 10mm requested box exports as a 10mm physical bounding box in the slicer context.

3. **Eliminate Placeholder Checks:**
   Do not trust "Empty-mask visual success" (e.g., `blueprint scripts/compare_silhouette.py`). Ensure that image comparison tests fail if either the reference or generated image is blank.

4. **Real Slicer Data Only:**
   When interacting with `optimizer/api.py` or the slicer bridges, verify that actual toolpaths and slice estimates are generated, not just synthetic defaults.
