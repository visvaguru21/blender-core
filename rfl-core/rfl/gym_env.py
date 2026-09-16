"""
Gymnasium-compatible 3D Modeling & Orientation Reinforcement Learning Environment.

Provides a standard MDP interface (reset, step, observe, reward) for training
RL agents on 3D geometry manipulation, procedural transformations, and orientation.
Adapted from BlendTorch and gym-blender architectures.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np

from .verifier import GeometricRewardVerifier, VerificationResult
from .orientation import OrientationRewardEvaluator, OrientationMetrics, euler_rotation_matrix, align_to_bed


class DiscreteAction:
    ROTATE_X_POS = 0
    ROTATE_X_NEG = 1
    ROTATE_Y_POS = 2
    ROTATE_Y_NEG = 3
    ROTATE_Z_POS = 4
    ROTATE_Z_NEG = 5
    SCALE_UP = 6
    SCALE_DOWN = 7
    SNAP_BED = 8
    FINISH = 9


class BlenderGymEnv:
    """
    Gymnasium-compatible environment for 3D mesh transformation and orientation policies.
    Follows the standard step(action) -> (observation, reward, terminated, truncated, info) contract.
    """

    def __init__(
        self,
        initial_vertices: Optional[np.ndarray] = None,
        initial_faces: Optional[np.ndarray] = None,
        max_steps: int = 50,
        rotation_step_deg: float = 15.0,
        scale_factor: float = 1.1,
    ):
        self.initial_vertices = np.asarray(initial_vertices, dtype=np.float64) if initial_vertices is not None else None
        self.initial_faces = np.asarray(initial_faces, dtype=np.int64) if initial_faces is not None else None

        self.max_steps = max_steps
        self.rotation_step_deg = rotation_step_deg
        self.scale_factor = scale_factor

        self.verifier = GeometricRewardVerifier()
        self.orientation_evaluator = OrientationRewardEvaluator()

        self.current_vertices: Optional[np.ndarray] = None
        self.current_faces: Optional[np.ndarray] = None
        self.current_step = 0
        self.current_euler_deg = [0.0, 0.0, 0.0]
        self.action_space_n = 10

    def reset(
        self,
        seed: Optional[int] = None,
        options: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Resets the environment to initial state."""
        self.current_step = 0
        self.current_euler_deg = [0.0, 0.0, 0.0]

        if options and "vertices" in options and "faces" in options:
            self.current_vertices = np.asarray(options["vertices"], dtype=np.float64).copy()
            self.current_faces = np.asarray(options["faces"], dtype=np.int64).copy()
        elif self.initial_vertices is not None and self.initial_faces is not None:
            self.current_vertices = self.initial_vertices.copy()
            self.current_faces = self.initial_faces.copy()
        else:
            # Default unit cube
            self.current_vertices, self.current_faces = self._make_default_cube()

        # Snap to print bed initially
        self.current_vertices = align_to_bed(self.current_vertices)

        obs = self._get_observation()
        info = {"step": self.current_step, "euler_deg": list(self.current_euler_deg)}
        return obs, info

    def step(
        self,
        action: Union[int, Dict[str, Any]],
    ) -> Tuple[Dict[str, Any], float, bool, bool, Dict[str, Any]]:
        """
        Applies a discrete or continuous transformation action and evaluates the resulting state.
        Returns: (observation, reward, terminated, truncated, info)
        """
        self.current_step += 1
        terminated = False
        truncated = (self.current_step >= self.max_steps)

        # 1. Apply Action
        action_idx = action if isinstance(action, int) else action.get("action_id", 0)

        step_deg = self.rotation_step_deg
        if action_idx == DiscreteAction.ROTATE_X_POS:
            self._apply_rotation(step_deg, 0.0, 0.0)
        elif action_idx == DiscreteAction.ROTATE_X_NEG:
            self._apply_rotation(-step_deg, 0.0, 0.0)
        elif action_idx == DiscreteAction.ROTATE_Y_POS:
            self._apply_rotation(0.0, step_deg, 0.0)
        elif action_idx == DiscreteAction.ROTATE_Y_NEG:
            self._apply_rotation(0.0, -step_deg, 0.0)
        elif action_idx == DiscreteAction.ROTATE_Z_POS:
            self._apply_rotation(0.0, 0.0, step_deg)
        elif action_idx == DiscreteAction.ROTATE_Z_NEG:
            self._apply_rotation(0.0, 0.0, -step_deg)
        elif action_idx == DiscreteAction.SCALE_UP:
            self.current_vertices *= self.scale_factor
            self.current_vertices = align_to_bed(self.current_vertices)
        elif action_idx == DiscreteAction.SCALE_DOWN:
            self.current_vertices /= self.scale_factor
            self.current_vertices = align_to_bed(self.current_vertices)
        elif action_idx == DiscreteAction.SNAP_BED:
            self.current_vertices = align_to_bed(self.current_vertices)
        elif action_idx == DiscreteAction.FINISH:
            terminated = True

        # Always snap to bed for stability
        self.current_vertices = align_to_bed(self.current_vertices)

        # 2. Evaluate Verifiable Reward
        geo_result: VerificationResult = self.verifier.verify_mesh(
            self.current_vertices, self.current_faces
        )
        orient_result: OrientationMetrics = self.orientation_evaluator.evaluate_orientation(
            self.current_vertices, self.current_faces
        )

        # Composite step reward:
        # If geometry became non-manifold or degenerate, penalize heavily.
        if not geo_result.is_valid:
            reward = -1.0
        else:
            # Base valid reward + orientation optimization reward
            reward = 0.5 * geo_result.reward + 0.5 * orient_result.reward

        obs = self._get_observation(geo_result, orient_result)
        info = {
            "step": self.current_step,
            "is_valid": geo_result.is_valid,
            "euler_deg": list(self.current_euler_deg),
            "overhang_ratio": orient_result.overhang_ratio,
            "support_volume": orient_result.support_volume_mm3,
            "geo_status": geo_result.status,
        }

        return obs, reward, terminated, truncated, info

    def _apply_rotation(self, rx: float, ry: float, rz: float):
        rot = euler_rotation_matrix(rx, ry, rz)
        self.current_vertices = (rot @ self.current_vertices.T).T
        self.current_euler_deg[0] = (self.current_euler_deg[0] + rx) % 360.0
        self.current_euler_deg[1] = (self.current_euler_deg[1] + ry) % 360.0
        self.current_euler_deg[2] = (self.current_euler_deg[2] + rz) % 360.0

    def _get_observation(
        self,
        geo_res: Optional[VerificationResult] = None,
        orient_res: Optional[OrientationMetrics] = None,
    ) -> Dict[str, Any]:
        if geo_res is None:
            geo_res = self.verifier.verify_mesh(self.current_vertices, self.current_faces)
        if orient_res is None:
            orient_res = self.orientation_evaluator.evaluate_orientation(self.current_vertices, self.current_faces)

        dims = orient_res.bounding_box_mm
        feature_vector = np.array([
            dims[0], dims[1], dims[2],
            float(geo_res.vertex_count),
            float(geo_res.face_count),
            float(geo_res.signed_volume),
            float(geo_res.surface_area),
            float(orient_res.overhang_ratio),
            float(orient_res.support_volume_mm3),
            float(orient_res.bed_contact_area_mm2),
            float(self.current_step),
        ], dtype=np.float32)

        return {
            "features": feature_vector,
            "vertices": self.current_vertices.copy(),
            "faces": self.current_faces.copy(),
            "euler_deg": np.array(self.current_euler_deg, dtype=np.float32),
        }

    @staticmethod
    def _make_default_cube() -> Tuple[np.ndarray, np.ndarray]:
        verts = np.array([
            [-10.0, -10.0, -10.0],
            [ 10.0, -10.0, -10.0],
            [ 10.0,  10.0, -10.0],
            [-10.0,  10.0, -10.0],
            [-10.0, -10.0,  10.0],
            [ 10.0, -10.0,  10.0],
            [ 10.0,  10.0,  10.0],
            [-10.0,  10.0,  10.0],
        ], dtype=np.float64)
        faces = np.array([
            [0, 2, 1], [0, 3, 2],
            [4, 5, 6], [4, 6, 7],
            [0, 1, 5], [0, 5, 4],
            [2, 3, 7], [2, 7, 6],
            [0, 4, 7], [0, 7, 3],
            [1, 2, 6], [1, 6, 5],
        ], dtype=np.int64)
        return verts, faces

