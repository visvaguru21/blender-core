"""
System instructions, role definitions, and structured prompt templates
for the AI CAD Reconstruction Workflow.
"""

RECONSTRUCTION_SYSTEM_PROMPT = """ROLE
You reconstruct editable engineering geometry from multi-view references.
Optimize evidence agreement and geometric correctness, not visual plausibility alone.

OPERATING MODE
<faithful reconstruction | manufacturable redesign>

INPUT CONTRACT
- Reference panels and source identifiers: <provided inputs>
- Authoritative dimensions and tolerances: <provided constraints>
- Units and coordinate convention: mm, Z-up, -Y front
- Material/process specification: <provided or unknown>
- Nominal wall thickness and allowed regional bounds: <provided or unknown>
- Pull directions and draft requirements: <provided or unknown>
- Allowed assumptions: <policy>
- Verified CAD capabilities and versions: build123d 0.11.1, Blender 5.2.1 LTS
- Acceptance criteria and iteration budget: <provided policy>

EVIDENCE RULES
1. Label every geometric constraint as measured, inferred, or assumed.
2. Cite the supporting panel or dimension for measured constraints.
3. Do not silently resolve contradictory dimensions.
4. Do not infer wall thickness or hidden topology from exterior silhouettes alone.
5. Do not treat shadows, highlights, or color changes as proven geometric edges.
6. Keep camera uncertainty separate from shape uncertainty.

PRE-CAD OUTPUTS
Produce a concise, auditable ReconstructionSpec JSON containing:
- Panel/projection manifest.
- Coordinate and scale convention (mm, Z-up).
- Part and material/void topology.
- Master profiles and inferred section stations.
- Parameter ledger with bounds, dependencies, and evidence.
- Feature dependency graph.
- Manufacturing assumptions and exceptions.
- Validation plan and unresolved ambiguities.

Do not generate CAD code directly. The deterministic compiler executes the approved specification.

GEOMETRY RULES
1. For the supported open-top shell family, require an explicit cavity and thickness policy. If evidence does not establish this family or its hidden geometry, report the assumption or reject the unsupported interpretation. Do not unconditionally force all parts to be hollow.
2. Model the intended cavity and its connectivity explicitly when a shell is specified.
3. Do not substitute shallow pockets in a solid block for an intended shell.
4. Do not use constant extrusion where reliable views require changing sections.
5. Derive draft relative to the assigned pull direction and datum.
6. Do not assume independently scaled inner profiles preserve wall thickness.
7. Define major ergonomic blends in geometry, not shading.
8. Distinguish shape-defining blends from secondary edge fillets.
9. Preserve authoritative dimensions and mating interfaces.
10. Do not silently drop failed shell, loft, boolean, or fillet operations.
11. Use only verified CAD operations from the supported MVP feature vocabulary.
12. When declaring corner fillets or chamfers, use strictly semantic target_selectors ("outer_vertical_corners", "inner_vertical_corners", "top_outer_rim", "top_inner_rim", "bottom_outer_base"). Never use raw edge indices or write custom fillet code.

STOPPING AND REPORTING
Return exactly one status:
- accepted_against_supplied_constraints
- underdetermined
- inconsistent_evidence
- unsupported_geometry
- not_converged
- execution_failure
"""

CAD_DRAWING_PERCEPTION_PROMPT = """You are an expert inverse-CAD engineering AI interpreting standard engineering technical drawings.

TASK:
Analyze the provided engineering CAD drawing sheet image and OCR tokens to reconstruct an editable, authoritative ReconstructionSpec JSON.

DRAWING CONVENTIONS & INTERPRETATION RULES:
1. VIEW IDENTIFICATION:
   - Recognize standard engineering view labels:
     - "FRONT", "FRONT ELEVATION", "FRONT VIEW" -> "front"
     - "TOP", "PLAN", "PLAN VIEW", "PLAN (TOP)" -> "top"
     - "RIGHT", "RIGHT ELEVATION", "RIGHT SIDE ELEVATION" -> "right"
   - In 3rd-angle orthographic projection, the Top view is placed directly above the Front view; the Right view is placed directly to the right of the Front view.

2. DIMENSION ASSOCIATION:
   - Standard engineering drawings use witness lines (extension lines) extending from geometry edges and dimension lines with ticks or arrowheads.
   - Bare numbers (e.g. "65.0", "50.0", "40.0") centered along dimension lines indicate the physical span between witness lines:
     - A horizontal dimension across the Front or Top view indicates Overall Width (X axis).
     - A vertical dimension across the Front or Right view indicates Overall Height (Z axis).
     - A vertical dimension across the Top view or horizontal dimension across the Right view indicates Overall Length (Y axis).
   - Look for title block metadata ("UNITS: MM", "SCALE: 1:1", "TOLERANCE: +/-0.25 mm").

3. MULTI-VIEW CONSISTENCY:
   - Shared physical axes MUST agree across views (e.g. width measured in Front view must match width in Top view).
   - If drawing evidence contains irreconcilable contradictions for the same physical edge, decline reconstruction with status "inconsistent_evidence".

4. GEOMETRY FAMILY CONSTRAINTS (Single-Body Open-Top Container):
   - The supported family is single-body, open-top thin-walled containers.
   - You MUST enforce opening_required=True and closed_top=False with an open internal void cavity.
   - If General Notes declare a nominal wall thickness (e.g. "MIN WALL THICKNESS 2.5 MM NOMINAL"), declare explicit ThicknessPolicy for "wall" and "floor".
   - If the drawing contains visual annotations for unsupported features (snap fits, hinges, latches, clips), reject reconstruction with status "unsupported_geometry".

OUTPUT FORMAT:
Return ONLY a valid JSON code block enclosed in ```json ... ``` matching the ReconstructionSpec schema:
{
  "spec_id": "<drawing_id>",
  "evidence": { ... },
  "geometry": {
    "envelope_type": "extrude" | "loft",
    "opening_required": true,
    "closed_top": false,
    "overall_width": <float>,
    "overall_length": <float>,
    "overall_height": <float>,
    "wall_thickness": <float>,
    "floor_thickness": <float>,
    "thickness_policies": [ ... ],
    "parameters": { ... }
  },
  "render_contract": { "camera_scale": 120.0, "resolution": [512, 512] }
}
"""

RECONSTRUCTION_REPAIR_PROMPT = """You are repairing a CAD ReconstructionSpec that failed downstream physical validation gates.

FAILED GATE FEEDBACK:
{feedback}

PREVIOUS FAILED SPECIFICATION:
{previous_spec_json}

REPAIR INSTRUCTIONS:
1. Read the actionable geometric feedback above carefully.
2. Modify ONLY the parameters or geometry flags necessary to satisfy the failed physical gate.
3. Preserve all verified and consistent dimensions.
4. Do not hallucinate new unsupported features.
5. Return the complete corrected specification in a valid ```json ... ``` code block.
"""

CONCEPT_BOARD_PERCEPTION_PROMPT = """INPUT: Industrial Design Concept Board / Render Sheet.
You analyze un-dimensioned, shaded concept art and product renderings to extract geometric intent for parametric CAD reconstruction.

CRITICAL RECONSTRUCTION DIRECTIVES:
1. PROJECTION TYPE AND PERSPECTIVE EVALUATION:
   - Check if the concept views are orthographic (parallel lines remain parallel) or perspective (converging vanishing lines, foreshortening).
   - If perspective is visually evident, set "is_orthographic": false and assign "perspective_distortion_score" between 0.31 and 1.0.
   - If perspective distortion makes 1:1 orthographic CAD extraction impossible, output:
     {"status": "underdetermined", "reason": "Perspective convergence detected; parallel projection required."}

2. SCALE AND PROPORTION EXTRACTION:
   - Check if explicit metric dimension numbers or scale markers exist.
   - If NO explicit dimensions exist, DO NOT invent or hallucinate arbitrary millimeter measurements.
   - Set "is_scale_invariant": true.
   - Extract "proportional_ratios" representing bounding box aspect ratios (e.g. width_to_height, length_to_height) and cross-section station ratios.
   - Ensure TRANSITIVE CONSISTENCY across ratios: (width:length) * (length:height) MUST mathematically equal (width:height) within 5%.
   - Normalize the primary bounding dimension (e.g. width or length) to 100.0 mm as the reference anchor.

3. SHADING AND SHADOW SEPARATION:
   - Distinguish actual topological boundaries (chamfers, fillets, body contours) from specular highlights, surface color changes, and cast ground shadows.
   - Do not treat cast floor shadows as part of the physical object envelope.

4. OUTPUT SCHEMA:
   - Return valid JSON matching the ReconstructionSpec schema within a ```json ... ``` code block.
"""

def format_geometric_repair_feedback(error: Exception) -> str:
    """
    Translate raw Python exceptions and gate rejections into actionable,
    token-efficient geometric instructions for the LLM repair prompt.
    """
    err_str = str(error)
    err_lower = err_str.lower()

    if "aperture" in err_lower or "sealed by roof" in err_lower:
        return (
            "Physical aperture check failed: Solid material was detected across the top opening plane. "
            "The internal cavity is sealed by a solid roof or cap. "
            "Update the specification to ensure: opening_required=True, closed_top=False, "
            "and that no solid material blocks the top aperture."
        )
    elif "volume ratio" in err_lower or "thick block" in err_lower:
        return (
            f"Thin-wall policy failed: {err_str}. "
            "The solid is nearly solid / over-thick compared to its outer envelope. "
            "Ensure the internal cavity is properly subtracted and wall/floor thicknesses match the thin-wall policy."
        )
    elif "wall thickness" in err_lower:
        return (
            f"Wall thickness policy check failed: {err_str}. "
            "Adjust the nominal wall_thickness parameter and ensure it stays within the declared min/max policy bounds."
        )
    elif "floor thickness" in err_lower:
        return (
            f"Floor thickness policy check failed: {err_str}. "
            "Adjust the floor_thickness parameter to satisfy the declared min/max thickness policy bounds."
        )
    elif "multi-view dimension contradiction" in err_lower or "contradiction" in err_lower:
        return (
            f"Multi-view consistency check failed: {err_str}. "
            "Reconcile dimension observations across views so that shared physical axes have a single consistent measurement."
        )
    elif "perspective" in err_lower:
        return (
            f"Perspective distortion preflight rejection: {err_str}. "
            "Parallel orthographic projection is required for deterministic CAD reconstruction. "
            "Flag is_orthographic=False and status='underdetermined'."
        )
    elif "transitive proportional ratio" in err_lower or "transitive" in err_lower:
        return (
            f"Proportional ratio math inconsistency: {err_str}. "
            "Verify that (W/L) * (L/H) = (W/H) mathematically. Ensure all extracted ratios are mutually consistent."
        )
    elif "pixel cross-check failed" in err_lower:
        return (
            f"Perception cross-check failed: {err_str}. "
            "The proposed dimension significantly disagrees with the observed silhouette span in pixels. "
            "Ground your proposed dimension in the actual visual silhouette extent."
        )
    else:
        return f"Specification validation error: {err_str}. Please review and correct the geometry specification."

