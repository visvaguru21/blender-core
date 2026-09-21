"""Unit tests for CMYKW subtractive color decomposition and multi-body 3MF packaging."""

from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np
import trimesh

from blender_core.lithophane import (
    ColorMode,
    LithophaneSpec,
    MountType,
    ShapeType,
    build_3mf_package,
    decompose_cmykw_layers,
    generate_lithophane_mesh,
)


class TestLithophaneColor(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp_dir.name)

        # 16x16 test RGB grid: Left half Cyan, Right half Red
        self.rgb_grid = np.zeros((16, 16, 3), dtype=np.float32)
        # Cyan: R=0, G=1, B=1
        self.rgb_grid[:, :8] = [0.0, 1.0, 1.0]
        # Red: R=1, G=0, B=0
        self.rgb_grid[:, 8:] = [1.0, 0.0, 0.0]

        self.spec = LithophaneSpec(
            shape=ShapeType.FLAT,
            width_mm=40.0,
            height_mm=40.0,
            min_thickness_mm=0.8,
            max_thickness_mm=2.8,
            layer_height_mm=0.08,
            white_base_thickness_mm=0.80,
            color_mode=ColorMode.CMYKW_SUBTRACTIVE,
            add_mouse_ears=False,
        )

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_cmykw_layer_decomposition(self):
        layers = decompose_cmykw_layers(self.rgb_grid, self.spec)

        self.assertIn("white", layers)
        self.assertIn("cyan", layers)
        self.assertIn("magenta", layers)
        self.assertIn("yellow", layers)

        for name, thick in layers.items():
            self.assertEqual(thick.shape, (16, 16), f"Layer '{name}' shape mismatch")
            self.assertTrue(np.all(thick >= 0.0), f"Layer '{name}' has negative thickness")

        # In the Red region (cols 8:):
        # Red requires Magenta + Yellow, zero Cyan!
        cyan_red_zone = layers["cyan"][:, 8:]
        magenta_red_zone = layers["magenta"][:, 8:]
        yellow_red_zone = layers["yellow"][:, 8:]

        self.assertTrue(np.all(cyan_red_zone < 0.01), "Cyan must be near zero in red zone")
        self.assertTrue(np.all(magenta_red_zone > 0.1), "Magenta must be present in red zone")
        self.assertTrue(np.all(yellow_red_zone > 0.1), "Yellow must be present in red zone")

        # In the Cyan region (cols :8):
        # Cyan requires Cyan, zero Magenta or Yellow!
        cyan_zone_cyan = layers["cyan"][:, :8]
        cyan_zone_magenta = layers["magenta"][:, :8]
        cyan_zone_yellow = layers["yellow"][:, :8]

        self.assertTrue(np.all(cyan_zone_cyan > 0.1), "Cyan must be present in cyan zone")
        self.assertTrue(np.all(cyan_zone_magenta < 0.01), "Magenta must be near zero in cyan zone")
        self.assertTrue(np.all(cyan_zone_yellow < 0.01), "Yellow must be near zero in cyan zone")

    def test_zero_thickness_color_bodies_are_not_release_geometry(self):
        layers = decompose_cmykw_layers(self.rgb_grid, self.spec)
        cyan_spec = LithophaneSpec.from_dict(self.spec.to_dict())
        cyan_spec.mount_type = MountType.NONE
        cyan_spec.border_width_mm = 0.0
        v, f = generate_lithophane_mesh(layers["cyan"], cyan_spec)
        mesh = trimesh.Trimesh(vertices=v, faces=f, process=False)
        self.assertGreater(np.count_nonzero(mesh.area_faces <= 1e-10), 0)


if __name__ == "__main__":
    unittest.main()
