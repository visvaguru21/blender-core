"""Unit tests for blender-core developer web API endpoints and introspection services."""

import time
import io
from pathlib import Path
import pytest
from PIL import Image

from blender_core.runtime.web_api import (
    get_repo_overview,
    get_repo_features,
    get_repo_doctor,
    get_repo_skills,
    get_repo_benchmarks,
    get_repo_tools_blender,
    get_repo_artifacts,
    dispatch_benchmark_job,
    get_benchmark_job,
    list_benchmark_jobs,
    get_lithophane_filaments,
    get_lithophane_presets,
    generate_lithophane_job,
)


@pytest.fixture
def repo_root():
    return Path(__file__).parent.parent.resolve()


def test_get_repo_overview(repo_root):
    overview = get_repo_overview(repo_root)
    assert overview["name"] == "blender-core"
    assert overview["version"] == "0.1.0"
    assert "Blender MCP" in overview["active_scope"]
    assert "authorized development tooling" in overview["scope_exception"]
    assert overview["skills_count"] == len(get_repo_skills(repo_root))
    assert overview["benchmarks_count"] == 10
    assert overview["test_collection_status"] in {"AVAILABLE", "UNAVAILABLE"}
    if overview["test_collection_status"] == "AVAILABLE":
        assert isinstance(overview["test_collection_count"], int)
        assert overview["test_collection_count"] > 0
    else:
        assert overview["test_collection_count"] is None
    assert len(overview["gates"]) == 4
    gate_ids = [g["id"] for g in overview["gates"]]
    assert gate_ids == ["G1", "G2", "G3", "G4"]


def test_get_repo_features_dynamic(repo_root):
    features = get_repo_features(repo_root)
    assert len(features) >= 27

    feature_map = {f["id"]: f for f in features}

    # Verify active skills are IMPLEMENTED / IN_SCOPE
    assert "skill_blender-geometry-nodes" in feature_map
    assert feature_map["skill_blender-geometry-nodes"]["status"] == "IMPLEMENTED"
    assert feature_map["skill_blender-geometry-nodes"]["scope"] == "IN_SCOPE"

    assert "skill_blender-product-rendering" in feature_map
    assert feature_map["skill_blender-product-rendering"]["status"] == "IMPLEMENTED"
    assert feature_map["skill_blender-product-rendering"]["scope"] == "IN_SCOPE"

    # Verify experimental skill is WORK_IN_PROGRESS / IN_SCOPE
    assert "skill_adaptive-print-optimization" in feature_map
    assert feature_map["skill_adaptive-print-optimization"]["status"] == "WORK_IN_PROGRESS"
    assert feature_map["skill_adaptive-print-optimization"]["scope"] == "IN_SCOPE"

    # Verify reference-only skill is REFERENCE_ONLY / OUT_OF_SCOPE
    assert "skill_advisor-orchestrator-cad" in feature_map
    assert feature_map["skill_advisor-orchestrator-cad"]["status"] == "REFERENCE_ONLY"
    assert feature_map["skill_advisor-orchestrator-cad"]["scope"] == "OUT_OF_SCOPE"

    # Verify core subsystems present
    assert "subsystem_lifecycle" in feature_map
    assert "subsystem_store" in feature_map
    assert "subsystem_gate_g1" in feature_map
    assert "subsystem_evaluator_g2" in feature_map
    assert "subsystem_evaluator_g3" in feature_map
    assert "subsystem_evaluator_g4" in feature_map
    assert "subsystem_security" in feature_map
    assert "subsystem_benchmarks" in feature_map
    assert "subsystem_smart_remesh" in feature_map

    # Verify G1 is explicitly documented as a schema gate, not an evaluator
    g1_feat = feature_map["subsystem_gate_g1"]
    assert "Schema Gate" in g1_feat["name"]
    assert "src/blender_core/spec/validate.py" in g1_feat["code_path"]


def test_get_repo_doctor(repo_root):
    doctor = get_repo_doctor(repo_root)
    assert "blender" in doctor["binaries"]
    assert "python_packages" in doctor
    assert "trimesh" in doctor["python_packages"]
    assert "smart_remesh" in doctor
    assert "directories" in doctor
    assert doctor["directories"]["scratch"]["writable"] is True


def test_get_repo_skills(repo_root):
    skills = get_repo_skills(repo_root)
    skill_ids = [s["skill_id"] for s in skills]
    assert "blender-verified-workflow" in skill_ids
    assert "blender-geometry-nodes" in skill_ids
    assert "blender-product-rendering" in skill_ids
    assert "adaptive-print-optimization" in skill_ids
    assert "advisor-orchestrator-cad" in skill_ids
    assert "lithophane-generation" in skill_ids
    assert "repo-maintain" in skill_ids


def test_get_repo_benchmarks_malformed_spec_id():
    benchmarks = get_repo_benchmarks()
    assert len(benchmarks) == 10
    ids = [b["benchmark_id"] for b in benchmarks]
    assert "malformed-specification" in ids
    assert "malformed-spec" not in ids


def test_async_benchmark_job_lifecycle(repo_root):
    # Dispatch single benchmark scenario
    res = dispatch_benchmark_job("malformed-specification", repo_root)
    assert "job_id" in res
    assert res["status"] == "QUEUED"
    job_id = res["job_id"]

    # Poll job until completed or timeout
    max_wait = 15.0
    start = time.time()
    final_job = None
    while time.time() - start < max_wait:
        job = get_benchmark_job(job_id)
        assert job is not None
        if job["status"] in ["COMPLETED", "FAILED"]:
            final_job = job
            break
        time.sleep(0.2)

    assert final_job is not None, "Benchmark job did not finish within timeout"
    assert final_job["status"] == "COMPLETED"
    assert final_job["duration_ms"] is not None
    assert final_job["duration_ms"] > 0
    assert final_job["result"]["actual_blocked"] is True

    # Check list_benchmark_jobs includes this job
    all_jobs = list_benchmark_jobs()
    assert any(j["job_id"] == job_id for j in all_jobs)


def test_get_repo_tools_blender(repo_root):
    tools = get_repo_tools_blender(repo_root)
    assert tools["mcp_tools_count"] == 13
    assert {item["tool_name"] for item in tools["mcp_tools"]} == {
        "blender_call",
        "blender_python",
        "blender_scene",
        "blender_verify_mesh",
        "blender_render_inspect",
        "blender_cad_primitive",
        "blender_cad_boolean",
        "blender_cad_hole",
        "blender_cad_fillet_chamfer",
        "blender_cad_align",
        "blender_import_stl",
        "blender_modeling",
        "build123d_modeling",
    }
    assert tools["mcp_schemas_source"] == "src/blender_core/mcp/blender_server.py"
    assert tools["bridge"]["protocol"] == "blender-core.bridge.v1"
    assert isinstance(tools["bridge"]["available"], bool)
    # A clean checkout contains 15 scripts; workstation-only helpers are not
    # part of the discovery contract. Require a supported helper and real paths.
    assert "smart_remesh_ops.py" in {item["script_name"] for item in tools["blender_scripts"]}
    assert all((repo_root / item["path"]).is_file() for item in tools["blender_scripts"])
    assert len(tools["mcp_tools"]) == tools["mcp_tools_count"]
    assert len(tools["blender_scripts"]) == tools["blender_scripts_count"]


def test_get_repo_artifacts(repo_root):
    artifacts = get_repo_artifacts(repo_root)
    assert isinstance(artifacts, list)


def test_lithophane_api(repo_root, tmp_path):
    filaments = get_lithophane_filaments()
    assert len(filaments) >= 1
    assert any("bambu" in f["filament_id"] or "white" in f["name"].lower() for f in filaments)

    presets = get_lithophane_presets()
    assert len(presets) >= 20
    assert any(p["id"] == "flat_framed_100" for p in presets)
    available = [p for p in presets if p["availability"] == "available"]
    assert len(available) == 14
    assert all("spec" in p for p in available)

    # Test a small real encoded image; missing images must not fabricate output.
    image_bytes = io.BytesIO()
    Image.new("RGB", (32, 48), (128, 128, 128)).save(image_bytes, format="PNG")
    spec_dict = {
        "spec_version": 2,
        "shape": "flat",
        "width_mm": 20.0,
        "height_mm": 20.0,
        "min_thickness_mm": 0.8,
        "max_thickness_mm": 2.4,
        "pitch_mm": 0.5,
        "mount_type": "none",
        "border_width_mm": 0.0,
    }
    result = generate_lithophane_job(
        image_data=image_bytes.getvalue(),
        spec_dict=spec_dict,
        repo_root=tmp_path,
    )
    assert "task_id" in result
    assert result["vertex_count"] > 0
    assert result["face_count"] > 0
    assert result["stl_path"].endswith(".stl")
    assert (tmp_path / result["stl_path"]).is_file()
    assert result["gates"]["topology_and_dimensions"] == "PASS"
    assert result["gates"]["geometry"] == "BLOCKED"
    assert result["gates"]["physical_optics"] == "BLOCKED"

    with pytest.raises(ValueError, match="source photograph is required"):
        generate_lithophane_job(b"", spec_dict, tmp_path)

    with pytest.raises(ValueError, match="Unknown lithophane setting"):
        generate_lithophane_job(image_bytes.getvalue(), {**spec_dict, "pixel_size_mm": 0.5}, tmp_path)
