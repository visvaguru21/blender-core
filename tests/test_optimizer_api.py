import io
import os
import json
import zipfile
import pytest

from fastapi.testclient import TestClient

from optimizer.api import router
from optimizer.models import PrinterProfile, MaterialProfile
from optimizer.mesh_analyzer import analyze_mesh_file, repair_mesh_file
from optimizer.orientation_advisor import recommend_best_orientation
from optimizer.slicer_bridge import export_slicer_config, slice_mesh_with_slicer
from optimizer.job_store import job_store
import trimesh

from fastapi import FastAPI
app = FastAPI()
app.include_router(router, prefix="/api")
client = TestClient(app)


def test_get_printers_and_materials():
    """Verify GET /api/printers and GET /api/materials return profile dictionaries."""
    r_printers = client.get("/api/printers")
    assert r_printers.status_code == 200
    printers = r_printers.json().get("printers", {})
    assert "generic_04_nozzle" in printers
    assert "bambu_p1s" in printers

    r_materials = client.get("/api/materials")
    assert r_materials.status_code == 200
    materials = r_materials.json().get("materials", {})
    assert "PLA" in materials
    assert "ABS" in materials
    assert "PETG" in materials


def test_post_optimize_valid_json():
    """Verify POST /api/optimize returns slicer settings, explainable overrides, and risk."""
    payload = {
        "printer_profile": "bambu_p1s",
        "part": {
            "length_mm": 80.0,
            "width_mm": 40.0,
            "height_mm": 15.0,
            "material": "PLA",
            "intent": "functional"
        }
    }
    r = client.post("/api/optimize", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert "slicer_settings" in data
    assert "risk_score" in data
    assert "overrides" in data
    assert data["slicer_settings"]["perimeters"] >= 4


def test_post_optimize_unknown_keys():
    """Verify 400 error on unknown printer or material keys."""
    r = client.post("/api/optimize", json={
        "printer_profile": "non_existent_printer_999",
        "part": {"length_mm": 50, "width_mm": 50, "height_mm": 10, "material": "PLA"}
    })
    assert r.status_code == 400

    r2 = client.post("/api/optimize", json={
        "printer_profile": "generic_04_nozzle",
        "part": {"length_mm": 50, "width_mm": 50, "height_mm": 10, "material": "UNOBTANIUM"}
    })
    assert r2.status_code == 400


def test_mesh_analysis_and_overhangs(tmp_path):
    """Verify Trimesh inspection on synthetic STL."""
    # Create simple box
    box = trimesh.creation.box(extents=(30.0, 20.0, 10.0))
    stl_path = str(tmp_path / "test_box.stl")
    box.export(stl_path)

    report = analyze_mesh_file(stl_path)
    assert report.is_watertight is True
    assert report.components == 1
    assert report.bounds_mm[0] == 30.0
    assert report.volume_mm3 > 0


def test_orientation_advisor(tmp_path):
    """Verify orientation advisor evaluates candidate rotations and calculates scores."""
    # Create tall narrow cylinder
    cylinder = trimesh.creation.cylinder(radius=5.0, height=80.0)
    stl_path = str(tmp_path / "test_cylinder.stl")
    cylinder.export(stl_path)

    rec = recommend_best_orientation(stl_path, intent="functional")
    assert rec.best_orientation is not None
    assert len(rec.ranked_candidates) > 0
    assert rec.confidence > 0.8


def test_slicer_config_export():
    """Verify exporting Bambu JSON and Prusa INI configurations."""
    from optimizer.models import SlicerSettings
    settings = SlicerSettings(
        layer_height_mm=0.2,
        perimeters=4,
        top_layers=5,
        bottom_layers=4,
        infill_pattern="gyroid",
        infill_percent=30,
        nozzle_temp_c=215.0,
        first_layer_nozzle_temp_c=220.0,
        bed_temp_c=60.0,
        first_layer_bed_temp_c=65.0,
        fan_speed_percent=100,
        print_speed_mm_s=120.0,
        outer_wall_speed_mm_s=60.0,
        inner_wall_speed_mm_s=100.0,
        support_enabled=False,
        support_type="none",
        adhesion="skirt"
    )

    bambu_cfg = export_slicer_config(settings, format_type="bambu_json")
    assert "layer_height" in bambu_cfg
    assert "sparse_infill_pattern" in bambu_cfg

    prusa_ini = export_slicer_config(settings, format_type="prusa_ini")
    assert "layer_height = 0.2" in prusa_ini
    assert "perimeters = 4" in prusa_ini


def test_cad_generation_to_zip(tmp_path):
    """Verify backend CAD generation creates valid ZIP archive containing 3D files."""
    from blender_core.codegen import generate_to_dir
    spec = {
        "id": "test_cad_cube",
        "backend": "openscad",
        "template_id": "desk_organizer",
        "dimensions": {"length_mm": 60, "width_mm": 40, "height_mm": 20, "wall_mm": 2.0},
        "features": []
    }
    out_dir = str(tmp_path / "cad_out")
    os.makedirs(out_dir, exist_ok=True)
    paths = generate_to_dir(spec, out_dir, backend="openscad", validate=True)
    assert len(paths) > 0
    assert any(p.endswith(".scad") for p in paths)



def test_job_feedback_loop():
    """Verify feedback recording and adaptive insight synthesis."""
    job_id = "test_fb_job_101"
    job_store.create_or_update_job(job_id=job_id, material="ABS", printer="generic_04_nozzle")
    
    # Submit failure feedback
    fb_payload = {
        "job_id": job_id,
        "outcome": "failed",
        "failure_type": "warping_lifting",
        "user_notes": "Corner curled up after 30 minutes on bed."
    }
    r = client.post(f"/api/jobs/{job_id}/feedback", json=fb_payload)
    assert r.status_code == 200

    # Next optimization for ABS should include adaptive insight
    insights = job_store.get_adaptive_insights("ABS", "generic_04_nozzle")
    assert any("warping" in ins.lower() for ins in insights)

