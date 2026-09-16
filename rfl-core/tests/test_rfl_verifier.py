"""
Unit tests for the Verifiable Geometric Reward Oracle (RLVR).
"""

import unittest
import numpy as np

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rfl.verifier import (
    GeometricRewardVerifier,
    RewardWeights,
    VerificationResult,
)


class TestGeometricRewardVerifier(unittest.TestCase):
    def setUp(self):
        self.verifier = GeometricRewardVerifier()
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

        # Consistent outward-winding triangles
        self.cube_faces = np.array([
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

    def test_valid_watertight_cube(self):
        """A valid 2-manifold closed cube should yield PASS, high positive reward (>0.8)."""
        res = self.verifier.verify_mesh(self.cube_verts, self.cube_faces)
        self.assertTrue(res.is_valid)
        self.assertEqual(res.status, "PASS")
        self.assertEqual(res.non_manifold_edges, 0)
        self.assertEqual(res.boundary_edges, 0)
        self.assertEqual(res.inconsistent_edges, 0)
        self.assertEqual(res.degenerate_faces, 0)
        self.assertAlmostEqual(res.signed_volume, 1.0, places=4)
        self.assertAlmostEqual(res.surface_area, 6.0, places=4)
        self.assertGreater(res.reward, 0.8)

    def test_open_surface_boundary(self):
        """A cube missing one face has boundary edges, failing closed manifold check."""
        open_faces = self.cube_faces[:-1]  # Remove 1 triangle
        res = self.verifier.verify_mesh(self.cube_verts, open_faces)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.status, "FAIL")
        self.assertGreater(res.boundary_edges, 0)
        # Reward should be lower than a valid closed cube
        valid_res = self.verifier.verify_mesh(self.cube_verts, self.cube_faces)
        self.assertLess(res.reward, valid_res.reward)

    def test_allow_open_surface_mode(self):
        """When allow_open_surface=True, boundary edges do not invalidate the mesh."""
        open_faces = self.cube_faces[:-1]
        res = self.verifier.verify_mesh(self.cube_verts, open_faces, allow_open_surface=True)
        self.assertTrue(res.is_valid)
        self.assertEqual(res.status, "PASS")

    def test_non_manifold_edges(self):
        """Adding a fin/extra face creates an edge shared by >2 faces (non-manifold)."""
        extra_face = np.array([[0, 2, 5]], dtype=np.int64)
        nm_faces = np.vstack([self.cube_faces, extra_face])
        res = self.verifier.verify_mesh(self.cube_verts, nm_faces)
        self.assertFalse(res.is_valid)
        self.assertGreater(res.non_manifold_edges, 0)
        valid_res = self.verifier.verify_mesh(self.cube_verts, self.cube_faces)
        self.assertLess(res.reward, valid_res.reward)

    def test_degenerate_face(self):
        """A collinear or zero-area face triggers degenerate face penalty."""
        # Collinear face: vertices 0, 1, and midpoint between 0 and 1
        midpoint = (self.cube_verts[0] + self.cube_verts[1]) / 2.0
        degen_verts = np.vstack([self.cube_verts, midpoint])
        mid_idx = len(degen_verts) - 1
        degen_face = np.array([[0, 1, mid_idx]], dtype=np.int64)
        faces_with_degen = np.vstack([self.cube_faces, degen_face])

        res = self.verifier.verify_mesh(degen_verts, faces_with_degen)
        self.assertFalse(res.is_valid)
        self.assertGreater(res.degenerate_faces, 0)

    def test_target_volume_reward(self):
        """Specifying target volume rewards accuracy and penalizes deviation."""
        res_exact = self.verifier.verify_mesh(self.cube_verts, self.cube_faces, target_volume=1.0)
        res_mismatch = self.verifier.verify_mesh(self.cube_verts, self.cube_faces, target_volume=5.0)
        self.assertGreater(res_exact.reward, res_mismatch.reward)

    def test_max_bounding_dimension(self):
        """Exceeding maximum bounding dimension reduces reward."""
        res_within = self.verifier.verify_mesh(self.cube_verts, self.cube_faces, max_bounding_dim=2.0)
        res_exceeded = self.verifier.verify_mesh(self.cube_verts, self.cube_faces, max_bounding_dim=0.5)
        self.assertGreater(res_within.reward, res_exceeded.reward)

    def test_empty_or_malformed_mesh(self):
        """Empty or invalid arrays return minimum syntax failure penalty (-1.0)."""
        res_empty = self.verifier.verify_mesh(np.zeros((0, 3)), np.zeros((0, 3)))
        self.assertEqual(res_empty.reward, -1.0)
        self.assertFalse(res_empty.is_valid)
        self.assertIsNotNone(res_empty.error_message)


if __name__ == "__main__":
    unittest.main()

