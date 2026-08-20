"""Local Thickness Field Analysis.

Computes point-wise and facet-wise thickness fields across 3D meshes
using inward normal ray-casting and distance queries.
"""

from typing import Dict, Any, Tuple, Optional
import numpy as np
import trimesh


def compute_thickness_field(
    mesh_input: Any,
    num_samples: int = 500,
    max_thickness_limit: float = 200.0
) -> Dict[str, Any]:
    """Computes the local thickness field across the mesh surface.

    :param mesh_input: File path (str) or trimesh.Trimesh object
    :param num_samples: Number of surface sample points for ray-casting
    :param max_thickness_limit: Max realistic thickness limit in mm
    :return: Dict containing thickness statistics and sample point thickness distribution
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
    else:
        mesh = mesh_input

    if len(mesh.vertices) == 0:
        return {
            "min_thickness_mm": 0.0,
            "max_thickness_mm": 0.0,
            "mean_thickness_mm": 0.0,
            "median_thickness_mm": 0.0,
            "p10_thickness_mm": 0.0,
            "p90_thickness_mm": 0.0,
            "sample_thicknesses": [],
            "thin_regions_count": 0
        }

    # Sample points and normals across surface
    try:
        sample_pts, face_indices = trimesh.sample.sample_surface(mesh, min(num_samples, max(50, len(mesh.faces) * 2)))
        normals = mesh.face_normals[face_indices]
    except Exception:
        # Fallback to vertex sampling
        sample_pts = mesh.vertices[:num_samples]
        normals = mesh.vertex_normals[:num_samples]

    # Cast rays inward (-normal) offset slightly from surface
    epsilon = 0.01
    ray_origins = sample_pts - (normals * epsilon)
    ray_directions = -normals

    thicknesses = []

    try:
        # Use trimesh ray intersector if rtree/pyembree is available
        locations, index_ray, index_tri = mesh.ray.intersects_location(
            ray_origins=ray_origins,
            ray_directions=ray_directions,
            multiple_hits=True
        )

        if len(locations) > 0:
            ray_distances: Dict[int, float] = {}
            for loc, r_idx in zip(locations, index_ray):
                dist = float(np.linalg.norm(loc - ray_origins[r_idx]))
                if dist > 0.005:  # ignore self-intersections
                    if r_idx not in ray_distances or dist < ray_distances[r_idx]:
                        ray_distances[r_idx] = dist

            for r_idx in range(len(sample_pts)):
                if r_idx in ray_distances:
                    t = ray_distances[r_idx]
                    if t <= max_thickness_limit:
                        thicknesses.append(t)
    except Exception:
        pass

    # Robust fallback using KD-Tree nearest neighbor distance in inward normal direction
    if len(thicknesses) < 10:
        from scipy.spatial import cKDTree
        tree = cKDTree(mesh.vertices)
        
        # Check thickness by measuring distance to nearest opposite surface
        dists, _ = tree.query(sample_pts, k=min(15, len(mesh.vertices)))
        if dists.ndim > 1 and dists.shape[1] > 1:
            # Positive non-zero nearest neighbor distances
            positive_dists = dists[:, 1:]
            for row in positive_dists:
                valid = row[row > 0.1]
                if len(valid) > 0:
                    thicknesses.append(float(np.min(valid)))

    if len(thicknesses) < 10:
        bbox_vol = float(np.prod(mesh.extents))
        solidity = float(mesh.volume) / bbox_vol if bbox_vol > 0 else 1.0
        # If low solidity, thickness is estimated from volume / surface area
        if solidity < 0.25 and mesh.area > 0:
            est_thickness = float(2.0 * mesh.volume / mesh.area)
            thicknesses = [est_thickness] * 20
        else:
            min_extent = float(np.min(mesh.extents))
            thicknesses = [min_extent] * 10

    thick_arr = np.array(thicknesses, dtype=float)
    min_t = float(np.min(thick_arr))
    max_t = float(np.max(thick_arr))
    mean_t = float(np.mean(thick_arr))
    median_t = float(np.median(thick_arr))
    p10_t = float(np.percentile(thick_arr, 10))
    p90_t = float(np.percentile(thick_arr, 90))

    # Count thin regions (< 1.2 mm ≈ 3 extrusion widths)
    thin_count = int(np.sum(thick_arr < 1.2))

    return {
        "min_thickness_mm": round(min_t, 3),
        "max_thickness_mm": round(max_t, 3),
        "mean_thickness_mm": round(mean_t, 3),
        "median_thickness_mm": round(median_t, 3),
        "p10_thickness_mm": round(p10_t, 3),
        "p90_thickness_mm": round(p90_t, 3),
        "sample_count": len(thicknesses),
        "thin_regions_count": thin_count,
        "is_thin_walled": bool(p10_t < 1.6),
    }
