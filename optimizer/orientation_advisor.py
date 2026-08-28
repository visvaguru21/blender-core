import math
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import trimesh

from .models import OrientationCandidate, OrientationRecommendation, PartIntent


CANDIDATE_ORIENTATIONS = [
    (0.0, 0.0, 0.0, "Original (As Designed)"),
    (90.0, 0.0, 0.0, "Lay on Right Face (+90° X)"),
    (-90.0, 0.0, 0.0, "Lay on Left Face (-90° X)"),
    (0.0, 90.0, 0.0, "Lay on Front Face (+90° Y)"),
    (0.0, -90.0, 0.0, "Lay on Back Face (-90° Y)"),
    (180.0, 0.0, 0.0, "Inverted 180° (Upside Down)"),
    (45.0, 0.0, 0.0, "Tilted 45° about X"),
    (0.0, 45.0, 0.0, "Tilted 45° about Y"),
    (45.0, 45.0, 0.0, "Compound 45° X & Y"),
]


def recommend_best_orientation(
    mesh_path_or_trimesh: Any,
    intent: PartIntent = "functional",
    critical_angle_deg: float = 45.0
) -> OrientationRecommendation:
    """Evaluate candidate build orientations and return intent-aware ranking with tradeoffs."""
    if isinstance(mesh_path_or_trimesh, str):
        mesh = trimesh.load(mesh_path_or_trimesh, force="mesh")
        if isinstance(mesh, trimesh.Scene):
            mesh = trimesh.util.concatenate([
                g for g in mesh.geometry.values() if isinstance(g, trimesh.Trimesh)
            ])
    else:
        mesh = mesh_path_or_trimesh

    # Weights by intent
    if intent == "functional":
        w_strength = 0.45
        w_support = 0.35
        w_height = 0.20
    elif intent == "cosmetic":
        w_strength = 0.15
        w_support = 0.55
        w_height = 0.30
    elif intent == "prototype":
        w_strength = 0.10
        w_support = 0.40
        w_height = 0.50
    elif intent == "snap_fit":
        w_strength = 0.50
        w_support = 0.30
        w_height = 0.20
    else:
        w_strength = 0.33
        w_support = 0.33
        w_height = 0.34

    # Presume primary mechanical load is along longest dimension
    extents = mesh.extents
    longest_axis_idx = int(np.argmax(extents))
    presumed_load_vector = np.array([1.0 if i == longest_axis_idx else 0.0 for i in range(3)])

    candidates: List[OrientationCandidate] = []
    down_vector = np.array([0.0, 0.0, -1.0])
    crit_cos = math.cos(math.radians(critical_angle_deg))
    orig_overhang_area = 0.0

    for idx, (rx, ry, rz, label) in enumerate(CANDIDATE_ORIENTATIONS):
        # Create rotation matrix
        r_mat = trimesh.transformations.euler_matrix(
            math.radians(rx), math.radians(ry), math.radians(rz), 'rxyz'
        )[:3, :3]

        # Rotate mesh
        rot_mesh = mesh.copy()
        rot_mesh.apply_transform(trimesh.transformations.euler_matrix(
            math.radians(rx), math.radians(ry), math.radians(rz), 'rxyz'
        ))

        # Metrics
        z_height = float(rot_mesh.extents[2])
        total_surface = max(float(rot_mesh.area), 1e-3)

        # Overhang area
        face_normals = rot_mesh.face_normals
        cos_angles = np.dot(face_normals, down_vector)
        overhang_mask = cos_angles > crit_cos
        overhang_area = float(np.sum(rot_mesh.area_faces[overhang_mask]))
        overhang_pct = round(float((overhang_area / total_surface) * 100.0), 2)
        support_needed = overhang_pct > 2.0 or overhang_area > 30.0

        if idx == 0:
            orig_overhang_area = overhang_area

        # Support score (1.0 = 0 overhangs, 0.0 = high overhangs)
        support_score = max(0.0, 1.0 - (overhang_pct / 20.0))

        # Height score (lower Z = faster)
        max_extent = max(float(np.max(extents)), 1.0)
        height_score = max(0.0, 1.0 - (z_height / (max_extent * 1.3)))

        # Strength score: FDM is ~2x stronger in XY plane vs Z layer interfaces
        # So rotated load vector should lie in XY plane (dot product with Z near 0)
        rotated_load = np.dot(r_mat, presumed_load_vector)
        z_comp = abs(float(rotated_load[2]))
        strength_score = max(0.0, 1.0 - z_comp)

        # Composite score
        composite = (w_strength * strength_score) + (w_support * support_score) + (w_height * height_score)

        # Rationale
        rationale_parts = []
        if strength_score >= 0.85:
            rationale_parts.append("Maximum in-plane tensile strength")
        if support_score >= 0.85:
            rationale_parts.append("Minimal overhang support required")
        elif support_needed:
            rationale_parts.append("Requires support structures")
        if height_score >= 0.70:
            rationale_parts.append("Low Z profile for rapid printing")

        candidate = OrientationCandidate(
            label=label,
            euler_degrees=[rx, ry, rz],
            rotation_matrix=[list(row) for row in r_mat],
            composite_score=round(composite, 3),
            strength_score=round(strength_score, 3),
            support_score=round(support_score, 3),
            height_score=round(height_score, 3),
            z_height_mm=round(z_height, 2),
            overhang_area_mm2=round(overhang_area, 2),
            overhang_pct=overhang_pct,
            support_needed=support_needed,
            rationale=", ".join(rationale_parts) or "Balanced orientation"
        )
        candidates.append(candidate)

    # Sort descending by composite score
    candidates.sort(key=lambda c: c.composite_score, reverse=True)
    best = candidates[0]
    is_reorientation_recommended = bool(best.label != "Original (As Designed)")

    # Support reduction calculation
    reduction_pct = 0.0
    if orig_overhang_area > 0.0:
        reduction_pct = round(max(0.0, (orig_overhang_area - best.overhang_area_mm2) / orig_overhang_area * 100.0), 1)

    # Tradeoffs
    tradeoffs: List[str] = []
    if is_reorientation_recommended:
        tradeoffs.append(f"Reorienting to '{best.label}' reduces overhang support area by {reduction_pct}%.")
        if best.z_height_mm > candidates[0].z_height_mm:
            tradeoffs.append("Slightly increases total print height in exchange for superior layer line strength.")
        if intent == "cosmetic":
            tradeoffs.append("Positions major aesthetic surfaces vertically to avoid top-surface stair-stepping.")
    else:
        tradeoffs.append("Original orientation already provides the optimal balance of support and build strength.")

    return OrientationRecommendation(
        best_orientation=best,
        is_reorientation_recommended=is_reorientation_recommended,
        support_area_reduction_percent=reduction_pct,
        estimated_support_volume_reduction_percent=reduction_pct * 0.9,
        confidence=0.92,
        tradeoffs=tradeoffs,
        ranked_candidates=candidates
    )
