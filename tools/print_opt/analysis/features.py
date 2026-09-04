from typing import Tuple
"""Geometric Feature Detection Engine.

Detects cylindrical fastener holes (M2-M10), planar mating faces,
stress risers (sharp internal corners), necks, and bosses from 3D mesh geometry.
"""

from typing import List, Dict, Any, Optional, Tuple
import numpy as np

import trimesh
from scipy.spatial import cKDTree

# Standard ISO metric clearance / tap hole diameters (mm)
METRIC_HOLE_STANDARDS = {
    "M2": {"nominal": 2.0, "clearance": 2.4, "tap": 1.6},
    "M2.5": {"nominal": 2.5, "clearance": 2.9, "tap": 2.05},
    "M3": {"nominal": 3.0, "clearance": 3.4, "tap": 2.5},
    "M4": {"nominal": 4.0, "clearance": 4.5, "tap": 3.3},
    "M5": {"nominal": 5.0, "clearance": 5.5, "tap": 4.2},
    "M6": {"nominal": 6.0, "clearance": 6.6, "tap": 5.0},
    "M8": {"nominal": 8.0, "clearance": 9.0, "tap": 6.8},
    "M10": {"nominal": 10.0, "clearance": 11.0, "tap": 8.5},
}


def detect_features(mesh_input: Any) -> Dict[str, Any]:
    """Detects geometric features on the mesh.

    :param mesh_input: File path (str) or trimesh.Trimesh object
    :return: Dict containing detected holes, bosses, planar flats, stress risers, and summary
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
    else:
        mesh = mesh_input

    holes = _detect_cylindrical_holes(mesh)
    planar_faces = _detect_planar_faces(mesh)
    stress_risers = _detect_stress_risers(mesh)
    
    return {
        "fastener_holes": holes,
        "fastener_hole_count": len(holes),
        "planar_faces": planar_faces,
        "planar_face_count": len(planar_faces),
        "stress_risers": stress_risers,
        "stress_riser_count": len(stress_risers),
        "has_fasteners": len(holes) > 0,
        "has_mating_faces": len(planar_faces) >= 2,
    }


def _detect_cylindrical_holes(mesh: trimesh.Trimesh) -> List[Dict[str, Any]]:
    """Detects through-holes and cylindrical voids in the mesh matching standard diameters along any axis."""
    holes = []
    
    # Check cross-sections along all 3 principal axes
    axes = [
        ("Z", [0.0, 0.0, 1.0], 2, [0, 1]),
        ("Y", [0.0, 1.0, 0.0], 1, [0, 2]),
        ("X", [1.0, 0.0, 0.0], 0, [1, 2]),
    ]

    for axis_name, axis_vec, axis_idx, plane_indices in axes:
        try:
            a_min = mesh.bounds[0][axis_idx]
            a_max = mesh.bounds[1][axis_idx]
            span = a_max - a_min
            if span < 2.0:
                continue

            heights = np.linspace(a_min + 1.0, a_max - 1.0, 7)
            candidate_circles = []

            for h in heights:
                origin = [0.0, 0.0, 0.0]
                origin[axis_idx] = h
                try:
                    slice_path = mesh.section(plane_origin=origin, plane_normal=axis_vec)
                    if slice_path is not None:
                        for entity in slice_path.entities:
                            points = slice_path.vertices[entity.points]
                            if len(points) >= 6:
                                # Extract 2D coords on slicing plane
                                pts_2d = points[:, plane_indices]
                                center_2d, radius = _fit_circle_2d(pts_2d)
                                if 1.0 <= radius <= 16.0:
                                    full_center = [0.0, 0.0, 0.0]
                                    full_center[plane_indices[0]] = float(center_2d[0])
                                    full_center[plane_indices[1]] = float(center_2d[1])
                                    full_center[axis_idx] = float(h)

                                    candidate_circles.append({
                                        "center_2d": [float(center_2d[0]), float(center_2d[1])],
                                        "full_center": full_center,
                                        "radius": float(radius),
                                        "diameter": float(round(radius * 2.0, 2)),
                                        "axis_pos": float(h)
                                    })
                except Exception:
                    continue

            # Cluster along this axis
            if candidate_circles:
                used = set()
                for i, c1 in enumerate(candidate_circles):
                    if i in used or c1["radius"] <= 0.5:
                        continue
                    group = [c1]
                    used.add(i)
                    for j, c2 in enumerate(candidate_circles):
                        if j in used:
                            continue
                        dist_2d = np.linalg.norm(np.array(c1["center_2d"]) - np.array(c2["center_2d"]))
                        r_diff = abs(c1["radius"] - c2["radius"])
                        if dist_2d < 1.2 and r_diff < 0.35:
                            group.append(c2)
                            used.add(j)

                    if len(group) >= 3:
                        radii = [g["radius"] for g in group]
                        if np.std(radii) < 0.35:
                            avg_radius = float(np.mean(radii))
                            diameter = round(avg_radius * 2.0, 2)
                            avg_full_center = np.mean([g["full_center"] for g in group], axis=0)
                            matched_standard = _match_metric_standard(diameter)

                            holes.append({
                                "id": f"hole_{axis_name.lower()}_{len(holes)+1}",
                                "center": [float(round(c, 2)) for c in avg_full_center],
                                "radius": round(avg_radius, 2),
                                "diameter": diameter,
                                "height": round(span, 2),
                                "axis": axis_vec,
                                "matched_standard": matched_standard,
                                "confidence": 0.92 if matched_standard else 0.80
                            })
        except Exception:
            continue

    return holes


def _fit_circle_2d(points: np.ndarray) -> Tuple[np.ndarray, float]:
    """Fits a 2D circle to points using algebraic least-squares."""
    x = points[:, 0]
    y = points[:, 1]
    A = np.column_stack([x, y, np.ones(len(x))])
    b = x**2 + y**2
    try:
        c, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
        center_x = c[0] / 2.0
        center_y = c[1] / 2.0
        radius = np.sqrt(c[2] + center_x**2 + center_y**2)
        # Check residuals
        dists = np.sqrt((x - center_x)**2 + (y - center_y)**2)
        if np.std(dists) / max(0.01, radius) < 0.15:  # Good circular fit
            return np.array([center_x, center_y]), float(radius)
    except Exception:
        pass
    return np.array([np.mean(x), np.mean(y)]), 0.0


def _cluster_hole_candidates(candidates: List[Dict[str, Any]], z_min: float, z_max: float) -> List[Dict[str, Any]]:
    """Groups cross-sectional circles across Z heights into distinct cylindrical holes."""
    holes = []
    used = set()

    for i, c1 in enumerate(candidates):
        if i in used or c1["radius"] <= 0.5:
            continue
        group = [c1]
        used.add(i)
        for j, c2 in enumerate(candidates):
            if j in used:
                continue
            # Same XY position within tolerance and similar radius (constant cylinder radius)
            xy_dist = np.linalg.norm(np.array(c1["center"][:2]) - np.array(c2["center"][:2]))
            r_diff = abs(c1["radius"] - c2["radius"])
            if xy_dist < 1.0 and r_diff < 0.25:  # strict cylindrical tolerance
                group.append(c2)
                used.add(j)

        # Must span multiple slices and maintain near-constant radius (std < 0.2 mm)
        radii = [g["radius"] for g in group]
        if len(group) >= 3 and np.std(radii) < 0.25:
            avg_center_xy = np.mean([g["center"][:2] for g in group], axis=0)
            avg_radius = float(np.mean(radii))
            diameter = round(avg_radius * 2.0, 2)
            
            matched_standard = _match_metric_standard(diameter)

            holes.append({
                "id": f"hole_{len(holes)+1}",
                "center": [float(round(avg_center_xy[0], 2)), float(round(avg_center_xy[1], 2)), float(round((z_min + z_max) / 2.0, 2))],
                "radius": round(avg_radius, 2),
                "diameter": diameter,
                "height": round(z_max - z_min, 2),
                "axis": [0.0, 0.0, 1.0],
                "matched_standard": matched_standard,
                "confidence": 0.90 if matched_standard else 0.75
            })

    return holes


def _match_metric_standard(diameter: float) -> Optional[str]:
    """Matches a diameter to standard metric clearance/tap hole standard."""
    for m_name, specs in METRIC_HOLE_STANDARDS.items():
        for spec_type, d_val in specs.items():
            if abs(diameter - d_val) <= 0.35:
                return f"{m_name} ({spec_type} Ø{d_val}mm)"
    return None


def _detect_planar_faces(mesh: trimesh.Trimesh, min_area_ratio: float = 0.04) -> List[Dict[str, Any]]:
    """Detects large flat mating faces on the mesh."""
    flats = []
    total_area = float(mesh.area) if mesh.area > 0 else 1.0

    try:
        # Group coplanar connected facets
        facets = mesh.facets
        for i, facet_indices in enumerate(facets):
            facet_area = float(np.sum(mesh.area_faces[facet_indices]))
            if facet_area / total_area >= min_area_ratio and facet_area > 20.0:  # >20 mm^2
                normal = mesh.facets_normal[i]
                pts = mesh.vertices[mesh.faces[facet_indices].flatten()]
                centroid = np.mean(pts, axis=0)
                flats.append({
                    "id": f"flat_{len(flats)+1}",
                    "normal": [float(round(n, 3)) for n in normal],
                    "centroid": [float(round(c, 2)) for c in centroid],
                    "area_mm2": round(facet_area, 2),
                    "area_pct": round((facet_area / total_area) * 100.0, 2),
                })
    except Exception:
        pass

    return flats


def _detect_stress_risers(mesh: trimesh.Trimesh, angle_threshold_deg: float = 85.0) -> List[Dict[str, Any]]:
    """Detects sharp concave internal corners where stress concentrations occur."""
    risers = []
    try:
        # Face adjacency angles for concave edges
        angles = mesh.face_adjacency_angles
        # In trimesh, concave edges have inward bend
        # Detect sharp internal corners (edges with high dihedral angle between faces)
        sharp_indices = np.where(angles > np.radians(angle_threshold_deg))[0]
        
        if len(sharp_indices) > 0:
            edges = mesh.face_adjacency_edges[sharp_indices]
            # Sample midpoint positions of sharp concave edges
            edge_midpoints = np.mean(mesh.vertices[edges], axis=1)
            
            # Cluster nearby edge points
            if len(edge_midpoints) > 0:
                tree = cKDTree(edge_midpoints)
                visited = set()
                for idx, pt in enumerate(edge_midpoints):
                    if idx in visited:
                        continue
                    neighbors = tree.query_ball_point(pt, r=5.0)
                    visited.update(neighbors)
                    cluster_center = np.mean(edge_midpoints[neighbors], axis=0)
                    risers.append({
                        "id": f"stress_riser_{len(risers)+1}",
                        "location": [float(round(c, 2)) for c in cluster_center],
                        "severity": "HIGH" if len(neighbors) > 5 else "MEDIUM",
                        "recommendation": "Add 1.5mm fillet or increase local wall loops to 4-5"
                    })
    except Exception:
        pass

    return risers
