"""
Unit tests for RFL orientation evaluator and discrete search policy.
"""

import unittest
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rfl.orientation import (
    OrientationRewardEvaluator,
    OrientationWeights,
    OrientationMetrics,
    euler_rotation_matrix,
    align_to_bed,
)


class TestRFLOrientation(unittest.TestCase):
    def setUp(self):
        self.evaluator = OrientationRewardEvaluator()

        # Flat rectangular block (wide base, low height: 40 x 40 x 10 mm)
        self.flat_block_verts = np.array([
            [-20.0, -20.0, 0.0],
            [ 20.0, -20.0, 0.0],
            [ 20.0,  20.0, 0.0],
            [-20.0,  20.0, 0.0],
            [-20.0, -20.0, 10.0],
            [ 20.0, -20.0, 10.0],
            [ 20.0,  20.0, 10.0],
            [-20.0,  20.0, 10.0],
        ], dtype=np.float64)

        self.flat_block_faces = np.array([
            # Bottom (-Z)
            [0, 2, 1], [0, 3, 2],
            # Top (+Z)
            [4, 5, 6], [4, 6, 7],
            # Front (-Y)
            [0, 1, 5], [0, 5, 4],
            # Back (+Y)
            [2, 3, 7], [2, 7, 6],
            # Left (-X)
            [0, 4, 7], [0, 7, 3],
            # Right (+X)
            [1, 2, 6], [1, 6, 5],
        ], dtype=np.int64)

    def test_euler_rotation_orthogonality(self):
        """Rotation matrix must be orthonormal: R @ R.T = I and det(R) = 1.0."""
        r = euler_rotation_matrix(30.0, 45.0, 60.0)
        np.testing.assert_allclose(r @ r.T, np.eye(3), atol=1e-6)
        self.assertAlmostEqual(np.linalg.det(r), 1.0, places=6)

    def test_align_to_bed(self):
        """align_to_bed shifts minimum Z to exactly 0.0."""
        offset_verts = self.flat_block_verts + np.array([10.0, 5.0, -15.0])
        aligned = align_to_bed(offset_verts)
        self.assertAlmostEqual(np.min(aligned[:, 2]), 0.0, places=6)

    def test_flat_block_upright_evaluation(self):
        """A flat block resting on its large bottom face has 0 overhang and high reward."""
        metrics = self.evaluator.evaluate_orientation(self.flat_block_verts, self.flat_block_faces)
        self.assertAlmostEqual(metrics.overhang_area_mm2, 0.0, places=3)
        self.assertAlmostEqual(metrics.overhang_ratio, 0.0, places=3)
        self.assertAlmostEqual(metrics.support_volume_mm3, 0.0, places=3)
        self.assertGreater(metrics.bed_contact_area_mm2, 100.0)
        self.assertGreater(metrics.reward, 0.7)

    def test_inverted_t_overhang_penalty(self):
        """An orientation creating severe overhangs receives a lower reward."""
        # When tilted 90 degrees around X, what was side becomes bottom/top
        metrics_flat = self.evaluator.evaluate_orientation(
            self.flat_block_verts, self.flat_block_faces, (0.0, 0.0, 0.0)
        )
        # When tilted 180 deg, top face is down, but still symmetric for a cube
        # Let's tilt 45 deg where faces overhang at 45 deg
        metrics_tilted = self.evaluator.evaluate_orientation(
            self.flat_block_verts, self.flat_block_faces, (45.0, 0.0, 0.0)
        )
        self.assertLess(metrics_tilted.reward, metrics_flat.reward)

    def test_discrete_search_finds_optimal_orientation(self):
        """Discrete search finds an orientation with equal or higher reward than arbitrary tilt."""
        # Start from a tilted configuration (45, 45, 0)
        rot_mat = euler_rotation_matrix(45.0, 45.0, 0.0)
        tilted_verts = (rot_mat @ self.flat_block_verts.T).T

        best_angles, best_metrics = self.evaluator.optimize_orientation_discrete_search(
            tilted_verts, self.flat_block_faces, step_deg=90.0
        )
        initial_metrics = self.evaluator.evaluate_orientation(tilted_verts, self.flat_block_faces)
        self.assertGreaterEqual(best_metrics.reward, initial_metrics.reward)


if __name__ == "__main__":
    unittest.main()

