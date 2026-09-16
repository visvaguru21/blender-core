"""
Deterministic Verifiable Geometric Reward Oracle (RLVR) for 3D Modeling.

Provides programmatic scalar reward signals based on topological invariants,
watertightness, manifold validity, volume consistency, and geometric constraints.
Eliminates vibes-based evaluation and reward hacking in 3D agent policies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np


@dataclass
class RewardWeights:
    """Configurable weights for the multi-component verifiable reward function."""
    base_valid_reward: float = 0.2
    manifold_weight: float = 0.3
    winding_weight: float = 0.2
    volume_weight: float = 0.2
    aspect_weight: float = 0.1
    
    # Penalties
    syntax_failure_penalty: float = -1.0
    empty_mesh_penalty: float = -1.0
    degenerate_penalty: float = 0.3
    boundary_penalty: float = 0.4
    non_manifold_penalty: float = 0.5
    negative_volume_penalty: float = 0.5


@dataclass
class VerificationResult:
    """Structured report returned by the GeometricRewardVerifier."""
    reward: float
    is_valid: bool
    status: str
    vertex_count: int
    face_count: int
    edge_count: int
    non_manifold_edges: int
    boundary_edges: int
    inconsistent_edges: int
    degenerate_faces: int
    signed_volume: float
    surface_area: float
    dimensions: List[float]
    metrics: Dict[str, float] = field(default_factory=dict)
    breakdown: Dict[str, float] = field(default_factory=dict)
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "reward": self.reward,
            "is_valid": self.is_valid,
            "status": self.status,
            "vertex_count": self.vertex_count,
            "face_count": self.face_count,
            "edge_count": self.edge_count,
            "non_manifold_edges": self.non_manifold_edges,
            "boundary_edges": self.boundary_edges,
            "inconsistent_edges": self.inconsistent_edges,
            "degenerate_faces": self.degenerate_faces,
            "signed_volume": self.signed_volume,
            "surface_area": self.surface_area,
            "dimensions": self.dimensions,
            "metrics": self.metrics,
            "breakdown": self.breakdown,
            "error_message": self.error_message,
        }


class GeometricRewardVerifier:
    """
    Evaluates 3D geometric candidates (raw numpy mesh buffers or Blender scene objects)
    and computes a bounded verifiable reward R in [-1.0, 1.0].
    """

    def __init__(self, weights: Optional[RewardWeights] = None):
        self.weights = weights or RewardWeights()

    def verify_mesh(
        self,
        vertices: Union[np.ndarray, List[List[float]]],
        faces: Union[np.ndarray, List[List[int]]],
        target_volume: Optional[float] = None,
        max_bounding_dim: Optional[float] = None,
        allow_open_surface: bool = False,
    ) -> VerificationResult:
        """
        Pure NumPy vectorized evaluation of a triangle mesh representation.
        Fast and deterministic; suitable for high-throughput RL rollout loops.
        """
        try:
            v = np.asarray(vertices, dtype=np.float64)
            f = np.asarray(faces, dtype=np.int64)
        except Exception as e:
            return self._fail_result(f"Failed to parse vertices/faces array: {e}")

        # Check basic topological constraints
        if v.ndim != 2 or v.shape[1] != 3:
            return self._fail_result(f"Vertices shape must be (N, 3), got {v.shape}")
        if f.ndim != 2 or f.shape[1] != 3:
            return self._fail_result(f"Faces shape must be (M, 3), got {f.shape}")

        num_verts = len(v)
        num_faces = len(f)

        if num_verts < 4 or num_faces < 4:
            return self._fail_result("Mesh is degenerate or empty (fewer than 4 vertices or faces)")

        if np.max(f) >= num_verts or np.min(f) < 0:
            return self._fail_result("Face index references out-of-bounds vertex")

        # 1. Edge Topology & Manifold Checks
        # Directional half-edges: (u, v)
        half_edges = np.vstack([
            f[:, [0, 1]],
            f[:, [1, 2]],
            f[:, [2, 0]],
        ])
        
        # Undirected edges: (min(u, v), max(u, v))
        undirected_edges = np.sort(half_edges, axis=1)
        
        # Count undirected edge frequencies
        unique_edges, edge_counts = np.unique(undirected_edges, axis=0, return_counts=True)
        num_edges = len(unique_edges)
        
        boundary_edges = int(np.sum(edge_counts == 1))
        non_manifold_edges = int(np.sum(edge_counts > 2))

        # Winding consistency check:
        # In a consistently oriented 2-manifold, if edge (u, v) is traversed by face A,
        # it must be traversed as (v, u) by face B.
        # So in the half_edges list, (u, v) should appear at most once!
        _, half_edge_counts = np.unique(half_edges, axis=0, return_counts=True)
        inconsistent_edges = int(np.sum(half_edge_counts > 1))

        # 2. Face Areas & Degenerate Triangles
        v0 = v[f[:, 0]]
        v1 = v[f[:, 1]]
        v2 = v[f[:, 2]]
        cross = np.cross(v1 - v0, v2 - v0)
        face_areas = 0.5 * np.linalg.norm(cross, axis=1)
        total_surface_area = float(np.sum(face_areas))
        degenerate_faces = int(np.sum(face_areas <= 1e-8))

        # 3. Signed Volume calculation via Divergence Theorem
        # Volume = 1/6 * sum( (v0 x v1) . v2 )
        signed_volume = float(np.sum(np.cross(v0, v1) * v2) / 6.0)

        # 4. Dimensions & Bounding Box
        min_coords = np.min(v, axis=0)
        max_coords = np.max(v, axis=0)
        dims = (max_coords - min_coords).tolist()
        max_dim = max(dims) if dims else 0.0

        # 5. Composite Reward Calculation
        # Base validation state
        w = self.weights
        breakdown: Dict[str, float] = {}

        # Is strictly valid manifold?
        is_manifold = (non_manifold_edges == 0) and (allow_open_surface or boundary_edges == 0)
        is_consistent = (inconsistent_edges == 0)
        is_positive_vol = (allow_open_surface or signed_volume > 1e-8)
        no_degenerates = (degenerate_faces == 0)

        is_valid = is_manifold and is_consistent and is_positive_vol and no_degenerates

        # Compute rewards
        breakdown["base"] = w.base_valid_reward

        # Manifold score in [0, 1]
        edge_flaws = (non_manifold_edges * w.non_manifold_penalty) + (boundary_edges * w.boundary_penalty if not allow_open_surface else 0.0)
        manifold_score = max(0.0, 1.0 - (edge_flaws / max(1, num_edges)))
        breakdown["manifold"] = w.manifold_weight * manifold_score

        # Winding score in [0, 1]
        winding_score = max(0.0, 1.0 - (inconsistent_edges / max(1, num_edges)))
        breakdown["winding"] = w.winding_weight * winding_score

        # Volume score
        if allow_open_surface:
            volume_score = 1.0
        elif signed_volume > 1e-8:
            if target_volume is not None and target_volume > 0:
                rel_vol_err = abs(signed_volume - target_volume) / target_volume
                volume_score = max(0.0, 1.0 - min(1.0, rel_vol_err))
            else:
                volume_score = 1.0
        else:
            volume_score = -w.negative_volume_penalty
        breakdown["volume"] = w.volume_weight * volume_score

        # Degenerate penalty
        degen_fraction = degenerate_faces / max(1, num_faces)
        breakdown["degenerate_penalty"] = -w.degenerate_penalty * min(1.0, degen_fraction * 10.0)

        # Aspect ratio / Bounding dimension penalty
        aspect_score = 1.0
        if max_bounding_dim is not None and max_bounding_dim > 0:
            if max_dim > max_bounding_dim:
                overflow = (max_dim - max_bounding_dim) / max_bounding_dim
                aspect_score = max(0.0, 1.0 - min(1.0, overflow))
        breakdown["aspect"] = w.aspect_weight * aspect_score

        # Total unclipped reward
        raw_reward = sum(breakdown.values())
        # Clip to [-1.0, 1.0]
        final_reward = float(np.clip(raw_reward, -1.0, 1.0))

        status = "PASS" if is_valid else "FAIL"

        return VerificationResult(
            reward=final_reward,
            is_valid=is_valid,
            status=status,
            vertex_count=num_verts,
            face_count=num_faces,
            edge_count=num_edges,
            non_manifold_edges=non_manifold_edges,
            boundary_edges=boundary_edges,
            inconsistent_edges=inconsistent_edges,
            degenerate_faces=degenerate_faces,
            signed_volume=signed_volume,
            surface_area=total_surface_area,
            dimensions=dims,
            metrics={
                "manifold_score": manifold_score,
                "winding_score": winding_score,
                "volume_score": volume_score,
                "aspect_score": aspect_score,
            },
            breakdown=breakdown,
        )

    def verify_blender_object(self, obj: Any, **kwargs) -> VerificationResult:
        """
        Audits an evaluated Blender scene object using bmesh, extracting evaluated geometry.
        Requires runtime environment with bpy/bmesh available.
        """
        try:
            import bpy
            import bmesh
        except ImportError:
            return self._fail_result("Blender bpy/bmesh is not available in the current environment")

        try:
            depsgraph = bpy.context.evaluated_depsgraph_get()
            evaluated = obj.evaluated_get(depsgraph)
            mesh = evaluated.to_mesh()
            bm = bmesh.new()
            try:
                bm.from_mesh(mesh)
                bm.transform(evaluated.matrix_world)
                bm.normal_update()

                verts = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
                faces = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int64)

                return self.verify_mesh(verts, faces, **kwargs)
            finally:
                bm.free()
                evaluated.to_mesh_clear()
        except Exception as e:
            return self._fail_result(f"Blender object evaluation error: {e}")

    def _fail_result(self, error_message: str) -> VerificationResult:
        return VerificationResult(
            reward=self.weights.syntax_failure_penalty,
            is_valid=False,
            status="FAIL",
            vertex_count=0,
            face_count=0,
            edge_count=0,
            non_manifold_edges=0,
            boundary_edges=0,
            inconsistent_edges=0,
            degenerate_faces=0,
            signed_volume=0.0,
            surface_area=0.0,
            dimensions=[0.0, 0.0, 0.0],
            error_message=error_message,
        )

