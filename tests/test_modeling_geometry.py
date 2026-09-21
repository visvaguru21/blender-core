import unittest
from blender_core.modeling.geometry import (
    surface_region,
    segment_distance,
    vector,
    digest,
)


class SelectionTests(unittest.TestCase):
    def test_surface_does_not_jump_to_overlapping_disconnected_surface(self):
        vertices = [
            [0, 0, 0],
            [1, 0, 0],
            [0, 1, 0],
            [0, 0, 0.001],
            [1, 0, 0.001],
            [0, 1, 0.001],
        ]
        point, weights = surface_region(
            vertices, [[0, 1, 2], [3, 4, 5]], 0, [1, 0, 0], 3
        )
        self.assertEqual(point, [0, 0, 0])
        self.assertEqual(set(weights), {0, 1, 2})

    def test_protected_vertices_are_excluded(self):
        _, weights = surface_region(
            [[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], 0, [1, 0, 0], 3, [0]
        )
        self.assertNotIn(0, weights)

    def test_invalid_selection_evidence_rejected(self):
        for bary in [[0, 0, 0], [-1, 1, 1], [float("nan"), 0, 1]]:
            with self.assertRaises(ValueError):
                surface_region([[0, 0, 0]] * 3, [[0, 1, 2]], 0, bary, 1)
        with self.assertRaises(ValueError):
            vector([float("inf"), 0, 0])
        with self.assertRaises(ValueError):
            surface_region([[0, 0, 0]] * 3, [[0, 1, 2]], 0, [1, 0, 0], 0)

    def test_path_distance_and_degenerate_segments(self):
        self.assertEqual(segment_distance([1, 1, 0], [0, 0, 0], [2, 0, 0]), 1)
        self.assertEqual(segment_distance([0, 0, 1], [0, 0, 0], [0, 0, 0]), 1)

    def test_revision_includes_topology_and_transform(self):
        a = {"vertices": [[1, 2, 3]], "matrix": [[1, 0, 0]], "triangles": []}
        self.assertNotEqual(digest(a), digest({**a, "matrix": [[2, 0, 0]]}))
        self.assertNotEqual(digest(a), digest({**a, "triangles": [[0, 0, 0]]}))
