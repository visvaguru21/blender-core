# RFL Core — Reinforcement Learning & Verifiable Geometric Rewards

A self-contained framework for 3D modeling policies, verifiable geometric rewards (RLVR), print-bed orientation optimization, and Gymnasium-compatible environments.

## Directory Structure

```
rfl-core/
├── rfl/
│   ├── __init__.py           # Unified exports
│   ├── verifier.py           # GeometricRewardVerifier (RLVR topological oracle)
│   ├── similarity.py         # Chamfer distance, Voxel IoU, surface sampling
│   ├── orientation.py        # OrientationRewardEvaluator, Euler rotations, bed alignment
│   └── gym_env.py            # BlenderGymEnv (Gymnasium-compatible MDP)
├── skills/
│   └── reinforcement-learning-cad/
│       └── SKILL.md          # Agent workflow and quickstart guide
├── tests/
│   ├── test_rfl_verifier.py
│   ├── test_rfl_similarity.py
│   ├── test_rfl_orientation.py
│   └── test_rfl_env.py
└── README.md
```

## Running Tests

Run all unit tests with pytest:

```bash
pytest -v rfl-core/tests
```
