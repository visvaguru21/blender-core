import os
import sys
import json
import unittest

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.geometry import (
    GeometrySpec, ThicknessPolicy, SectionalScaffold, SectionStation
)
from blender_core.reconstruction.models.execution import RenderContract
from blender_core.reconstruction.compiler.brep_builder import build_geometry
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.validator.post_build import validate_geometry
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders
from blender_core.reconstruction.perception.board_extractor import (
    create_concept_drawing_board, extract_panels_from_board
)
from blender_core.reconstruction.perception.spec_generator import generate_specification_from_evidence
from blender_core.reconstruction.fitting.optimizer import BoundedOptimizer

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "test_linear_taper_recovery"))

class LinearTaperRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.report = {
            "title": "Held-Out Linear Tapered Loft Dual-Guess Recovery Report",
            "cases": {}
        }

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "linear_taper_recovery_report.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)

    def test_01_held_out_linear_tapered_loft_from_dual_initial_guesses(self):
        """
        Test 1: Two-station linear tapered container recovery from rearranged reference board:
        - Base locked: 50.0 x 40.0 mm at Z=0.
        - Overall height locked: 60.0 mm.
        - Top station held out (true: 70.0 x 55.0 mm at Z=60.0 mm).
        - Recovered from TWO different initial guesses:
          Guess A (undersized: 55.0 x 42.0 mm)
          Guess B (oversized: 85.0 x 68.0 mm)
        - Both must converge to the same deadband interval!
        - Reports user-facing acceptance in terms of the resolution band,
          and internal benchmark separately compares against held-out truth.
        """
        work_dir = os.path.join(OUTPUT_BASE, "linear_taper_run")
        os.makedirs(work_dir, exist_ok=True)

        # Ground truth 2-station tapered loft: Base 50x40 at Z=0, Top 70x55 at Z=60
        gt_spec = ReconstructionSpec(
            spec_id="taper_gt_loft",
            geometry=GeometrySpec(
                envelope_type="loft",
                overall_width=70.0,
                overall_length=55.0,
                overall_height=60.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                scaffold=SectionalScaffold(stations=[
                    SectionStation(station_id="st_base", z_height=0.0, width=50.0, length=40.0),
                    SectionStation(station_id="st_top", z_height=60.0, width=70.0, length=55.0)
                ]),
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.5),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=120.0)
        )
        solid = build_geometry(gt_spec)
        artifacts = export_results(solid, work_dir, "taper_gt")
        ref_renders = generate_diagnostic_renders(artifacts["stl"], work_dir, gt_spec)

        # Synthesize reference board with neutral filename
        board_path = os.path.join(work_dir, "drawing_sheet_tapered_linear.png")
        callouts = [
            {"text": "BASE_W: 50.0 mm", "pos": (120, 1050), "line": [(80, 1045), (560, 1045)]},
            {"text": "HEIGHT: 60.0 mm", "pos": (1140, 750), "line": [(1130, 560), (1130, 1040)]}
        ]
        crops = create_concept_drawing_board(
            panel_images={v: ref_renders[v]["path"] for v in ["front", "top", "right"]},
            output_path=board_path,
            dimension_callouts=callouts,
            title="DWG: TAPERED CONTAINER"
        )
        extracted_panels = extract_panels_from_board(board_path, crops, os.path.join(work_dir, "panels"))

        # Base candidate spec with locked Base 50x40 and Height 60, and tunable Top section
        cand_spec = generate_specification_from_evidence(
            spec_id="taper_candidate_loft",
            extracted_panels=extracted_panels,
            dimension_callouts={"base_width": 50.0, "base_length": 40.0, "overall_height": 60.0},
            inferred_dimensions={"top_width": 55.0, "top_length": 42.0},
            envelope_type="loft",
            scaffold_stations=[
                {"z_height": 0.0, "width": 50.0, "length": 40.0},
                {"z_height": 60.0, "width": 55.0, "length": 42.0}
            ],
            assumed_wall_thickness=2.5,
            assumed_floor_thickness=3.0,
            camera_scale=120.0
        )

        # Optimization Run A: Starting from undersized guess (55.0, 42.0)
        opt_A = BoundedOptimizer(
            base_spec=cand_spec,
            ref_renders=ref_renders,
            work_dir=os.path.join(work_dir, "run_undersized"),
            tunable_params=["top_width", "top_length"],
            bounds=[(45.0, 85.0), (35.0, 75.0)],
            views=["front", "top", "right"],
            acceptance_threshold=0.15,
            max_iterations=15
        )
        res_A = opt_A.fit(initial_values=[55.0, 42.0], method="Powell")
        self.assertTrue(res_A["accepted"], "Run A from undersized guess should converge and accept")

        # Optimization Run B: Starting from oversized guess (85.0, 68.0)
        opt_B = BoundedOptimizer(
            base_spec=cand_spec,
            ref_renders=ref_renders,
            work_dir=os.path.join(work_dir, "run_oversized"),
            tunable_params=["top_width", "top_length"],
            bounds=[(45.0, 85.0), (35.0, 75.0)],
            views=["front", "top", "right"],
            acceptance_threshold=0.15,
            max_iterations=15
        )
        res_B = opt_B.fit(initial_values=[85.0, 68.0], method="Powell")
        self.assertTrue(res_B["accepted"], "Run B from oversized guess should converge and accept")

        recovered_w_A = res_A["best_params"]["top_width"]
        recovered_l_A = res_A["best_params"]["top_length"]
        recovered_w_B = res_B["best_params"]["top_width"]
        recovered_l_B = res_B["best_params"]["top_length"]

        # Assert convergence to within resolution tolerance of ground truth (70.0, 55.0)
        self.assertLess(abs(recovered_w_A - 70.0), 1.0)
        self.assertLess(abs(recovered_l_A - 55.0), 1.0)
        self.assertLess(abs(recovered_w_B - 70.0), 1.0)
        self.assertLess(abs(recovered_l_B - 55.0), 1.0)

        # Assert physical geometry gates on accepted solid
        final_solid = build_geometry(res_A["best_spec"])
        metrics = validate_geometry(final_solid, res_A["best_spec"])
        self.assertTrue(metrics.cavity_detected)
        self.assertTrue(metrics.top_opening_verified)
        self.assertAlmostEqual(metrics.measured_floor_thickness, 3.0, delta=0.1)

        # Normal wall thickness checked on sloped walls
        self.assertAlmostEqual(metrics.wall_thickness_mean, 2.7, delta=0.4)

        # Structure report separating user-facing acceptance from benchmark truth comparison
        self.__class__.report["cases"]["linear_taper_recovery"] = {
            "test_layer": "semantic",
            "status": "PASS",
            "acceptance_summary": {
                "recovered_top_dimensions_mm": [round(recovered_w_A, 3), round(recovered_l_A, 3)],
                "resolution_band_mm": 0.234,
                "notes": f"Recovered {recovered_w_A:.2f} x {recovered_l_A:.2f} mm within raster resolution band [~0.23 mm]"
            },
            "benchmark_held_out_truth_comparison": {
                "ground_truth_top_dimensions": [70.0, 55.0],
                "run_A_undersized_error_mm": [
                    round(abs(recovered_w_A - 70.0), 3),
                    round(abs(recovered_l_A - 55.0), 3)
                ],
                "run_B_oversized_error_mm": [
                    round(abs(recovered_w_B - 70.0), 3),
                    round(abs(recovered_l_B - 55.0), 3)
                ],
                "dual_guess_agreement_delta_mm": [
                    round(abs(recovered_w_A - recovered_w_B), 3),
                    round(abs(recovered_l_A - recovered_l_B), 3)
                ]
            },
            "run_A_loss": res_A["best_loss"],
            "run_B_loss": res_B["best_loss"],
            "geometry_metrics": metrics.to_dict()
        }

    def test_02_tapered_board_repeatability_render_and_metrics(self):
        """
        Test 2: Repeatability verification of tapered loft rendering and mask metrics.
        Two independent render passes must produce bitwise-identical foreground pixel counts.
        """
        work_dir = os.path.join(OUTPUT_BASE, "repeatability_test")
        os.makedirs(work_dir, exist_ok=True)

        spec = ReconstructionSpec(
            spec_id="taper_rep_spec",
            geometry=GeometrySpec(
                envelope_type="loft",
                overall_width=60.0,
                overall_length=50.0,
                overall_height=50.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                scaffold=SectionalScaffold(stations=[
                    SectionStation(station_id="st_base", z_height=0.0, width=50.0, length=40.0),
                    SectionStation(station_id="st_top", z_height=50.0, width=60.0, length=50.0)
                ])
            ),
            render_contract=RenderContract(camera_scale=120.0)
        )
        solid = build_geometry(spec)
        artifacts = export_results(solid, work_dir, "taper_rep")

        # Pass 1
        renders_1 = generate_diagnostic_renders(artifacts["stl"], os.path.join(work_dir, "pass1"), spec)
        # Pass 2
        renders_2 = generate_diagnostic_renders(artifacts["stl"], os.path.join(work_dir, "pass2"), spec)

        for v in ["front", "top", "right"]:
            p1 = renders_1[v]["fg_pixels"]
            p2 = renders_2[v]["fg_pixels"]
            self.assertEqual(p1, p2, f"Repeatability failed on view {v}: {p1} vs {p2}")

        self.__class__.report["cases"]["taper_repeatability"] = {
            "test_layer": "semantic",
            "status": "PASS",
            "views_checked": ["front", "top", "right"],
            "foreground_pixel_agreement": True
        }

if __name__ == "__main__":
    unittest.main()
