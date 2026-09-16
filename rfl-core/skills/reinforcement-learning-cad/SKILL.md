---
name: reinforcement-learning-cad
description: >-
  Use this skill when designing, training, or evaluating reinforcement learning (RL / RLVR)
  policies, Gymnasium environments, verifiable geometric reward functions, and 3D print
  orientation optimizers in Blender and CAD pipelines.
---

# Reinforcement Learning for 3D Modeling & Orientation (RFL Core)

## Purpose & Scope

This skill guides the use of Reinforcement Learning (RL) and Reinforcement Learning with Verifiable Rewards (RLVR)
within the `blender-core` ecosystem. It enables:
1. **Deterministic Geometric Reward Evaluation (RLVR)**: Grounding 3D generative agents in verifiable topological, manifold, and volume invariants rather than vibes or text heuristics.
2. **Gymnasium Environments (`BlenderGymEnv`)**: Standardized Markov Decision Process (MDP) loops for training policies on 3D transformations, mesh manipulation, and procedural geometry.
3. **Sequential Orientation Optimization**: Multi-objective reward evaluation for minimizing 3D print overhangs, support volume, and mechanical center of gravity.
4. **Surface Sampling & Similarity Metrics**: Vectorized Chamfer Distance and 3D Voxel IoU for reconstruction and alignment rewards.

## Architecture

```
src/blender_core/rfl/
├── __init__.py           # Unified exports
├── verifier.py           # GeometricRewardVerifier (RLVR topological oracle)
├── similarity.py         # Chamfer distance, Voxel IoU, surface sampling
├── orientation.py        # OrientationRewardEvaluator, Euler rotations, bed alignment
└── gym_env.py            # BlenderGymEnv (Gymnasium-compatible MDP)
```

## Quickstart Workflows

### 1. Verifiable Reward Evaluation (RLVR)

When generating or validating candidate meshes (e.g. from an LLM policy or code generation agent):

```python
import numpy as np
from blender_core.rfl import GeometricRewardVerifier, RewardWeights

verifier = GeometricRewardVerifier()
result = verifier.verify_mesh(vertices, faces, target_volume=1000.0)

print(f"Reward: {result.reward:.3f}, Status: {result.status}")
print(f"Manifold edges: {result.edge_count - result.non_manifold_edges}/{result.edge_count}")
print(f"Volume: {result.signed_volume:.2f} mm³")
```

### 2. 3D Print Orientation Optimization

To optimize part orientation on the build plate:

```python
from blender_core.rfl import OrientationRewardEvaluator

evaluator = OrientationRewardEvaluator()
best_angles, metrics = evaluator.optimize_orientation_discrete_search(vertices, faces, step_deg=45.0)

print(f"Optimal Euler Rotation (deg): {best_angles}")
print(f"Overhang Area: {metrics.overhang_area_mm2:.1f} mm² ({metrics.overhang_ratio*100:.1f}%)")
print(f"Estimated Support Volume: {metrics.support_volume_mm3:.1f} mm³")
```

### 3. Gymnasium Training Loop

For RL policies (e.g. PPO, SAC, DQN, MCTS):

```python
from blender_core.rfl import BlenderGymEnv, DiscreteAction

env = BlenderGymEnv(max_steps=50)
obs, info = env.reset()

for step in range(50):
    action = DiscreteAction.ROTATE_X_POS  # Or sample from policy
    obs, reward, terminated, truncated, info = env.step(action)
    if terminated or truncated:
        break
```

## Verification & Testing

Always verify RFL modules using the unit test suite:
```bash
pytest -v tests/test_rfl_verifier.py tests/test_rfl_similarity.py tests/test_rfl_orientation.py tests/test_rfl_env.py
```

