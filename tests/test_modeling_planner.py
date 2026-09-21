import unittest
import base64
import io
from blender_core.modeling.planner import (
    make_plan,
    compare_masks,
    stop_reason,
    reference_mask,
)


class PlannerTests(unittest.TestCase):
    def request(self, **kwargs):
        return dict(
            description="A cylinder",
            technique="cylinder",
            dimensions_mm=[20, 20, 30],
            **kwargs,
        )

    def test_capabilities_and_explicit_assumptions(self):
        p = make_plan(self.request())
        self.assertEqual(p["status"], "planned")
        self.assertTrue(p["assumptions"])
        self.assertTrue(p["unavailable"])
        self.assertEqual(p["plan_id"], make_plan(self.request())["plan_id"])

    def test_rejects_invalid_limits_and_unsupported_technique(self):
        for key, value in [
            ("max_iterations", 0),
            ("max_iterations", 4),
            ("max_seconds", float("nan")),
            ("max_seconds", 100),
        ]:
            with self.assertRaises(ValueError):
                make_plan(self.request(**{key: value}))
        req = self.request()
        req["technique"] = "sculpt"
        with self.assertRaises(ValueError):
            make_plan(req)

    def test_missing_empty_mismatched_evidence_rejected(self):
        for a, b in [
            ([], []),
            ([[False]], [[False]]),
            ([[True]], [[False]]),
            ([[True]], [[True, True]]),
        ]:
            with self.assertRaises(ValueError):
                compare_masks(a, b)
        self.assertEqual(
            compare_masks([[True, False]], [[True, False]])["silhouette_iou"], 1
        )

    def test_refinement_limits_stall_and_success(self):
        limits = dict(max_iterations=3, max_seconds=20)
        self.assertEqual(stop_reason([0.5], 0, 21, limits), "time_limit")
        self.assertEqual(stop_reason([0.2, 0.4, 0.6], 0, 1, limits), "iteration_limit")
        self.assertIn("stalled", stop_reason([0.5, 0.5], 0, 1, limits))
        self.assertEqual(stop_reason([0.98], 0, 1, limits), "silhouette_threshold_met")

    def png(self, empty=False, solid=False):
        from PIL import Image, ImageDraw

        img = Image.new("RGBA", (32, 32), (0, 0, 0, 255 if solid else 0))
        if not empty:
            ImageDraw.Draw(img).rectangle((8, 2, 23, 29), fill=(255, 255, 255, 255))
        out = io.BytesIO()
        img.save(out, format="PNG")
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()

    def test_reference_requires_visible_evidence(self):
        for data in [None, "bad", self.png(empty=True), self.png(solid=True)]:
            with self.assertRaises(ValueError):
                reference_mask(data)
        result = reference_mask(self.png())
        self.assertEqual(result["asymmetry_fraction"], 0)
        self.assertEqual(len(result["profile"]), 28)

    def test_automatic_planner_chooses_supported_technique_or_asks(self):
        request = dict(description="A solid cylinder", dimensions_mm=[10, 10, 20])
        self.assertEqual(make_plan(request)["technique"], "cylinder")
        request["description"] = "An ornate handle with a threaded attachment"
        result = make_plan(request)
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(result["questions"])
        request["description"] = "A box with a hole"
        self.assertEqual(make_plan(request)["status"], "blocked")
