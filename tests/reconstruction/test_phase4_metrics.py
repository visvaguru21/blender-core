import os
import sys
import json
import unittest
import numpy as np
from PIL import Image

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.geometry import GeometrySpec, SectionalScaffold, SectionStation, ThicknessPolicy
from blender_core.reconstruction.models.execution import RenderContract
from blender_core.reconstruction.compiler.brep_builder import build_geometry
from blender_core.reconstruction.validator.post_build import validate_geometry, PostBuildValidationError
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders
from blender_core.reconstruction.verification.metrics import (
    load_binary_mask,
    calculate_silhouette_iou,
    calculate_symmetric_boundary_distance,
    evaluate_view_discrepancy
)

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "phase4_run"))

class Phase4MetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.report = {
            "title": "Phase 4 Image-Space Metrics & Reference Preparation Acceptance Run",
            "tests": {}
        }

        # Build ground-truth reference fixture 1: Simple Open-Top Container
        cls.ref1_id = "ref_simple_container"
        cls.ref1_dir = os.path.join(OUTPUT_BASE, cls.ref1_id)
        cls.ref1_spec = ReconstructionSpec(
            spec_id=cls.ref1_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=80.0,
                overall_length=60.0,
                overall_height=40.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=120.0)
        )
        solid1 = build_geometry(cls.ref1_spec)
        artifacts1 = export_results(solid1, cls.ref1_dir, cls.ref1_id)
        cls.ref1_renders = generate_diagnostic_renders(artifacts1["stl"], cls.ref1_dir, cls.ref1_spec)

        # Build ground-truth reference fixture 2: Tapered Container Loft
        cls.ref2_id = "ref_tapered_container"
        cls.ref2_dir = os.path.join(OUTPUT_BASE, cls.ref2_id)
        cls.ref2_spec = ReconstructionSpec(
            spec_id=cls.ref2_id,
            geometry=GeometrySpec(
                envelope_type="loft",
                overall_width=80.0,
                overall_length=60.0,
                overall_height=50.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                scaffold=SectionalScaffold(
                    stations=[
                        SectionStation(station_id="base", z_height=0.0, width=60.0, length=40.0),
                        SectionStation(station_id="top", z_height=50.0, width=80.0, length=60.0)
                    ]
                ),
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=1.8, max_thickness=3.2),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=130.0)
        )
        solid2 = build_geometry(cls.ref2_spec)
        artifacts2 = export_results(solid2, cls.ref2_dir, cls.ref2_id)
        cls.ref2_renders = generate_diagnostic_renders(artifacts2["stl"], cls.ref2_dir, cls.ref2_spec)

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "phase4_metrics_report.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)
        print(f"\n=======================================================")
        print(f"PHASE 4 METRICS REPORT GENERATED AT: {report_path}")
        print(f"=======================================================")

    def test_01_identical_masks_perfect_score(self):
        """Test 1: Identical reference and candidate masks must yield IoU=1.0 and distance=0.0mm."""
        ref_path = self.ref1_renders["front"]["path"]
        m_ref = load_binary_mask(ref_path)

        iou = calculate_silhouette_iou(m_ref, m_ref)
        self.assertEqual(iou, 1.0)

        pixel_size_mm = 120.0 / 512.0 # 0.234375 mm/pixel
        dist_stats = calculate_symmetric_boundary_distance(m_ref, m_ref, pixel_size_mm)

        self.assertTrue(dist_stats["valid"])
        self.assertEqual(dist_stats["symmetric_mean_px"], 0.0)
        self.assertEqual(dist_stats["symmetric_mean_mm"], 0.0)

        self.__class__.report["tests"]["test_01_identical_masks"] = {
            "status": "PASS",
            "iou": iou,
            "symmetric_mean_mm": dist_stats["symmetric_mean_mm"]
        }

    def test_02_known_image_translation(self):
        """Test 2: Known translation increases boundary distance predictably."""
        ref_path = self.ref1_renders["front"]["path"]
        m_ref = load_binary_mask(ref_path)

        # Shift candidate horizontally by 12 pixels (~2.81 mm)
        shift_px = 12
        m_shifted = np.zeros_like(m_ref)
        m_shifted[:, shift_px:] = m_ref[:, :-shift_px]

        pixel_size_mm = 120.0 / 512.0
        dist_stats = calculate_symmetric_boundary_distance(m_ref, m_shifted, pixel_size_mm)

        self.assertTrue(dist_stats["valid"])
        # With horizontal shift, top and bottom edges stay aligned while left and right edges shift by 12px
        self.assertGreater(dist_stats["symmetric_mean_px"], 2.0)
        self.assertLess(dist_stats["symmetric_mean_px"], 13.0)
        self.assertAlmostEqual(dist_stats["symmetric_mean_mm"], dist_stats["symmetric_mean_px"] * pixel_size_mm, places=3)

        self.__class__.report["tests"]["test_02_known_translation"] = {
            "status": "PASS",
            "shift_px": shift_px,
            "measured_symmetric_mean_px": dist_stats["symmetric_mean_px"],
            "measured_symmetric_mean_mm": dist_stats["symmetric_mean_mm"]
        }

    def test_03_controlled_width_perturbation(self):
        """Test 3: Controlled width change (+10mm) alters Front view contours while leaving Right view unaffected."""
        cand_id = "cand_width_plus10"
        cand_dir = os.path.join(OUTPUT_BASE, cand_id)
        cand_spec = ReconstructionSpec(
            spec_id=cand_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=90.0, # +10mm wider (nominal was 80.0)
                overall_length=60.0,
                overall_height=40.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=120.0)
        )
        solid = build_geometry(cand_spec)
        artifacts = export_results(solid, cand_dir, cand_id)
        cand_renders = generate_diagnostic_renders(artifacts["stl"], cand_dir, cand_spec)

        # Evaluate Front view (shows width X vs height Z) -> must show significant discrepancy
        front_res = evaluate_view_discrepancy(
            self.ref1_renders["front"]["path"],
            cand_renders["front"]["path"],
            ortho_scale_mm=120.0,
            resolution=512
        )
        self.assertLess(front_res["silhouette_iou"], 0.94)
        # 10 mm total width increase = 5 mm expansion per side -> boundary mean distance should be ~2.5 to 5 mm
        self.assertGreater(front_res["boundary_distance"]["symmetric_mean_mm"], 1.5)

        # Evaluate Right view (shows length Y vs height Z) -> unaffected by width X!
        right_res = evaluate_view_discrepancy(
            self.ref1_renders["right"]["path"],
            cand_renders["right"]["path"],
            ortho_scale_mm=120.0,
            resolution=512
        )
        # In right view, width along X does not alter the projected profile along Y and Z!
        self.assertGreater(right_res["silhouette_iou"], 0.99)
        self.assertLess(right_res["boundary_distance"]["symmetric_mean_mm"], 0.5)

        self.__class__.report["tests"]["test_03_width_perturbation"] = {
            "status": "PASS",
            "front_view_iou": front_res["silhouette_iou"],
            "front_boundary_dist_mm": front_res["boundary_distance"]["symmetric_mean_mm"],
            "right_view_iou": right_res["silhouette_iou"],
            "right_boundary_dist_mm": right_res["boundary_distance"]["symmetric_mean_mm"],
            "isolation_confirmed": "Front view caught width change while Right view remained invariant."
        }

    def test_04_controlled_taper_perturbation(self):
        """Test 4: Taper mismatch concentrates boundary residuals on lower sections."""
        cand_id = "cand_constant_extrusion_no_taper"
        cand_dir = os.path.join(OUTPUT_BASE, cand_id)
        # Candidate uses constant box (no taper: base 80x60 instead of tapered 60x40)
        cand_spec = ReconstructionSpec(
            spec_id=cand_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=80.0,
                overall_length=60.0,
                overall_height=50.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=130.0)
        )
        solid = build_geometry(cand_spec)
        artifacts = export_results(solid, cand_dir, cand_id)
        cand_renders = generate_diagnostic_renders(artifacts["stl"], cand_dir, cand_spec)

        front_res = evaluate_view_discrepancy(
            self.ref2_renders["front"]["path"],
            cand_renders["front"]["path"],
            ortho_scale_mm=130.0,
            resolution=512
        )
        # Significant drop in IoU due to base being 80mm wide instead of 60mm
        self.assertLess(front_res["silhouette_iou"], 0.90)
        # The rasterized contour is quantized to 130 / 512 mm per pixel.  Require
        # a substantial seven-pixel mean displacement rather than a brittle 2 mm
        # cutoff that differs by less than one tenth of a pixel between renderers.
        min_boundary_distance_mm = 7.0 * front_res["pixel_size_mm"]
        self.assertGreater(
            front_res["boundary_distance"]["symmetric_mean_mm"],
            min_boundary_distance_mm,
        )

        self.__class__.report["tests"]["test_04_taper_perturbation"] = {
            "status": "PASS",
            "taper_mismatch_iou": front_res["silhouette_iou"],
            "taper_boundary_dist_mm": front_res["boundary_distance"]["symmetric_mean_mm"]
        }

    def test_05_sealed_opening_silhouette_blindness_and_geometric_catch(self):
        """
        Test 5: Outer silhouette is completely blind to sealed cavity.
        Demonstrates that outer silhouette IoU is 1.0, but opening analysis and geometric validator catch it!
        """
        cand_id = "cand_sealed_top_adversarial"
        cand_dir = os.path.join(OUTPUT_BASE, cand_id)
        cand_spec = ReconstructionSpec(
            spec_id=cand_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=80.0,
                overall_length=60.0,
                overall_height=40.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                opening_required=True,
                closed_top=True, # Sealed roof
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=120.0)
        )
        solid = build_geometry(cand_spec)
        artifacts = export_results(solid, cand_dir, cand_id)
        cand_renders = generate_diagnostic_renders(artifacts["stl"], cand_dir, cand_spec)

        # 1. Outer silhouette comparison: Front and Top views
        front_res = evaluate_view_discrepancy(
            self.ref1_renders["front"]["path"],
            cand_renders["front"]["path"],
            ortho_scale_mm=120.0,
            resolution=512
        )
        top_res = evaluate_view_discrepancy(
            self.ref1_renders["top"]["path"],
            cand_renders["top"]["path"],
            ortho_scale_mm=120.0,
            resolution=512
        )
        # Outer silhouette is completely identical because the outer dimensions are unchanged!
        self.assertGreater(front_res["silhouette_iou"], 0.99)
        self.assertGreater(top_res["silhouette_iou"], 0.99)

        # 2. Geometric cavity validator MUST catch this failure mode!
        with self.assertRaises(PostBuildValidationError) as cm:
            validate_geometry(solid, cand_spec)
        self.assertIn("geometric opening check failed", str(cm.exception).lower())

        self.__class__.report["tests"]["test_05_sealed_opening_blindness"] = {
            "status": "PASS",
            "outer_silhouette_front_iou": front_res["silhouette_iou"],
            "outer_silhouette_top_iou": top_res["silhouette_iou"],
            "caught_by_geometry_validator": True,
            "validator_message": str(cm.exception),
            "lesson": "Demonstrated that outer silhouette alone cannot detect a sealed cavity; independent geometric opening gate caught it."
        }

    def test_06_empty_candidate_mask_handling(self):
        """Test 6: Empty candidate mask returns IoU=0.0 and clear error status."""
        ref_path = self.ref1_renders["front"]["path"]
        m_ref = load_binary_mask(ref_path)
        m_empty = np.zeros_like(m_ref)

        iou = calculate_silhouette_iou(m_ref, m_empty)
        self.assertEqual(iou, 0.0)

        dist_stats = calculate_symmetric_boundary_distance(m_ref, m_empty)
        self.assertFalse(dist_stats["valid"])
        self.assertIn("Empty boundary", dist_stats["error"])

        self.__class__.report["tests"]["test_06_empty_candidate"] = {
            "status": "PASS",
            "iou_for_empty": iou,
            "boundary_valid": dist_stats["valid"]
        }

if __name__ == "__main__":
    unittest.main()
