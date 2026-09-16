"""
Unit tests for RFL geometric similarity, Chamfer distance, and Voxel IoU.
"""

import unittest
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rfl.similarity import (
    sample_mesh_surface,
    calculate_chamfer_distance,
    calculate_voxel_iou,
    compute_reconstruction_reward,
)


class TestRFLSimilarity(unittest.TestCase):
    def setUp(self):
        # Standard unit cube centered at origin: 8 vertices, 12 triangular faces
        self.cube_verts = np.array([
            [-0.5, -0.5, -0.5],
            [ 0.5, -0.5, -0.5],
            [ 0.5,  0.5, -0.5],
            [-0.5,  0.5, -0.5],
            [-0.5, -0.5,  0.5],
            [ 0.5, -0.5,  0.5],
            [ 0.5,  0.5,  0.5],
            [-0.5,  0.5,  0.5],
        ], dtype=np.float64)

        self.cube_faces = np.array([
            [0, 2, 1], [0, 3, 2],
            [4, 5, 6], [4, 6, 7],
            [0, 1, 5], [0, 5, 4],
            [2, 3, 7], [2, 7, 6],
            [0, 4, 7], [0, 7, 3],
            [1, 2, 6], [1, 6, 5],
        ], dtype=np.int64)

    def test_sample_mesh_surface(self):
        """Surface sampling produces the requested number of 3D points inside bounding bounds."""
        pts = sample_mesh_surface(self.cube_verts, self.cube_faces, num_samples=1000, seed=42)
        self.assertEqual(pts.shape, (1000, 3))
        # All points should be within [-0.5, 0.5] along all axes
        self.assertTrue(np.all(pts >= -0.5001))
        self.assertTrue(np.all(pts <= 0.5001))

    def test_chamfer_distance_identical(self):
        """Identical point clouds must have Chamfer distance = 0.0."""
        pts = sample_mesh_surface(self.cube_verts, self.cube_faces, num_samples=500, seed=42)
        dist = calculate_chamfer_distance(pts, pts)
        self.assertAlmostEqual(dist, 0.0, places=6)

    def test_chamfer_distance_translation(self):
        """Translated point cloud Chamfer distance grows monotonically with distance."""
        pts = sample_mesh_surface(self.cube_verts, self.cube_faces, num_samples=500, seed=42)
        pts_near = pts + np.array([0.1, 0.0, 0.0])
        pts_far = pts + np.array([1.0, 0.0, 0.0])

        dist_near = calculate_chamfer_distance(pts, pts_near)
        dist_far = calculate_chamfer_distance(pts, pts_far)

        self.assertGreater(dist_near, 0.0)
        self.assertGreater(dist_far, dist_near)

    def test_voxel_iou_identical(self):
        """Identical point clouds must yield Voxel IoU = 1.0."""
        pts = sample_mesh_surface(self.cube_verts, self.cube_faces, num_samples=2000, seed=42)
        iou = calculate_voxel_iou(pts, pts, resolution=32)
        self.assertEqual(iou, 1.0)

    def test_voxel_iou_disjoint(self):
        """Completely non-overlapping geometries must yield Voxel IoU = 0.0."""
        pts1 = sample_mesh_surface(self.cube_verts, self.cube_faces, num_samples=1000, seed=42)
        pts2 = pts1 + np.array([10.0, 10.0, 10.0])  # Far away
        iou = calculate_voxel_iou(pts1, pts2, resolution=32)
        self.assertEqual(iou, 0.0)

    def test_reconstruction_reward_composite(self):
        """Composite reconstruction reward combines IoU and Chamfer into a normalized score."""
        # Identical shapes should yield high reward (~1.0)
        res_same = compute_reconstruction_reward(
            self.cube_verts, self.cube_faces,
            self.cube_verts, self.cube_faces,
            num_samples=1000, seed=42
        )
        self.assertGreater(res_same["similarity_reward"], 0.95)
        self.assertAlmostEqual(res_same["chamfer_distance"], 0.0, places=4)
        self.assertAlmostEqual(res_same["voxel_iou"], 1.0, places=4)

        # Distorted/shifted shape should yield lower reward
        shifted_verts = self.cube_verts + np.array([0.5, 0.0, 0.0])
        res_shifted = compute_reconstruction_reward(
            shifted_verts, self.cube_faces,
            self.cube_verts, self.cube_faces,
            num_samples=1000, seed=42
        )
        self.assertLess(res_shifted["similarity_reward"], res_same["similarity_reward"])


if __name__ == "__main__":
    unittest.main()

