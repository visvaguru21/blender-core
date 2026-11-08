"""Opt-in lamp assembly contracts and ordinary-panel compatibility."""

import io
from pathlib import Path

import numpy as np
from PIL import Image
import pytest

from blender_core.lithophane import LithophaneSpec, generate_lithophane_mesh, get_preset_catalog
from blender_core.runtime.web_api import generate_lithophane_job


def adapter_spec():
    return next(p["spec"] for p in get_preset_catalog() if p["id"] == "joyvision_arc_90x120").copy()


def source_image():
    data = io.BytesIO()
    Image.fromarray(np.arange(200, dtype=np.uint8).reshape(20, 10)).save(data, format="PNG")
    return data.getvalue()


def test_adapter_is_opt_in_and_preset_round_trips():
    assert LithophaneSpec().lamp_adapter_id is None
    spec = LithophaneSpec.from_dict(adapter_spec())
    assert spec.lamp_adapter_id == "philips_joyvision_27_32_v1"
    assert LithophaneSpec.from_dict(spec.to_dict()) == spec
    for preset in get_preset_catalog():
        if preset.get("kind") == "photo_panel" and preset["id"] not in ("joyvision_arc_90x120", "joyvision_arc_120x80"):
            assert preset["spec"]["lamp_adapter_id"] is None


@pytest.mark.parametrize("change", [
    {"lamp_adapter_id": "unknown"}, {"lamp_adapter_id": ""}, {"lamp_adapter_id": False},
    {"shape": "flat"}, {"arc_angle_deg": 90}, {"width_mm": 120}, {"height_mm": 90},
    {"mount_type": "none", "border_width_mm": 0}, {"border_width_mm": 2},
    {"frame_thickness_mm": 4}, {"max_thickness_mm": 3.1}, {"pitch_mm": 0.1},
    {"buttress": {"enabled": True}}, {"add_mouse_ears": True},
    {"color_mode": "cmykw_subtractive"},
])
def test_incompatible_adapter_settings_fail_early(change):
    with pytest.raises(ValueError, match="adapter|lamp_adapter_id"):
        LithophaneSpec.from_dict({**adapter_spec(), **change})


@pytest.mark.parametrize("pitch", [.25, .35])
def test_supported_sampling_preserves_profile(pitch):
    spec = LithophaneSpec.from_dict({**adapter_spec(), "pitch_mm": pitch})
    assert spec.width_mm == 90 and spec.height_mm == 120
    assert spec.arc_angle_deg == 120


def test_adapter_cannot_silently_export_without_blender(tmp_path):
    with pytest.raises(ValueError, match="requires Blender"):
        generate_lithophane_job(source_image(), adapter_spec(), tmp_path)
    assert not (tmp_path / "artifacts").exists()
    with pytest.raises(ValueError, match="mesh-only generator"):
        generate_lithophane_mesh(np.ones((3, 4)), LithophaneSpec.from_dict(adapter_spec()))


def test_omitted_and_disabled_adapter_produce_identical_ordinary_exports(tmp_path):
    spec = {"shape": "curved_arc", "width_mm": 20, "height_mm": 30, "pitch_mm": 1,
            "arc_angle_deg": 120, "mount_type": "frame_border", "border_width_mm": 3}
    plain = generate_lithophane_job(source_image(), spec, tmp_path)
    disabled = generate_lithophane_job(source_image(), {**spec, "lamp_adapter_id": None}, tmp_path)
    for key in ("stl_path", "threemf_path"):
        # 3MF ZIP timestamps can differ; compare payloads rather than container metadata.
        if key == "threemf_path":
            import zipfile
            with zipfile.ZipFile(tmp_path / plain[key]) as a, zipfile.ZipFile(tmp_path / disabled[key]) as b:
                assert a.namelist() == b.namelist()
                assert all(a.read(name) == b.read(name) for name in a.namelist())
        else:
            assert (tmp_path / plain[key]).read_bytes() == (tmp_path / disabled[key]).read_bytes()
    assert "lamp_adapter" not in disabled
    assert "collar_preservation" not in disabled["gates"]


@pytest.mark.skipif(
    not Path("/opt/homebrew/bin/blender").exists() and not Path("/Applications/Blender.app/Contents/MacOS/Blender").exists(),
    reason="Blender binary not available",
)
def test_adapter_blender_assembly_integration():
    repo_root = Path(__file__).resolve().parents[1]
    spec = {**adapter_spec(), "pitch_mm": 0.35}
    result = generate_lithophane_job(source_image(), spec, repo_root, run_blender=True)
    try:
        assert result["status"] == "COMPLETED"
        assert result["gates"]["blender_evaluated_export"] == "PASS"
        assert result["gates"]["collar_preservation"] == "PASS"
        assert result["gates"]["topology_and_dimensions"] == "PASS"
        assert result["qa"]["published_stl"]["component_count"] == 1
        assert result["qa"]["published_stl"]["watertight"] is True
        assert result["qa"]["published_stl"]["degenerate_face_count"] == 0
        assert result["lamp_adapter"]["id"] == "philips_joyvision_27_32_v1"
        assert (repo_root / result["stl_path"]).is_file()
        assert (repo_root / result["threemf_path"]).is_file()
        assert (repo_root / result["stl_path"]).stat().st_size > 0
    finally:
        import shutil
        task_dir = repo_root / "artifacts" / result["task_id"]
        if task_dir.exists():
            shutil.rmtree(task_dir)

