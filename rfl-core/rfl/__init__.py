"""
Reinforcement Learning (RFL) Core Framework for Blender & CAD Automation.

Provides verifiable reward oracles, geometric similarity evaluators, orientation optimizers,
and Gymnasium-compatible environments for training and evaluating autonomous 3D modeling policies.
"""

from .verifier import (
    GeometricRewardVerifier,
    RewardWeights,
    VerificationResult,
)
from .similarity import (
    sample_mesh_surface,
    calculate_chamfer_distance,
    calculate_voxel_iou,
    compute_reconstruction_reward,
)
from .orientation import (
    OrientationRewardEvaluator,
    OrientationMetrics,
    OrientationWeights,
    euler_rotation_matrix,
    align_to_bed,
)
from .gym_env import (
    BlenderGymEnv,
    DiscreteAction,
)

__all__ = [
    "GeometricRewardVerifier",
    "RewardWeights",
    "VerificationResult",
    "sample_mesh_surface",
    "calculate_chamfer_distance",
    "calculate_voxel_iou",
    "compute_reconstruction_reward",
    "OrientationRewardEvaluator",
    "OrientationMetrics",
    "OrientationWeights",
    "euler_rotation_matrix",
    "align_to_bed",
    "BlenderGymEnv",
    "DiscreteAction",
]

