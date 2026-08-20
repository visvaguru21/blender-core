"""Build Orientation Optimizer.

Scores candidate 3D print build orientations based on load-axis alignment,
minimal support generation, and Z-height print duration.
"""

from typing import List, Dict, Any, Tuple
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

from tools.print_opt.analysis.overhangs import analyze_overhangs


CANDIDATE_EULER_ANGLES = [
    (0.0, 0.0, 0.0, "As-is (Original)"),
    (90.0, 0.0, 0.0, "+90° about X"),
    (-90.0, 0.0, 0.0, "-90° about X"),
    (0.0, 90.0, 0.0, "+90° about Y"),
    (0.0, -90.0, 0.0, "-90° about Y"),
    (180.0, 0.0, 0.0, "180° Inverted about X"),
]


def score_orientations(
    mesh_input: Any,
    intent_profile: str = "functional-structural",
    presumed_load_axis: str = "auto"
) -> Dict[str, Any]:
    """Evaluates and ranks candidate build orientations for 3D printing.

    :param mesh_input: File path (str) or trimesh.Trimesh object
    :param intent_profile: Optimization profile (e.g. 'functional-structural', 'decorative-display')
    :param presumed_load_axis: 'auto', 'x', 'y', or 'z' (axis along which mechanical tension/bending acts)
    :return: Dict with ranked candidate orientations, best candidate, and score breakdowns
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
    else:
        mesh = mesh_input

    # Weights by intent profile
    is_functional = "functional" in intent_profile.lower()
    w_strength = 0.50 if is_functional else 0.10
    w_support = 0.30 if is_functional else 0.50
    w_height = 0.20 if is_functional else 0.40

    candidates = []

    # If auto, deduce primary structural axis (longest dimension or principal inertia axis)
    extents = mesh.extents
    if presumed_load_axis == "auto":
        longest_idx = int(np.argmax(extents))
        presumed_load_vector = [1.0 if i == longest_idx else 0.0 for i in range(3)]
    else:
        axis_map = {"x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0], "z": [0.0, 0.0, 1.0]}
        presumed_load_vector = axis_map.get(presumed_load_axis.lower(), [0.0, 0.0, 1.0])

    for rx, ry, rz, label in CANDIDATE_EULER_ANGLES:
        # Create rotated mesh copy
        rot = Rotation.from_euler("xyz", [rx, ry, rz], degrees=True)
        rot_mat = rot.as_matrix()
        
        rot_mesh = mesh.copy()
        rot_mesh.apply_transform(trimesh.transformations.euler_matrix(np.radians(rx), np.radians(ry), np.radians(rz), 'rxyz'))

        # 1. Height & bounding box
        z_height = float(rot_mesh.extents[2])
        base_area = float(rot_mesh.extents[0] * rot_mesh.extents[1])

        # 2. Support overhang analysis
        overhang_stats = analyze_overhangs(rot_mesh, critical_angle_deg=45.0)
        overhang_area = overhang_stats["overhang_area_mm2"]
        overhang_ratio = overhang_stats["overhang_ratio"]

        # Support score: 1.0 = zero support needed, 0.0 = high support
        support_score = float(max(0.0, 1.0 - (overhang_ratio * 3.0)))

        # Height score: lower Z height = faster print (relative to max extent)
        max_dim = float(np.max(extents)) if np.max(extents) > 0 else 1.0
        height_score = float(max(0.0, 1.0 - (z_height / (max_dim * 1.2))))

        # 3. Strength score: In FDM, layer lines perpendicular to Z have high shear/delamination risk.
        # Tensile load along XY in-plane is 2x stronger than along Z build axis.
        # So load vector should lie in XY plane (dot product with [0,0,1] near 0).
        rotated_load_vec = np.dot(rot_mat, presumed_load_vector)
        z_component = abs(float(rotated_load_vec[2]))
        # 1.0 = load vector entirely in XY plane; 0.0 = load vector perfectly aligned with weak Z layer lines
        strength_score = float(1.0 - z_component)

        # Composite utility score
        composite_score = (w_strength * strength_score) + (w_support * support_score) + (w_height * height_score)

        candidates.append({
            "label": label,
            "euler_degrees": [rx, ry, rz],
            "rotation_matrix": [list(row) for row in rot_mat],
            "composite_score": round(composite_score, 3),
            "strength_score": round(strength_score, 3),
            "support_score": round(support_score, 3),
            "height_score": round(height_score, 3),
            "z_height_mm": round(z_height, 2),
            "overhang_area_mm2": round(overhang_area, 2),
            "overhang_pct": round(overhang_stats["overhang_pct"], 1),
            "support_needed": overhang_stats["support_needed"],
            "rationale": _generate_orientation_rationale(strength_score, support_score, height_score, is_functional)
        })

    # Sort descending by composite score
    candidates.sort(key=lambda x: x["composite_score"], reverse=True)
    best_candidate = candidates[0]

    return {
        "best_orientation": best_candidate,
        "is_reorientation_recommended": bool(best_candidate["label"] != "As-is (Original)"),
        "ranked_candidates": candidates,
        "applied_weights": {
            "w_strength": w_strength,
            "w_support": w_support,
            "w_height": w_height
        }
    }


def _generate_orientation_rationale(strength_s: float, support_s: float, height_s: float, is_functional: bool) -> str:
    parts = []
    if is_functional:
        if strength_s >= 0.85:
            parts.append("Load axis aligned with XY plane (max layer tensile strength)")
        else:
            parts.append("Moderate layer line alignment")
    if support_s >= 0.80:
        parts.append("minimal overhang support")
    else:
        parts.append("requires support material")
    if height_s >= 0.70:
        parts.append("low Z profile for fast layer deposition")
    return ", ".join(parts).capitalize()
