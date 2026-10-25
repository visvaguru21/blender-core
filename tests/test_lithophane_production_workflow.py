"""Contracts for project recovery, measured optics and printer handoff."""

import base64
from datetime import datetime, timedelta, timezone
import io
import json
import zipfile

import numpy as np
import pytest
from PIL import Image

from blender_core.lithophane.calibration import build_calibration_profile, map_luminance_with_calibration
from blender_core.lithophane.jobs import LithophaneJobManager, update_job_status
from blender_core.lithophane.print_handoff import evaluate_print_fit
from blender_core.lithophane.project import create_project_archive, open_project_archive
from blender_core.lithophane.spec import LithophaneSpec


def _photo_data_url():
    image = Image.fromarray(np.arange(64, dtype=np.uint8).reshape(8, 8), mode="L")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def _measured_profile():
    thicknesses = np.linspace(0.6, 4.0, 12).tolist()
    readings = [[float(level - 0.005), float(level + 0.005)] for level in np.linspace(0.85, 0.10, 12)]
    process = {
        "material": "test white PLA", "printer": "test printer", "nozzle_mm": 0.4,
        "extrusion_width_mm": 0.45, "layer_height_mm": 0.08,
        "orientation": "upright", "solid_cross_section": "solid", "flow_multiplier": 1.0,
        "light": "fixed LED", "diffuser": "fixed sheet",
    }
    return build_calibration_profile(thicknesses, readings, 0.0, 1.0, process)


def test_project_roundtrip_preserves_source_and_settings():
    spec = LithophaneSpec(width_mm=20, height_mm=20, pitch_mm=1.0).to_dict()
    source = _photo_data_url()
    archive = create_project_archive(source, spec)
    restored = open_project_archive(archive)
    assert restored["image"] == source
    assert restored["spec"] == spec
    assert restored["manifest"]["source_included"] is True


def test_project_rejects_changed_source_bytes():
    archive = create_project_archive(_photo_data_url(), LithophaneSpec(width_mm=20, height_mm=20, pitch_mm=1.0).to_dict())
    source = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(archive)) as original, zipfile.ZipFile(source, "w") as modified:
        for entry in original.namelist():
            data = original.read(entry)
            modified.writestr(entry, data + b"altered" if entry.startswith("source.") else data)
    with pytest.raises(ValueError, match="checksum"):
        open_project_archive(source.getvalue())


def test_measured_lut_is_monotone_and_requires_matching_print_process():
    profile = _measured_profile()
    tones = np.linspace(0, 1, 101)
    thickness = map_luminance_with_calibration(tones, profile, 0.8, 3.0, 2.0)
    assert np.all(np.diff(thickness) <= 1e-6)
    assert thickness[0] == pytest.approx(3.0)
    assert thickness[-1] == pytest.approx(0.8)
    spec = LithophaneSpec(calibration_profile=profile)
    spec.validate()
    with pytest.raises(ValueError, match="nozzle differs"):
        LithophaneSpec(calibration_profile=profile, nozzle_diameter_mm=0.6).validate()


def test_printer_fit_accounts_for_brim_and_upright_height():
    mesh = {"extents_mm": [90.0, 3.0, 120.0]}
    assert evaluate_print_fit(mesh, {"x": 100, "y": 20, "z": 120}, 5)["status"] == "PASS"
    assert evaluate_print_fit(mesh, {"x": 99, "y": 20, "z": 120}, 5)["status"] == "FAIL"
    assert evaluate_print_fit(mesh, None, 5)["status"] == "BLOCKED"


def test_job_manager_bounds_workers_and_cancels_process_groups(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "lithophane_job_worker.py").write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
    manager = LithophaneJobManager(tmp_path, max_active=2)
    image = _photo_data_url()
    spec = LithophaneSpec(width_mm=20, height_mm=20, pitch_mm=1.0).to_dict()
    first = manager.start(image, spec)
    second = manager.start(image, spec)
    try:
        with pytest.raises(RuntimeError, match="already running"):
            manager.start(image, spec)
        assert manager.cancel(first["job_id"])["status"] == "CANCELED"
        assert manager.get(first["job_id"])["status"] == "CANCELED"
        assert manager.delete(first["job_id"])
    finally:
        manager.cancel(second["job_id"])


def test_restarted_manager_respects_worker_heartbeat_before_interrupting(tmp_path):
    job_id = "litho_" + "a" * 16
    directory = tmp_path / "artifacts" / job_id
    directory.mkdir(parents=True)
    status_path = directory / "job.json"
    fresh = datetime.now(timezone.utc).isoformat()
    status_path.write_text(json.dumps({"status": "RUNNING", "stage": "meshing", "updated_at": fresh}), encoding="utf-8")
    manager = LithophaneJobManager(tmp_path)
    assert manager.get(job_id)["status"] == "RUNNING"
    old = (datetime.now(timezone.utc) - timedelta(seconds=40)).isoformat()
    status_path.write_text(json.dumps({"status": "RUNNING", "stage": "meshing", "updated_at": old}), encoding="utf-8")
    assert manager.get(job_id)["status"] == "INTERRUPTED"


def test_restarted_manager_counts_surviving_workers(tmp_path):
    for suffix in ("a", "b"):
        directory = tmp_path / "artifacts" / ("litho_" + suffix * 16)
        directory.mkdir(parents=True)
        (directory / "job.json").write_text(json.dumps({
            "status": "RUNNING", "stage": "meshing",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }), encoding="utf-8")
    manager = LithophaneJobManager(tmp_path, max_active=2)
    with pytest.raises(RuntimeError, match="already running"):
        manager.start(_photo_data_url(), LithophaneSpec().to_dict())


@pytest.mark.parametrize("terminal", ["COMPLETED", "FAILED", "CANCELED", "INTERRUPTED"])
def test_late_worker_updates_preserve_terminal_status(tmp_path, terminal):
    path = tmp_path / "job.json"
    original = {"status": terminal, "updated_at": "original"}
    path.write_text(json.dumps(original), encoding="utf-8")
    update_job_status(path, status="RUNNING", stage="meshing")
    update_job_status(path)
    assert json.loads(path.read_text()) == original


def test_canceling_worker_can_only_heartbeat_or_finish_cancellation(tmp_path):
    path = tmp_path / "job.json"
    path.write_text(json.dumps({"status": "CANCELING"}), encoding="utf-8")
    update_job_status(path, status="COMPLETED", stage="completed")
    assert json.loads(path.read_text())["status"] == "CANCELING"
    update_job_status(path, status="CANCELED", stage="canceled")
    assert json.loads(path.read_text())["status"] == "CANCELED"


def test_print_fit_uses_reloaded_export_bounds(tmp_path, monkeypatch):
    from blender_core.lithophane import print_handoff
    from blender_core.runtime.web_api import generate_lithophane_job

    observed = []
    evaluate = print_handoff.evaluate_print_fit

    def inspect_fit(qa, volume, brim):
        observed.append(qa)
        return evaluate(qa, volume, brim)

    monkeypatch.setattr(print_handoff, "evaluate_print_fit", inspect_fit)
    spec = LithophaneSpec(width_mm=20, height_mm=20, pitch_mm=1).to_dict()
    result = generate_lithophane_job(_photo_data_url(), spec, tmp_path)
    assert observed == [result["qa"]["published_stl"]]
    assert observed[0] != result["qa"]["generated_mesh"]
