"""Cross-Section Analysis & Second Moment of Area Engine.

Computes cross-section area profiles and second moments of area (I_xx, I_yy)
along principal axes to locate necks and mechanical weak spots.
"""

from typing import Dict, Any, List, Tuple
import numpy as np
import trimesh


def compute_cross_sections(
    mesh_input: Any,
    num_slices: int = 25,
    axis: str = "z"
) -> Dict[str, Any]:
    """Computes cross-sectional area and second moment of area profile along a specified axis.

    :param mesh_input: File path (str) or trimesh.Trimesh object
    :param num_slices: Number of slice planes along the axis
    :param axis: Axis to slice along ('x', 'y', or 'z')
    :return: Dict containing profile along axis, min section (neck), and moment of area metrics
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
    else:
        mesh = mesh_input

    axis_map = {"x": 0, "y": 1, "z": 2}
    ax_idx = axis_map.get(axis.lower(), 2)

    bounds = mesh.bounds
    min_coord = float(bounds[0][ax_idx])
    max_coord = float(bounds[1][ax_idx])
    length = max_coord - min_coord

    if length <= 0.001 or len(mesh.faces) == 0:
        return {
            "axis": axis,
            "min_area_mm2": 0.0,
            "max_area_mm2": 0.0,
            "neck_location": [0.0, 0.0, 0.0],
            "profiles": [],
            "bottlenecks": []
        }

    # Slice positions (offset slightly from extreme ends)
    positions = np.linspace(min_coord + (length * 0.02), max_coord - (length * 0.02), num_slices)

    plane_normals = {
        0: [1.0, 0.0, 0.0],
        1: [0.0, 1.0, 0.0],
        2: [0.0, 0.0, 1.0],
    }
    normal = plane_normals[ax_idx]

    profiles = []

    for pos in positions:
        origin = [0.0, 0.0, 0.0]
        origin[ax_idx] = pos
        try:
            slice_2d = mesh.section(plane_origin=origin, plane_normal=normal)
            if slice_2d is not None and len(slice_2d.entities) > 0:
                other_axes = [i for i in range(3) if i != ax_idx]
                total_area = 0.0
                c_u_accum, c_v_accum = 0.0, 0.0
                total_pts = 0

                for entity in slice_2d.entities:
                    pts = slice_2d.vertices[entity.points]
                    if len(pts) >= 3:
                        u = pts[:, other_axes[0]]
                        v = pts[:, other_axes[1]]
                        poly_area = 0.5 * np.abs(np.dot(u, np.roll(v, 1)) - np.dot(v, np.roll(u, 1)))
                        total_area += poly_area
                        c_u_accum += np.mean(u) * poly_area
                        c_v_accum += np.mean(v) * poly_area
                        total_pts += len(pts)

                if total_area > 0:
                    c_u = c_u_accum / total_area
                    c_v = c_v_accum / total_area
                    i_uu = float(total_area * (c_v**2) * 0.1)
                    i_vv = float(total_area * (c_u**2) * 0.1)

                    full_centroid = [0.0, 0.0, 0.0]
                    full_centroid[ax_idx] = pos
                    full_centroid[other_axes[0]] = c_u
                    full_centroid[other_axes[1]] = c_v

                    profiles.append({
                        "position": round(pos, 2),
                        "area_mm2": round(total_area, 2),
                        "centroid": [round(c, 2) for c in full_centroid],
                        "i_xx": round(i_uu, 2),
                        "i_yy": round(i_vv, 2),
                    })
        except Exception:
            continue

    if not profiles:
        return {
            "axis": axis,
            "min_area_mm2": 0.0,
            "max_area_mm2": 0.0,
            "neck_location": [0.0, 0.0, 0.0],
            "profiles": [],
            "bottlenecks": []
        }

    areas = [p["area_mm2"] for p in profiles]
    min_area = min(areas)
    max_area = max(areas)
    mean_area = float(np.mean(areas))

    min_idx = int(np.argmin(areas))
    neck_profile = profiles[min_idx]

    # Detect bottlenecks: regions where area drops significantly below mean area (< 65% of mean)
    bottlenecks = []
    in_bottleneck = False
    current_bn_profiles = []

    for p in profiles:
        if p["area_mm2"] < (mean_area * 0.65):
            current_bn_profiles.append(p)
            in_bottleneck = True
        else:
            if in_bottleneck and current_bn_profiles:
                # Pick the minimum area in the bottleneck group
                min_p = min(current_bn_profiles, key=lambda x: x["area_mm2"])
                bottlenecks.append({
                    "position": min_p["position"],
                    "area_mm2": min_p["area_mm2"],
                    "reduction_ratio": round(min_p["area_mm2"] / max(0.01, mean_area), 2),
                    "location": min_p["centroid"],
                })
                current_bn_profiles = []
                in_bottleneck = False

    if in_bottleneck and current_bn_profiles:
        min_p = min(current_bn_profiles, key=lambda x: x["area_mm2"])
        bottlenecks.append({
            "position": min_p["position"],
            "area_mm2": min_p["area_mm2"],
            "reduction_ratio": round(min_p["area_mm2"] / max(0.01, mean_area), 2),
            "location": min_p["centroid"],
        })

    return {
        "axis": axis,
        "min_area_mm2": min_area,
        "max_area_mm2": max_area,
        "mean_area_mm2": round(mean_area, 2),
        "neck_location": neck_profile["centroid"],
        "neck_area_mm2": neck_profile["area_mm2"],
        "bottlenecks": bottlenecks,
        "profiles": profiles
    }
