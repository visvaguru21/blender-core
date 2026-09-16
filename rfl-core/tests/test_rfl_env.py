"""
Unit tests for BlenderGymEnv (Gymnasium-compatible RFL environment).
"""

import unittest
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rfl.gym_env import BlenderGymEnv, DiscreteAction


class TestBlenderGymEnv(unittest.TestCase):
    def setUp(self):
        self.env = BlenderGymEnv(max_steps=10, rotation_step_deg=15.0)

    def test_env_reset(self):
        """Reset returns initial observation and metadata info."""
        obs, info = self.env.reset()
        self.assertIn("features", obs)
        self.assertIn("vertices", obs)
        self.assertIn("faces", obs)
        self.assertIn("euler_deg", obs)
        self.assertEqual(info["step"], 0)
        self.assertEqual(len(obs["features"]), 11)
        # Bounding Z min should be 0.0 (aligned to bed)
        self.assertAlmostEqual(np.min(obs["vertices"][:, 2]), 0.0, places=4)

    def test_env_step_rotation(self):
        """Step rotates the mesh and returns valid reward, observation, and flags."""
        self.env.reset()
        obs, reward, terminated, truncated, info = self.env.step(DiscreteAction.ROTATE_X_POS)
        self.assertFalse(terminated)
        self.assertFalse(truncated)
        self.assertEqual(info["step"], 1)
        self.assertTrue(info["is_valid"])
        self.assertGreater(reward, -1.0)
        self.assertAlmostEqual(obs["euler_deg"][0], 15.0, places=4)

    def test_env_step_scale(self):
        """Scaling up increases bounding box dimensions while preserving valid manifold."""
        obs0, _ = self.env.reset()
        initial_vol = obs0["features"][5]

        obs1, reward, _, _, _ = self.env.step(DiscreteAction.SCALE_UP)
        scaled_vol = obs1["features"][5]

        self.assertGreater(scaled_vol, initial_vol)
        self.assertGreater(reward, 0.0)

    def test_env_termination_action(self):
        """FINISH action terminates episode immediately."""
        self.env.reset()
        _, _, terminated, _, _ = self.env.step(DiscreteAction.FINISH)
        self.assertTrue(terminated)

    def test_env_truncation_limit(self):
        """Episode is truncated when step reaches max_steps."""
        self.env.reset()
        for i in range(10):
            _, _, terminated, truncated, info = self.env.step(DiscreteAction.ROTATE_Z_POS)
            if truncated:
                break
        self.assertTrue(truncated)
        self.assertEqual(info["step"], 10)


if __name__ == "__main__":
    unittest.main()

