"""
Geometric Similarity & Distance Metrics for Reinforcement Learning and 3D Reconstruction.

Provides vectorized Chamfer Distance, Voxel IoU, and uniform mesh surface sampling
for continuous reward shaping against target reference geometries.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple, Union
import numpy as np

try:
    from scipy.spatial import cKDTree
    _HAS_SCIPY = True
except ImportError:
    _HAS_SCIPY = False


def sample_mesh_surface(
    vertices: np.ndarray,
    faces: np.ndarray,
    num_samples: int = 2048,
    seed: Optional[int] = None,
) -> np.ndarray:
    """
    Uniformly samples points across the triangular surface of a 3D mesh,
    weighted proportionally by face area.

    Parameters:
        vertices: (N, 3) vertex coordinates.
        faces: (M, 3) face vertex indices.
        num_samples: Number of surface points to generate.
        seed: Optional RNG seed for reproducibility.

    Returns:
        (num_samples, 3) array of sampled coordinates on the mesh surface.
    """
    v = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int64)

    if len(v) == 0 or len(f) == 0:
        return np.zeros((num_samples, 3), dtype=np.float64)

    rng = np.random.default_rng(seed)

    # 1. Compute face areas
    v0 = v[f[:, 0]]
    v1 = v[f[:, 1]]
    v2 = v[f[:, 2]]
    cross = np.cross(v1 - v0, v2 - v0)
    face_areas = 0.5 * np.linalg.norm(cross, axis=1)
    total_area = np.sum(face_areas)

    if total_area <= 1e-12:
        # Fallback for degenerate meshes
        probs = np.ones(len(f)) / len(f)
    else:
        probs = face_areas / total_area

    # 2. Select faces weighted by area
    face_indices = rng.choice(len(f), size=num_samples, p=probs)
    selected_v0 = v0[face_indices]
    selected_v1 = v1[face_indices]
    selected_v2 = v2[face_indices]

    # 3. Sample barycentric coordinates uniformly
    # u = 1 - sqrt(r1), v = sqrt(r1)*(1 - r2), w = sqrt(r1)*r2
    r1 = rng.uniform(0.0, 1.0, size=(num_samples, 1))
    r2 = rng.uniform(0.0, 1.0, size=(num_samples, 1))
    sqrt_r1 = np.sqrt(r1)

    u = 1.0 - sqrt_r1
    v_coord = sqrt_r1 * (1.0 - r2)
    w_coord = sqrt_r1 * r2

    sampled_points = (u * selected_v0) + (v_coord * selected_v1) + (w_coord * selected_v2)
    return sampled_points


def calculate_chamfer_distance(
    p1: np.ndarray,
    p2: np.ndarray,
    direction: str = "symmetric",
    squared: bool = False,
) -> float:
    """
    Computes the Chamfer Distance between two 3D point clouds.

    Parameters:
        p1: (N, 3) point cloud.
        p2: (M, 3) point cloud.
        direction: 'symmetric' (d(p1,p2) + d(p2,p1)), 'forward' (d(p1,p2)), or 'backward' (d(p2,p1)).
        squared: If True, returns mean squared Euclidean distance, else mean Euclidean distance.

    Returns:
        Scalar Chamfer distance.
    """
    p1 = np.asarray(p1, dtype=np.float64)
    p2 = np.asarray(p2, dtype=np.float64)

    if len(p1) == 0 or len(p2) == 0:
        return float("inf")

    if _HAS_SCIPY:
        tree2 = cKDTree(p2)
        dist1, _ = tree2.query(p1)
        tree1 = cKDTree(p1)
        dist2, _ = tree1.query(p2)
    else:
        # Vectorized chunked NumPy fallback when SciPy is not present
        # To avoid memory overflow on large point clouds, compute in chunks of 500
        chunk_size = 500
        dist1_list = []
        for i in range(0, len(p1), chunk_size):
            chunk = p1[i : i + chunk_size]
            diff = chunk[:, np.newaxis, :] - p2[np.newaxis, :, :]
            dists = np.min(np.linalg.norm(diff, axis=2), axis=1)
            dist1_list.append(dists)
        dist1 = np.concatenate(dist1_list)

        dist2_list = []
        for i in range(0, len(p2), chunk_size):
            chunk = p2[i : i + chunk_size]
            diff = chunk[:, np.newaxis, :] - p1[np.newaxis, :, :]
            dists = np.min(np.linalg.norm(diff, axis=2), axis=1)
            dist2_list.append(dists)
        dist2 = np.concatenate(dist2_list)

    if squared:
        dist1 = dist1 ** 2
        dist2 = dist2 ** 2

    d_forward = float(np.mean(dist1))
    d_backward = float(np.mean(dist2))

    if direction == "forward":
        return d_forward
    elif direction == "backward":
        return d_backward
    else:
        return d_forward + d_backward


def calculate_voxel_iou(
    points1: np.ndarray,
    points2: np.ndarray,
    resolution: int = 32,
    padding: float = 0.05,
) -> float:
    """
    Computes 3D Voxel Intersection-over-Union (IoU) between two point clouds / meshes.
    Normalizes both geometries into a shared canonical bounding volume [0, 1]^3.

    Parameters:
        points1: (N, 3) point cloud or vertices for candidate.
        points2: (M, 3) point cloud or vertices for target reference.
        resolution: Grid resolution per axis (e.g. 32 creates a 32x32x32 voxel grid).
        padding: Relative bounding box padding to avoid boundary clipping.

    Returns:
        Scalar IoU in [0.0, 1.0].
    """
    p1 = np.asarray(points1, dtype=np.float64)
    p2 = np.asarray(points2, dtype=np.float64)

    if len(p1) == 0 or len(p2) == 0:
        return 0.0

    # 1. Compute unified bounding box
    all_pts = np.vstack([p1, p2])
    min_pt = np.min(all_pts, axis=0)
    max_pt = np.max(all_pts, axis=0)
    extent = max_pt - min_pt
    max_extent = max(np.max(extent), 1e-6)

    # Pad bounding box
    min_bound = min_pt - (max_extent * padding)
    scale = max_extent * (1.0 + 2.0 * padding)

    # 2. Normalize points into [0, resolution - 1]
    norm1 = np.clip((p1 - min_bound) / scale, 0.0, 1.0) * (resolution - 1)
    norm2 = np.clip((p2 - min_bound) / scale, 0.0, 1.0) * (resolution - 1)

    vox1 = np.round(norm1).astype(np.int32)
    vox2 = np.round(norm2).astype(np.int32)

    # 3. Create occupancy grids
    grid1 = np.zeros((resolution, resolution, resolution), dtype=bool)
    grid2 = np.zeros((resolution, resolution, resolution), dtype=bool)

    grid1[vox1[:, 0], vox1[:, 1], vox1[:, 2]] = True
    grid2[vox2[:, 0], vox2[:, 1], vox2[:, 2]] = True

    intersection = np.sum(grid1 & grid2)
    union = np.sum(grid1 | grid2)

    if union == 0:
        return 0.0

    return float(intersection / union)


def compute_reconstruction_reward(
    cand_verts: np.ndarray,
    cand_faces: np.ndarray,
    ref_verts: np.ndarray,
    ref_faces: np.ndarray,
    num_samples: int = 2048,
    chamfer_scale: float = 1.0,
    seed: Optional[int] = 42,
) -> Dict[str, float]:
    """
    Combines Chamfer distance and Voxel IoU into a normalized reconstruction reward R in [0.0, 1.0].
    """
    p_cand = sample_mesh_surface(cand_verts, cand_faces, num_samples=num_samples, seed=seed)
    p_ref = sample_mesh_surface(ref_verts, ref_faces, num_samples=num_samples, seed=seed)

    chamfer = calculate_chamfer_distance(p_cand, p_ref, direction="symmetric")
    iou = calculate_voxel_iou(p_cand, p_ref, resolution=32)

    # Exponential decay mapping Chamfer to [0, 1]
    chamfer_reward = math.exp(-chamfer_scale * chamfer)

    # Combined composite similarity reward
    similarity_reward = 0.5 * iou + 0.5 * chamfer_reward

    return {
        "similarity_reward": float(np.clip(similarity_reward, 0.0, 1.0)),
        "chamfer_distance": float(chamfer),
        "voxel_iou": float(iou),
        "chamfer_score": float(chamfer_reward),
    }

