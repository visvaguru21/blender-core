"""Overhang & Support Area Analysis.

Analyzes mesh facet normals against the print build direction (Z)
to calculate overhang areas, critical support regions, and surface quality impact.
"""

from typing import Dict, Any, Tuple
import numpy as np
import trimesh


def analyze_overhangs(
    mesh_input: Any,
    critical_angle_deg: float = 45.0,
    build_direction: Tuple[float, float, float] = (0.0, 0.0, 1.0)
) -> Dict[str, Any]:
    """Analyzes face normals relative to the build plate direction.

    :param mesh_input: File path (str) or trimesh.Trimesh object
    :param critical_angle_deg: Angle in degrees beyond which support is required (standard: 45°)
    :param build_direction: Print build vector (default [0, 0, 1])
    :return: Dict containing overhang area, percent of total surface, and critical face indices
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
    else:
        mesh = mesh_input

    if len(mesh.faces) == 0:
        return {
            "total_area_mm2": 0.0,
            "overhang_area_mm2": 0.0,
            "overhang_ratio": 0.0,
            "bridge_area_mm2": 0.0,
            "support_needed": False,
        }

    total_area = float(mesh.area) if mesh.area > 0 else 1.0
    normals = mesh.face_normals
    face_areas = mesh.area_faces

    # Dot product of face normals with downward vector (0, 0, -1)
    down_vector = -np.array(build_direction, dtype=float)
    down_vector = down_vector / np.linalg.norm(down_vector)

    cos_angles = np.dot(normals, down_vector)
    # Angle with downward vector: 0 deg = completely downward facing (horizontal ceiling), 90 deg = vertical
    angles_deg = np.degrees(np.arccos(np.clip(cos_angles, -1.0, 1.0)))

    # Overhang is critical if angle < (90 - critical_angle) => faces facing significantly downwards
    # E.g. for 45 deg limit, faces with angle < 45 deg from downward vector require support
    support_threshold = 90.0 - critical_angle_deg
    overhang_mask = angles_deg < (90.0 - critical_angle_deg + 1e-4)

    # Completely downward horizontal faces (bridge / flat ceilings)
    bridge_mask = angles_deg < 5.0

    overhang_area = float(np.sum(face_areas[overhang_mask]))
    bridge_area = float(np.sum(face_areas[bridge_mask]))

    overhang_ratio = overhang_area / total_area

    return {
        "total_area_mm2": round(total_area, 2),
        "overhang_area_mm2": round(overhang_area, 2),
        "overhang_ratio": round(overhang_ratio, 4),
        "overhang_pct": round(overhang_ratio * 100.0, 2),
        "bridge_area_mm2": round(bridge_area, 2),
        "critical_angle_deg": critical_angle_deg,
        "support_needed": bool(overhang_area > 15.0),
        "overhang_face_count": int(np.sum(overhang_mask)),
    }
