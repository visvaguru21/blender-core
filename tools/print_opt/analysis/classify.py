"""Intent Classification Engine with Evidence Ledger.

Classifies 3D model intent as 'functional', 'decorative', or 'mixed'
based on multi-signal geometric analysis, feature detection, curvature variance,
and filename cues, providing a full verifiable evidence ledger and confidence score.
"""

import os
from typing import Dict, Any, List
import numpy as np
import trimesh

from tools.print_opt.analysis.features import detect_features
from tools.print_opt.analysis.thickness import compute_thickness_field


FUNCTIONAL_KEYWORDS = {
    "bracket", "mount", "clamp", "holder", "jig", "fixture", "adapter",
    "housing", "enclosure", "gear", "pulley", "coupler", "flange",
    "stand", "support", "hinge", "lever", "knob", "case", "base"
}

DECORATIVE_KEYWORDS = {
    "bust", "figurine", "sculpture", "statue", "vase", "ornament",
    "character", "art", "miniature", "display", "toy", "trophy", "mask"
}


def classify_intent(
    mesh_input: Any,
    filename_hint: str = "",
    confidence_threshold: float = 0.75
) -> Dict[str, Any]:
    """Classifies model intent into 'functional', 'decorative', or 'mixed'.

    :param mesh_input: File path (str) or trimesh.Trimesh object
    :param filename_hint: Optional filename or model label for semantic cues
    :param confidence_threshold: Confidence below which user confirmation is required (default 0.75)
    :return: Classification dict with class, confidence, profile_suggested, and evidence ledger
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
        if not filename_hint:
            filename_hint = os.path.basename(mesh_input)
    else:
        mesh = mesh_input

    evidence: List[Dict[str, Any]] = []
    functional_score = 0.0
    decorative_score = 0.0

    # 1. Feature Detection (Fasteners & Mating Faces)
    feat = detect_features(mesh)
    hole_count = feat.get("fastener_hole_count", 0)
    flat_count = feat.get("planar_face_count", 0)

    if hole_count > 0:
        weight = min(0.40, 0.20 + (hole_count * 0.05))
        functional_score += weight
        evidence.append({
            "signal": "fastener_holes",
            "polarity": "functional",
            "weight": round(weight, 3),
            "detail": f"{hole_count} standard fastener hole(s) detected"
        })

    if flat_count >= 2:
        weight = 0.25
        functional_score += weight
        evidence.append({
            "signal": "planar_mating_faces",
            "polarity": "functional",
            "weight": weight,
            "detail": f"{flat_count} distinct planar mating faces detected"
        })
    elif flat_count == 1:
        functional_score += 0.10
        evidence.append({
            "signal": "single_planar_base",
            "polarity": "neutral",
            "weight": 0.10,
            "detail": "1 planar base face detected"
        })
    else:
        decorative_score += 0.20
        evidence.append({
            "signal": "no_planar_faces",
            "polarity": "decorative",
            "weight": 0.20,
            "detail": "Zero planar faces; completely organic curved boundary"
        })

    # 2. Curvature Variance Analysis
    try:
        # Check angle distribution across adjacent faces
        angles = mesh.face_adjacency_angles
        if len(angles) > 0:
            std_angle = float(np.std(angles))
            mean_angle = float(np.mean(angles))
            
            # Prismatic CAD: has planar mating faces or sharp orthogonal right angles
            if flat_count >= 2:
                functional_score += 0.25
                evidence.append({
                    "signal": "prismatic_cad_topology",
                    "polarity": "functional",
                    "weight": 0.25,
                    "detail": "Prismatic CAD topology with planar dominance"
                })
            elif flat_count == 0 and hole_count == 0 and mean_angle > 0.05:
                # Organic curved mesh: zero planar faces and continuous non-zero facet curvature
                decorative_score += 0.35
                evidence.append({
                    "signal": "continuous_organic_curvature",
                    "polarity": "decorative",
                    "weight": 0.35,
                    "detail": "High continuous surface curvature with zero planar mating faces"
                })
    except Exception:
        pass

    # 3. Semantic Filename Hints
    if filename_hint:
        fn_lower = filename_hint.lower()
        matched_fn = [k for k in FUNCTIONAL_KEYWORDS if k in fn_lower]
        matched_dec = [k for k in DECORATIVE_KEYWORDS if k in fn_lower]

        if matched_fn:
            functional_score += 0.25
            evidence.append({
                "signal": "filename_functional_keyword",
                "polarity": "functional",
                "weight": 0.25,
                "detail": f"Matched functional keyword(s): {matched_fn}"
            })
        if matched_dec:
            decorative_score += 0.25
            evidence.append({
                "signal": "filename_decorative_keyword",
                "polarity": "decorative",
                "weight": 0.25,
                "detail": f"Matched decorative keyword(s): {matched_dec}"
            })

    # 4. Geometry Topology & Solidity Analysis
    bbox_vol = float(np.prod(mesh.extents)) if float(np.prod(mesh.extents)) > 0 else 1.0
    solidity_ratio = float(mesh.volume) / bbox_vol
    
    thick_stats = compute_thickness_field(mesh, num_samples=200)
    is_thin = thick_stats.get("is_thin_walled", False) or solidity_ratio < 0.20

    # Determine Geometry Category & Strategy Mode
    if is_thin and flat_count >= 1:
        geometry_category = "thin_walled_container"
        optimization_strategy_mode = "global_shell_tuning"
        suitability_verdict = (
            f"Model is a thin-walled shell / open structure ({round(solidity_ratio*100, 1)}% solidity). "
            "Regional modifier volumes are omitted to preserve open air cavities. "
            "Lightweight global shell parameters (2 walls, gyroid infill, rapid speed) will be applied."
        )
    elif hole_count > 0 or (flat_count >= 2 and solidity_ratio >= 0.20):
        geometry_category = "solid_functional_body"
        optimization_strategy_mode = "targeted_regional_reinforcement"
        suitability_verdict = (
            f"Model is a solid functional component ({round(solidity_ratio*100, 1)}% solidity) with distinct mechanical features. "
            "Targeted regional modifier volumes (fastener sleeves, bottleneck reinforcement, bulk core lightening) are beneficial."
        )
    elif decorative_score > functional_score:
        geometry_category = "decorative_organic"
        optimization_strategy_mode = "cosmetic_surface_priority"
        suitability_verdict = "Model is an organic decorative mesh. Cosmetic surface smoothing and fast sparse infill will be applied."
    else:
        geometry_category = "general_part"
        optimization_strategy_mode = "balanced_tuning"
        suitability_verdict = "Model is a standard structural part. Balanced global parameters applied."

    # Determine intent class and normalized confidence
    total_signal = functional_score + decorative_score
    if total_signal == 0:
        # Default fallback
        predicted_class = "functional"
        confidence = 0.50
        profile_suggested = "functional-structural"
    elif functional_score > 0 and decorative_score > 0 and abs(functional_score - decorative_score) < 0.20:
        predicted_class = "mixed"
        confidence = round(1.0 - (abs(functional_score - decorative_score) / max(0.01, total_signal)), 2)
        confidence = max(0.60, min(0.85, confidence))
        profile_suggested = "mixed"
    elif functional_score >= decorative_score:
        predicted_class = "functional"
        confidence = round(functional_score / max(0.01, total_signal), 2)
        confidence = min(0.98, max(0.55, confidence))
        profile_suggested = "functional-structural"
    else:
        predicted_class = "decorative"
        confidence = round(decorative_score / max(0.01, total_signal), 2)
        confidence = min(0.98, max(0.55, confidence))
        profile_suggested = "decorative-display"

    requires_confirmation = bool(confidence < confidence_threshold)

    return {
        "class": predicted_class,
        "confidence": confidence,
        "profile_suggested": profile_suggested,
        "requires_confirmation": requires_confirmation,
        "geometry_category": geometry_category,
        "optimization_strategy_mode": optimization_strategy_mode,
        "suitability_verdict": suitability_verdict,
        "solidity_ratio": round(solidity_ratio, 4),
        "functional_score": round(functional_score, 3),
        "decorative_score": round(decorative_score, 3),
        "evidence": evidence
    }
