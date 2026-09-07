import pytest
from blender_core.codegen.ir import NormalizedPart
from blender_core.runtime import (
    backend_request_to_executor_args,
    normalized_part_to_optimizer_spec,
    optimizer_spec_to_normalized_part,
    template_params_to_part_spec,
)


def test_optimizer_spec_to_normalized_part():
    opt_spec = {
        "name": "motor_bracket",
        "length_mm": 75.0,
        "width_mm": 45.0,
        "height_mm": 12.0,
        "wall_thickness_mm": 3.0,
        "material": "PETG",
        "intent": "functional",
        "features": [{"name": "mounting_hole", "type": "hole", "params": {"d": 4.0}}],
    }

    part, report = optimizer_spec_to_normalized_part(opt_spec)

    assert isinstance(part, NormalizedPart)
    assert part.length_mm == 75.0
    assert part.width_mm == 45.0
    assert part.height_mm == 12.0
    assert part.wall_mm == 3.0
    assert len(part.features) == 1

    assert report.source_schema == "OptimizerPartSpec"
    assert report.target_schema == "NormalizedPart"
    assert "material" in report.dropped_fields
    assert "intent" in report.dropped_fields
    assert "length_mm" in report.preserved_fields


def test_normalized_part_to_optimizer_spec():
    opt_spec = {
        "name": "base_plate",
        "length_mm": 120.0,
        "width_mm": 80.0,
        "height_mm": 5.0,
        "wall_thickness_mm": 2.5,
    }
    part, _ = optimizer_spec_to_normalized_part(opt_spec)

    payload, report = normalized_part_to_optimizer_spec(
        part, printer_profile="bambu_p1s_04", material_profile="PLA"
    )

    assert payload["printer_profile"] == "bambu_p1s_04"
    assert payload["material_profile"] == "PLA"
    assert payload["part"]["length_mm"] == 120.0
    assert payload["part"]["width_mm"] == 80.0
    assert payload["part"]["height_mm"] == 5.0
    assert payload["part"]["wall_thickness_mm"] == 2.5

    assert report.source_schema == "NormalizedPart"
    assert report.target_schema == "OptimizeRequest"
    assert "printer_profile" in report.generated_fields


def test_template_params_to_part_spec():
    params = {"length": 65.0, "width": 35.0, "height": 18.0, "wall": 2.0}
    spec, report = template_params_to_part_spec("cable_clip", params, backend="openscad")

    assert spec["id"] == "cable_clip_spec"
    assert spec["backend"] == "openscad"
    assert spec["dimensions"]["length"] == 65.0
    assert spec["dimensions"]["width"] == 35.0
    assert spec["dimensions"]["height"] == 18.0
    assert spec["dimensions"]["wall"] == 2.0

    assert report.source_schema == "TemplateParameters"
    assert report.target_schema == "PartSpec"
    assert "length" in report.preserved_fields


def test_backend_request_to_executor_args():
    req = {"task_id": "test_enclosure", "backend": "openscad"}
    args, report = backend_request_to_executor_args(req)

    assert args == ["cad", "export-stl", "test_enclosure", "--backend", "openscad"]
    assert report.source_schema == "BackendRequest"
    assert report.target_schema == "ExecutorArgs"
    assert "cli_command" in report.generated_fields
