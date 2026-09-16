---
name: reinforcement-learning-cad
description: >-
  Use for CAD/Blender geometric rewards, RL/RLVR evaluation, Gymnasium environments,
  similarity metrics, and orientation-policy experiments. Distinguish training
  from discrete search and heuristic rewards from manufacturing qualification.
---

# Reinforcement Learning for 3D Modeling and Orientation

Follow repository-root `AGENTS.md`. Preserve the RFL focus without treating a reward score as proof of correct geometry or a successful print.

## Inspect the Implementation

The supplied module map is:

    src/blender_core/rfl/
      __init__.py
      verifier.py
      similarity.py
      orientation.py
      gym_env.py

Inspect actual exports and signatures before using `GeometricRewardVerifier`, `RewardWeights`, `OrientationRewardEvaluator`, `BlenderGymEnv`, or `DiscreteAction`. Verify observation/action spaces, geometry initialization, units, reward fields, reset semantics, termination, and truncation.

Do not assume the sample environment contains the user's mesh, that Gymnasium is installed, or that PPO/SAC/DQN/MCTS trainers are provided.

## Experiment Contract

1. State objective, dataset/fixtures, units, action constraints, seeds, compute/time budget, and acceptance metrics.
2. Separate hard geometry/process constraints from soft reward preferences.
3. Verify rewards on valid and adversarial fixtures: empty meshes, inverted winding, wrong scale, missing holes, disconnected shells, or duplicated geometry.
4. Inspect Chamfer sampling and voxel resolution/extent. State alignment, normalization, directionality, and coverage. These metrics do not uniquely establish feature fidelity.
5. Check orientation transforms, bed alignment, support/overhang approximations, and build-volume constraints.
6. Distinguish discrete orientation search from RL training. Report the best tested candidate, not an unproven global optimum.
7. For training, verify a bounded reset/step episode before expensive runs; record seeds, environment/version, settings, episode limits, and actual observations.
8. Evaluate on held-out shapes/seeds and compare with relevant nonlearned baselines under equivalent budgets.
9. Prevent invalid geometry from receiving misleading success through reward tradeoffs or omitted checks.
10. Validate selected artifacts with geometry QA and actual slicing before print-performance claims.

## Tests and Output

Inspect and run available relevant tests:

    pytest -v tests/test_rfl_verifier.py tests/test_rfl_similarity.py tests/test_rfl_orientation.py tests/test_rfl_env.py

Return mode (`reward evaluation`, `search`, or `training`), confirmed API/environment contract, configuration/seeds, fixtures, raw metrics, baseline comparison, constraint violations, artifacts, and limitations.

If dependencies or trainer capabilities are absent, provide an experiment plan or supported evaluator path and mark execution `BLOCKED`.

### Examples

- Input: “Train a policy to orient this part with less support.”
  Output: Verify environment/action contract and trainer availability, baseline search, bounded training if supported, then real-slice validation.
- Input: “Reward is high even when the hole is missing.”
  Output: Negative fixture and feature-sensitive acceptance gate; no acceptance based on aggregate reward.
