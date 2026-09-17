import os
import sys
import json
import unittest

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.geometry import (
    GeometrySpec, SectionalScaffold, SectionStation, ThicknessPolicy, Parameter
)
from blender_core.reconstruction.models.execution import RenderContract
from blender_core.reconstruction.compiler.brep_builder import build_geometry
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders
from blender_core.reconstruction.fitting.optimizer import BoundedOptimizer

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "phase5_run"))

class Phase5FittingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.report = {
            "title": "Phase 5 Bounded Numerical Fitting Acceptance Run",
            "tests": {}
        }

        # Build ground-truth reference: 80.0 x 60.0 container
        cls.ref_id = "ref_target_80x60"
        cls.ref_dir = os.path.join(OUTPUT_BASE, cls.ref_id)
        cls.ref_spec = ReconstructionSpec(
            spec_id=cls.ref_id,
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
        solid = build_geometry(cls.ref_spec)
        artifacts = export_results(solid, cls.ref_dir, cls.ref_id)
        cls.ref_renders = generate_diagnostic_renders(artifacts["stl"], cls.ref_dir, cls.ref_spec)

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "phase5_fitting_report.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)
        print(f"\n=======================================================")
        print(f"PHASE 5 FITTING REPORT GENERATED AT: {report_path}")
        print(f"=======================================================")

    def test_01_parameter_recovery_and_acceptance(self):
        """Test 1: Recovery from perturbed parameters and verified acceptance."""
        work_dir = os.path.join(OUTPUT_BASE, "fit_run_80x60")
        init_width = 74.0
        init_length = 55.0

        base_spec = ReconstructionSpec(
            spec_id="candidate_perturbed",
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=init_width,
                overall_length=init_length,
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

        optimizer = BoundedOptimizer(
            base_spec=base_spec,
            ref_renders=self.ref_renders,
            work_dir=work_dir,
            tunable_params=["overall_width", "overall_length"],
            bounds=[(65.0, 95.0), (45.0, 75.0)],
            views=["front", "top"],
            acceptance_threshold=0.15,
            max_iterations=12
        )

        initial_loss = optimizer.loss_function([init_width, init_length])
        result = optimizer.fit(initial_values=[init_width, init_length])

        self.assertTrue(result["accepted"])
        self.assertEqual(result["status"], "accepted_against_supplied_constraints")
        self.assertLess(result["best_loss"], 0.15)
        self.assertLess(abs(result["best_params"]["overall_width"] - 80.0), 1.0)
        self.assertLess(abs(result["best_params"]["overall_length"] - 60.0), 1.0)

        self.__class__.report["tests"]["test_01_parameter_recovery"] = {
            "status": "PASS",
            "initial_loss": round(initial_loss, 4),
            "final_best_loss": result["best_loss"],
            "acceptance_status": result["status"],
            "best_recovered_params": result["best_params"]
        }

    def test_02_bounds_enforcement(self):
        """Test 2: Parameter bounds are strictly respected even if true optimum lies outside."""
        work_dir = os.path.join(OUTPUT_BASE, "bounds_test")
        base_spec = ReconstructionSpec(
            spec_id="candidate_bounded",
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=70.0,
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

        # True target is 80.0, but we restrict upper bound to 75.0
        upper_bound = 75.0
        optimizer = BoundedOptimizer(
            base_spec=base_spec,
            ref_renders=self.ref_renders,
            work_dir=work_dir,
            tunable_params=["overall_width"],
            bounds=[(65.0, upper_bound)],
            views=["front"],
            max_iterations=6
        )

        result = optimizer.fit(initial_values=[70.0])
        self.assertLessEqual(
            result["best_params"]["overall_width"],
            upper_bound + 1e-4,
            f"Optimizer exceeded upper bound {upper_bound}: got {result['best_params']['overall_width']}"
        )

        self.__class__.report["tests"]["test_02_bounds_enforcement"] = {
            "status": "PASS",
            "upper_bound": upper_bound,
            "fitted_param_within_bounds": result["best_params"]["overall_width"]
        }

    def test_03_locked_parameter_immutability(self):
        """Test 3: Locked authoritative dimensions cannot be added to tunable_params and remain immutable."""
        work_dir = os.path.join(OUTPUT_BASE, "locked_param_test")
        base_spec = ReconstructionSpec(
            spec_id="candidate_locked",
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=74.0,
                overall_length=60.0,
                overall_height=40.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                parameters={
                    "overall_height": Parameter(param_id="overall_height", value=40.0, is_editable=False) # LOCKED
                },
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=120.0)
        )

        # Attempting to tune locked overall_height must fail initialization
        with self.assertRaises(ValueError) as cm:
            BoundedOptimizer(
                base_spec=base_spec,
                ref_renders=self.ref_renders,
                work_dir=work_dir,
                tunable_params=["overall_height"],
                bounds=[(30.0, 50.0)]
            )
        self.assertIn("locked", str(cm.exception).lower())

        # Tuning overall_width preserves locked overall_height
        optimizer = BoundedOptimizer(
            base_spec=base_spec,
            ref_renders=self.ref_renders,
            work_dir=work_dir,
            tunable_params=["overall_width"],
            bounds=[(70.0, 85.0)],
            views=["front"],
            max_iterations=4
        )
        result = optimizer.fit(initial_values=[74.0])
        self.assertEqual(result["best_spec"].geometry.overall_height, 40.0)

        self.__class__.report["tests"]["test_03_locked_parameters"] = {
            "status": "PASS",
            "locked_parameter_immutable": True
        }

    def test_04_budget_exhaustion_reports_not_converged(self):
        """Test 4: Budget exhaustion returns not_converged instead of false acceptance."""
        work_dir = os.path.join(OUTPUT_BASE, "budget_exhaust_test")
        base_spec = ReconstructionSpec(
            spec_id="candidate_exhaustion",
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=65.0, # Far from 80.0
                overall_length=45.0,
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

        # Restrict iterations to 2 with strict threshold 0.05
        optimizer = BoundedOptimizer(
            base_spec=base_spec,
            ref_renders=self.ref_renders,
            work_dir=work_dir,
            tunable_params=["overall_width"],
            bounds=[(60.0, 90.0)],
            views=["front"],
            acceptance_threshold=0.05,
            max_iterations=2
        )

        result = optimizer.fit(initial_values=[65.0])
        self.assertFalse(result["accepted"])
        self.assertEqual(result["status"], "not_converged")
        self.assertIsNotNone(result["best_spec"]) # Best candidate preserved

        self.__class__.report["tests"]["test_04_budget_exhaustion"] = {
            "status": "PASS",
            "result_status": result["status"],
            "best_spec_preserved": bool(result["best_spec"] is not None)
        }

if __name__ == "__main__":
    unittest.main()
