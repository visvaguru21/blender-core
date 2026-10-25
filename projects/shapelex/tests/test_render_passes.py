import json
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "geometry"))
from render_passes import auxiliary_images, camera_basis, rasterize  # noqa: E402
from render_cpu import make_anchors  # noqa: E402


class GeometryLockedPassTests(unittest.TestCase):
    def test_isometric_axes_have_equal_projection_and_top_view_preserves_xy(self):
        right, up, toward = camera_basis()
        projected_lengths = [np.hypot(axis @ right, axis @ up) for axis in np.eye(3)]
        np.testing.assert_allclose(projected_lengths, [np.sqrt(2 / 3)] * 3, atol=1e-12)
        right, up, toward = camera_basis((0, 0, 1))
        np.testing.assert_allclose(right, (1, 0, 0))
        np.testing.assert_allclose(up, (0, 1, 0))
        mesh = trimesh.creation.box(extents=(20, 30, 40))
        anchors = make_anchors(mesh, entry={"id": "fixture-section", "category": "section"})
        self.assertEqual(anchors["camera"]["direction"], [0, 0, 1])
        self.assertEqual(set(anchors["projectedBoundingDimensions"]), {"x", "y"})
        x = anchors["projectedBoundingDimensions"]["x"]
        y = anchors["projectedBoundingDimensions"]["y"]
        self.assertEqual(x["start"]["y"], x["end"]["y"])
        self.assertEqual(y["start"]["x"], y["end"]["x"])
        depth, _, mask = auxiliary_images(mesh, anchors)
        self.assertTrue(mask.any())
        self.assertEqual(np.unique(np.asarray(depth)[mask]).tolist(), [255])

    def test_cpu_projection_matches_blender_silhouette_and_outputs_depth_and_lineart(self):
        model_root = ROOT / "pipeline" / "output" / "geometry" / "bevel"
        anchors = json.loads((model_root / "render" / "anchors.json").read_text())
        mesh = trimesh.load(model_root / "final.stl", force="mesh", process=False)
        z_buffer, normals, _longest = rasterize(mesh, anchors)
        projected_mask = np.isfinite(z_buffer)
        with Image.open(model_root / "render" / "mask.png") as source_mask:
            blender_mask = np.asarray(source_mask.convert("RGBA"))[:, :, 3] > 0
        intersection = np.logical_and(projected_mask, blender_mask).sum()
        union = np.logical_or(projected_mask, blender_mask).sum()
        self.assertGreater(intersection / union, 0.97)
        self.assertEqual(normals.shape, (600, 800, 3))

        depth, lineart, projected_mask = auxiliary_images(mesh, anchors)
        projected_iou = np.logical_and(projected_mask, blender_mask).sum() / np.logical_or(projected_mask, blender_mask).sum()
        self.assertGreater(projected_iou, 0.97)
        self.assertEqual(depth.size, (800, 600))
        self.assertEqual(lineart.size, (800, 600))
        self.assertGreater(len(np.unique(np.asarray(depth))), 32)
        pixels = np.asarray(lineart)
        ink_ratio = np.count_nonzero(pixels < 100) / pixels.size
        self.assertGreater(ink_ratio, 0.001)
        self.assertLess(ink_ratio, 0.08)


if __name__ == "__main__":
    unittest.main()
