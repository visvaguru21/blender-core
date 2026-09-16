"""
Sequential Reinforcement Learning Orientation Evaluator & Environment.

Evaluates 3D print bed orientation and physical stability by computing multi-objective
rewards based on overhang surface area, estimated support volume, bed adhesion contact,
and Center-of-Gravity (CoG) height. Inspired by UprightRL.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np


@dataclass
class OrientationWeights:
    """Weights for multi-objective print orientation reward."""
    overhang_penalty_weight: float = 0.4
    support_volume_weight: float = 0.3
    bed_contact_weight: float = 0.2
    cog_height_weight: float = 0.1
    critical_overhang_angle_deg: float = 45.0  # Angle from build plate normal


@dataclass
class OrientationMetrics:
    """Detailed physical metrics for a given 3D orientation."""
    reward: float
    overhang_area_mm2: float
    total_surface_area_mm2: float
    overhang_ratio: float
    support_volume_mm3: float
    bed_contact_area_mm2: float
    cog_z_mm: float
    bounding_box_mm: List[float]
    rotation_euler_deg: List[float]


def euler_rotation_matrix(rx_deg: float, ry_deg: float, rz_deg: float) -> np.ndarray:
    """Computes a 3x3 rotation matrix from XYZ Euler angles in degrees."""
    rx = math.radians(rx_deg)
    ry = math.radians(ry_deg)
    rz = math.radians(rz_deg)

    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    # R = Rz * Ry * Rx
    r_x = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    r_y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float64)
    r_z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)

    return r_z @ r_y @ r_x


def align_to_bed(vertices: np.ndarray) -> np.ndarray:
    """Translates vertices so the lowest point rests exactly on the build bed at Z=0."""
    v = np.asarray(vertices, dtype=np.float64).copy()
    min_z = np.min(v[:, 2])
    v[:, 2] -= min_z
    return v


class OrientationRewardEvaluator:
    """
    Evaluates the printability and mechanical stability of a 3D mesh at various orientations.
    Computes deterministic rewards for reinforcement learning policies and search agents.
    """

    def __init__(self, weights: Optional[OrientationWeights] = None):
        self.weights = weights or OrientationWeights()

    def evaluate_orientation(
        self,
        vertices: np.ndarray,
        faces: np.ndarray,
        rotation_euler_deg: Optional[Tuple[float, float, float]] = None,
    ) -> OrientationMetrics:
        """
        Rotates the mesh (if angles provided), aligns it to the print bed (Z=0),
        and calculates overhang, support, bed contact, and stability metrics.
        """
        v = np.asarray(vertices, dtype=np.float64).copy()
        f = np.asarray(faces, dtype=np.int64)

        euler = list(rotation_euler_deg) if rotation_euler_deg else [0.0, 0.0, 0.0]

        if rotation_euler_deg and any(abs(a) > 1e-6 for a in rotation_euler_deg):
            rot_mat = euler_rotation_matrix(*rotation_euler_deg)
            v = (rot_mat @ v.T).T

        # Snap to build bed Z=0
        v = align_to_bed(v)

        # 1. Compute face normals and areas
        v0 = v[f[:, 0]]
        v1 = v[f[:, 1]]
        v2 = v[f[:, 2]]
        cross = np.cross(v1 - v0, v2 - v0)
        face_areas = 0.5 * np.linalg.norm(cross, axis=1)
        total_area = float(np.sum(face_areas))

        # Safe normal normalization
        norms = np.linalg.norm(cross, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        face_normals = cross / norms

        # Face center Z positions
        face_centers_z = (v0[:, 2] + v1[:, 2] + v2[:, 2]) / 3.0

        # 2. Overhang Analysis
        # Overhang threshold: angle from down-vector (0, 0, -1)
        # Normal pointing down has normal_z < 0.
        # Critical angle 45 deg means normal_z < -sin(45 deg) = -0.7071
        crit_angle_rad = math.radians(self.weights.critical_overhang_angle_deg)
        crit_nz = -math.sin(crit_angle_rad)

        # A face is an overhang requiring support if normal_z < crit_nz and it is above the bed
        is_overhang = (face_normals[:, 2] < crit_nz) & (face_centers_z > 0.2)
        overhang_area = float(np.sum(face_areas[is_overhang]))
        overhang_ratio = overhang_area / max(total_area, 1e-6)

        # 3. Estimated Support Volume
        # Projected height from overhang face down to bed: z * area
        support_volume = float(np.sum(face_centers_z[is_overhang] * face_areas[is_overhang]))

        # 4. Bed Contact Area
        # Faces resting directly on bed: z close to 0 and normal pointing down into bed (normal_z < -0.9)
        is_bed_contact = (face_centers_z < 0.2) & (face_normals[:, 2] < -0.9)
        bed_contact_area = float(np.sum(face_areas[is_bed_contact]))

        # 5. Center of Gravity (CoG)
        cog_z = float(np.mean(v[:, 2]))
        dims = (np.max(v, axis=0) - np.min(v, axis=0)).tolist()
        z_height = dims[2] if len(dims) > 2 else 1.0

        # 6. Multi-Objective Reward Calculation
        w = self.weights

        # Overhang reward: 1.0 = no overhang, 0.0 = high overhang
        r_overhang = max(0.0, 1.0 - overhang_ratio)

        # Support volume penalty normalized by bounding box proxy volume
        proxy_vol = max(dims[0] * dims[1] * dims[2], 1.0)
        norm_supp_vol = min(1.0, support_volume / proxy_vol)
        r_support = max(0.0, 1.0 - norm_supp_vol)

        # Bed contact reward (normalized to [0, 1])
        r_contact = min(1.0, bed_contact_area / max(dims[0] * dims[1], 1.0))

        # CoG height reward: lower is more stable
        r_cog = max(0.0, 1.0 - (cog_z / max(z_height, 1e-6)))

        composite_reward = (
            w.overhang_penalty_weight * r_overhang
            + w.support_volume_weight * r_support
            + w.bed_contact_weight * r_contact
            + w.cog_height_weight * r_cog
        )

        return OrientationMetrics(
            reward=float(np.clip(composite_reward, 0.0, 1.0)),
            overhang_area_mm2=overhang_area,
            total_surface_area_mm2=total_area,
            overhang_ratio=overhang_ratio,
            support_volume_mm3=support_volume,
            bed_contact_area_mm2=bed_contact_area,
            cog_z_mm=cog_z,
            bounding_box_mm=dims,
            rotation_euler_deg=euler,
        )

    def optimize_orientation_discrete_search(
        self,
        vertices: np.ndarray,
        faces: np.ndarray,
        step_deg: float = 45.0,
    ) -> Tuple[List[float], OrientationMetrics]:
        """
        Fast discrete rotation space search over SO(3) Euler grid.
        Serves as an orientation policy baseline and search oracle.
        """
        best_angles = [0.0, 0.0, 0.0]
        best_metrics = self.evaluate_orientation(vertices, faces, (0.0, 0.0, 0.0))

        angles = np.arange(0.0, 360.0, step_deg)
        for rx in angles:
            for ry in angles:
                metrics = self.evaluate_orientation(vertices, faces, (float(rx), float(ry), 0.0))
                if metrics.reward > best_metrics.reward:
                    best_metrics = metrics
                    best_angles = [float(rx), float(ry), 0.0]

        return best_angles, best_metrics

