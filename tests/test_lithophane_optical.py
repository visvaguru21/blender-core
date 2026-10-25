"""Unit tests for optical DSP, deconvolution, Beer-Lambert mapping, and error diffusion."""

import math
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageCms, ImageOps

from blender_core.lithophane import (
    FilamentProfile,
    LithophaneSpec,
    apply_beer_lambert_mapping,
    apply_thickness_error_diffusion,
    get_filament_profile,
    list_filament_profiles,
    load_and_resample_image,
    process_image_to_thickness,
    richardson_lucy_deconvolution,
    solve_extinction_coefficient,
)


class TestLithophaneOptical(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp_dir.name)

        # Create a synthetic 100x100 test image with a gradient
        gradient = np.linspace(0, 255, 100, dtype=np.uint8)
        img_array = np.tile(gradient, (100, 1))
        self.test_img_path = self.tmp_path / "gradient_test.png"
        Image.fromarray(img_array).save(self.test_img_path)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_filament_database(self):
        profiles = list_filament_profiles()
        self.assertGreaterEqual(len(profiles), 4)

        white = get_filament_profile("bambu_pla_basic_white")
        self.assertEqual(white.filament_id, "bambu_pla_basic_white")
        self.assertGreater(white.extinction_coeff_mu, 1.0)
        self.assertGreater(white.ior, 1.4)
        self.assertEqual(white.recommended_layer_height, 0.08)

        # Fallback test
        unknown = get_filament_profile("non_existent_filament")
        self.assertEqual(unknown.filament_id, "generic_lithophane_pla_white")

        litho_pla = get_filament_profile("generic_lithophane_pla_white")
        self.assertEqual(litho_pla.recommended_t_min, 0.8)
        self.assertEqual(litho_pla.recommended_t_max, 3.0)
        self.assertEqual(litho_pla.calibration_status, "uncalibrated_estimate")

    def test_image_loading_and_resampling(self):
        rgb, lum = load_and_resample_image(
            image_path=self.test_img_path,
            target_width_mm=30.0,
            target_height_mm=30.0,
            pitch_mm=0.5,
        )
        # Endpoint-inclusive sampling keeps spacing at or below the requested pitch.
        self.assertEqual(rgb.shape, (61, 61, 3))
        self.assertEqual(lum.shape, (61, 61))
        self.assertTrue(np.all(lum >= 0.0) and np.all(lum <= 1.0))
        # Gradient should increase along columns
        self.assertLess(lum[30, 5], lum[30, 55])

    def test_preserve_aspect_adds_padding_instead_of_stretching(self):
        portrait = np.zeros((80, 40, 3), dtype=np.uint8)
        portrait[:, :, 0] = 255
        portrait_path = self.tmp_path / "portrait.png"
        Image.fromarray(portrait).save(portrait_path)

        rgb, _lum, metadata = load_and_resample_image(
            image_path=portrait_path,
            target_width_mm=40.0,
            target_height_mm=40.0,
            pitch_mm=1.0,
            aspect_mode="preserve",
            return_metadata=True,
        )
        self.assertEqual(rgb.shape, (41, 41, 3))
        self.assertEqual(metadata["source_size_px"], [40, 80])
        self.assertAlmostEqual(metadata["source_pixels_per_mm"], 2.0)
        self.assertAlmostEqual(metadata["source_upsample_ratio"], 0.5)
        # Portrait remains narrow with white side padding; it is not widened.
        self.assertTrue(np.all(rgb[20, 0] > 0.99))
        self.assertGreater(rgb[20, 20, 0], 0.99)
        self.assertLess(rgb[20, 20, 1], 0.01)

    def test_icc_tagged_png_preserves_alpha_before_white_composite(self):
        image = Image.new("RGBA", (2, 2), (0, 0, 0, 0))
        image.putpixel((0, 0), (255, 0, 0, 255))
        path = self.tmp_path / "profiled-alpha.png"
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
        image.save(path, icc_profile=profile.tobytes())

        rgb, _lum, metadata = load_and_resample_image(
            path, 10.0, 10.0, 10.0, return_metadata=True,
        )
        self.assertTrue(metadata["icc_applied"])
        self.assertTrue(np.all(rgb[-1, -1] > 0.99))
        self.assertGreater(rgb[0, 0, 0], 0.99)
        self.assertLess(rgb[0, 0, 1], 0.01)

    def test_exif_orientation_is_applied_once(self):
        source = Image.fromarray(np.array([
            [0, 30], [90, 120], [180, 255],
        ], dtype=np.uint8), mode="L")
        exif = Image.Exif()
        exif[274] = 6
        path = self.tmp_path / "oriented.png"
        source.save(path, exif=exif)
        _rgb, luminance, metadata = load_and_resample_image(
            path, 20.0, 10.0, 10.0, aspect_mode="crop", return_metadata=True,
        )
        self.assertEqual(metadata["source_size_px"], [2, 3])
        self.assertEqual(metadata["oriented_size_px"], [3, 2])
        self.assertEqual(metadata["exif_orientation"], 6)
        with Image.open(path) as original:
            expected = np.asarray(ImageOps.exif_transpose(original).resize((3, 2), Image.Resampling.LANCZOS))
        # The oriented asymmetric pattern keeps its bright corner in the
        # expected position after exactly one transpose.
        self.assertEqual(int(np.unravel_index(np.argmax(luminance), luminance.shape)[1]), int(np.unravel_index(np.argmax(expected), expected.shape)[1]))

    def test_rotation_then_mirror_matches_recorded_transform(self):
        pixels = np.array([
            [[255, 0, 0], [0, 255, 0]],
            [[0, 0, 255], [255, 255, 255]],
        ], dtype=np.uint8)
        path = self.tmp_path / "asymmetric.png"
        Image.fromarray(pixels, mode="RGB").save(path)
        rgb, _lum, metadata = load_and_resample_image(
            path, 10.0, 10.0, 10.0,
            rotation_deg=90, mirror_horizontal=True, return_metadata=True,
        )
        np.testing.assert_allclose(rgb, np.fliplr(np.rot90(pixels, -1)) / 255.0)
        self.assertEqual(metadata["rotation_deg"], 90)
        self.assertTrue(metadata["mirror_horizontal"])

    def test_richardson_lucy_deconvolution(self):
        # Create a step edge
        step = np.zeros((32, 32), dtype=np.float32)
        step[:, 16:] = 1.0

        deconv = richardson_lucy_deconvolution(step, psf_sigma_px=1.0, iterations=4)
        self.assertEqual(deconv.shape, (32, 32))
        self.assertTrue(np.all(deconv >= 0.0) and np.all(deconv <= 1.0))
        self.assertTrue(np.all(np.isfinite(deconv)))

    def test_beer_lambert_mapping_monotonicity(self):
        lum = np.linspace(0.0, 1.0, 50, dtype=np.float32)
        thick = apply_beer_lambert_mapping(lum, mu=1.38, t_min=0.8, t_max=3.0, gamma=2.0)

        # Dark (L=0) must be thickest (3.0mm)
        self.assertAlmostEqual(thick[0], 3.0, places=2)
        # Bright (L=1.0) must be thinnest (0.8mm)
        self.assertAlmostEqual(thick[-1], 0.8, places=2)

        # Strictly monotonically decreasing thickness as brightness increases
        diffs = np.diff(thick)
        self.assertTrue(np.all(diffs <= 1e-5), "Thickness must decrease monotonically with brightness")

    def test_thickness_error_diffusion_quantization(self):
        lh = 0.08
        continuous = np.linspace(0.8, 3.0, 100).reshape(10, 10).astype(np.float32)
        dithered = apply_thickness_error_diffusion(continuous, layer_height=lh, min_thickness=0.8, max_thickness=3.0)

        self.assertEqual(dithered.shape, continuous.shape)
        # Check that values are within bounds
        self.assertTrue(np.all(dithered >= 0.79))
        self.assertTrue(np.all(dithered <= 3.01))

        # Check quantization to multiples of layer height (within floating precision)
        multiples = dithered / lh
        rem = np.abs(multiples - np.round(multiples))
        self.assertTrue(np.all(rem < 1e-4), "Every dithered thickness must be an integer multiple of layer height")

    def test_extinction_solver(self):
        # True values: mu = 1.40, I0 = 1.0
        steps = [0.4, 0.8, 1.2, 1.6, 2.0, 2.4, 2.8, 3.2]
        true_intensities = [math.exp(-1.40 * t) for t in steps]

        res = solve_extinction_coefficient(true_intensities, steps)
        self.assertAlmostEqual(res["extinction_coeff_mu"], 1.40, places=1)
        self.assertGreater(res["recommended_t_min"], 0.5)
        self.assertLess(res["recommended_t_max"], 4.0)


if __name__ == "__main__":
    unittest.main()
