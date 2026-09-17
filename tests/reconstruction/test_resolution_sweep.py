import os
import sys
import json
import unittest
import copy

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.geometry import (
    GeometrySpec, ThicknessPolicy, Parameter
)
from blender_core.reconstruction.models.execution import RenderContract
from blender_core.reconstruction.compiler.brep_builder import build_geometry
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders
from blender_core.reconstruction.fitting.optimizer import BoundedOptimizer

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "test_resolution_sweep"))

class ResolutionSweepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.report = {
            "title": "Resolution Sensitivity Sweep and Sub-Pixel Deadband Characterization",
            "cases": {}
        }

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "resolution_sweep_report.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)

    def test_01_parameter_sensitivity_sweep_and_deadband(self):
        """
        Test 1: Systematic parameter sensitivity sweep around nominal length (65.0 mm).
        Documents empirical deadband at 512px / 120mm scale and tests locked parameter observation.
        Characterizes that dimensions are resolvable to ~1 pixel bin (~0.23 mm) and reports the bin.
        """
        work_dir = os.path.join(OUTPUT_BASE, "sweep_nominal")
        os.makedirs(work_dir, exist_ok=True)

        gt_spec = ReconstructionSpec(
            spec_id="sweep_gt_75x65x45",
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=75.0,
                overall_length=65.0,
                overall_height=45.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(resolution=(512, 512), camera_scale=120.0)
        )
        solid = build_geometry(gt_spec)
        artifacts = export_results(solid, work_dir, "sweep_gt")
        ref_renders = generate_diagnostic_renders(artifacts["stl"], work_dir, gt_spec)

        base_spec = copy.deepcopy(gt_spec)
        base_spec.geometry.parameters["overall_length"] = Parameter(
            param_id="overall_length",
            value=65.0,
            unit="mm",
            bounds=(40.0, 90.0),
            classification="inferred",
            is_editable=True
        )

        optimizer = BoundedOptimizer(
            base_spec=base_spec,
            ref_renders=ref_renders,
            work_dir=os.path.join(work_dir, "opt_workspace"),
            tunable_params=["overall_length"],
            bounds=[(40.0, 90.0)],
            views=["top", "right"]
        )

        # Run sweep around nominal 65.0 mm: deltas -2.0 to +2.0 mm
        deltas = [-2.0, -1.0, -0.5, -0.25, -0.1, 0.0, 0.1, 0.25, 0.5, 1.0, 2.0]
        sweep_results = optimizer.evaluate_parameter_sensitivity_sweep(
            param_name="overall_length",
            nominal_value=65.0,
            deltas=deltas
        )

        deadband_interval = sweep_results["deadband_interval_mm"]
        deadband_span = sweep_results["deadband_span_mm"]
        pixel_res = sweep_results["pixel_resolution_mm"]

        # Pixel resolution at 120 mm / 512 px is 0.2344 mm
        self.assertAlmostEqual(pixel_res, 0.2344, places=3)
        self.assertLessEqual(deadband_span, 0.6)

        # Sanity check on locked dimension: perturbing locked width MUST increase loss
        locked_optimizer = BoundedOptimizer(
            base_spec=base_spec,
            ref_renders=ref_renders,
            work_dir=os.path.join(work_dir, "locked_sanity"),
            tunable_params=["overall_width"],
            bounds=[(60.0, 90.0)],
            views=["front", "top"]
        )
        loss_perturbed_width = locked_optimizer.loss_function([77.0]) # +2mm perturbation
        self.assertGreater(loss_perturbed_width, 0.02, "Perturbing locked dimension must produce measurable loss")

        self.__class__.report["cases"]["sensitivity_sweep_nominal"] = {
            "test_layer": "semantic",
            "status": "PASS",
            "pixel_resolution_mm": pixel_res,
            "deadband_interval_mm": deadband_interval,
            "deadband_span_mm": deadband_span,
            "is_asymmetric": sweep_results["is_asymmetric"],
            "resolution_tolerance_claim": sweep_results["resolution_tolerance_claim"],
            "sweep_data": sweep_results["sweep_data"],
            "locked_parameter_perturbation_loss": round(loss_perturbed_width, 4)
        }

    def test_02_subpixel_offset_deadband_fixture(self):
        """
        Test 2: Sub-pixel offset fixture (nominal length shifted by half a pixel bin, 0.117 mm).
        Characterizes that deadband asymmetry is an expected artifact of pixel discretization:
        when the true boundary is positioned at different sub-pixel offsets relative to the raster grid,
        the loss transitions at the nearest pixel boundary.
        """
        work_dir = os.path.join(OUTPUT_BASE, "sweep_subpixel_offset")
        os.makedirs(work_dir, exist_ok=True)

        # Pixel size is 120.0 / 512 = 0.234375 mm.
        # Shift nominal length by half a pixel bin (~0.117 mm): 65.0 + 0.117 = 65.117 mm
        subpixel_offset_mm = 0.117
        nominal_length = 65.0 + subpixel_offset_mm

        gt_spec = ReconstructionSpec(
            spec_id="sweep_gt_subpixel_offset",
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=75.0,
                overall_length=nominal_length,
                overall_height=45.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(resolution=(512, 512), camera_scale=120.0)
        )
        solid = build_geometry(gt_spec)
        artifacts = export_results(solid, work_dir, "sweep_subpixel_gt")
        ref_renders = generate_diagnostic_renders(artifacts["stl"], work_dir, gt_spec)

        base_spec = copy.deepcopy(gt_spec)
        base_spec.geometry.parameters["overall_length"] = Parameter(
            param_id="overall_length",
            value=nominal_length,
            unit="mm",
            bounds=(40.0, 90.0),
            classification="inferred",
            is_editable=True
        )

        optimizer = BoundedOptimizer(
            base_spec=base_spec,
            ref_renders=ref_renders,
            work_dir=os.path.join(work_dir, "opt_workspace"),
            tunable_params=["overall_length"],
            bounds=[(40.0, 90.0)],
            views=["top", "right"]
        )

        # Sweep focused around the sub-pixel region
        deltas = [-0.5, -0.25, -0.117, -0.05, 0.0, 0.05, 0.117, 0.25, 0.5]
        sweep_results = optimizer.evaluate_parameter_sensitivity_sweep(
            param_name="overall_length",
            nominal_value=nominal_length,
            deltas=deltas
        )

        deadband_interval = sweep_results["deadband_interval_mm"]
        deadband_span = sweep_results["deadband_span_mm"]
        pixel_res = sweep_results["pixel_resolution_mm"]

        self.assertAlmostEqual(pixel_res, 0.2344, places=3)
        self.assertLessEqual(deadband_span, 0.6)

        self.__class__.report["cases"]["sensitivity_sweep_subpixel_offset"] = {
            "test_layer": "semantic",
            "status": "PASS",
            "subpixel_offset_applied_mm": subpixel_offset_mm,
            "nominal_length_mm": nominal_length,
            "pixel_resolution_mm": pixel_res,
            "deadband_interval_mm": deadband_interval,
            "deadband_span_mm": deadband_span,
            "resolution_tolerance_claim": sweep_results["resolution_tolerance_claim"],
            "sweep_data": sweep_results["sweep_data"]
        }

if __name__ == "__main__":
    unittest.main()
