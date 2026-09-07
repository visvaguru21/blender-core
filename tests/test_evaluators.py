import pytest
from pathlib import Path
import trimesh

from blender_core.runtime import (
    DimensionalEvaluator,
    GateStatus,
    ManufacturingEvaluator,
    TaskRuntime,
    TopologyEvaluator,
    evaluate_task_artifact,
)


def test_topology_evaluator_watertight_mesh(tmp_path: Path):
    box = trimesh.creation.box(extents=(30.0, 20.0, 10.0))
    stl_path = tmp_path / "valid_box.stl"
    box.export(str(stl_path))

    evaluator = TopologyEvaluator()
    outcome = evaluator.evaluate(stl_path)

    assert outcome.gate.gate_id == "G3"
    assert outcome.gate.result == GateStatus.PASS
    assert outcome.evidence.measurement["is_watertight"] is True
    assert outcome.evidence.measurement["vertex_count"] > 0
    assert outcome.evidence.measurement["face_count"] > 0


def test_topology_evaluator_non_manifold_mesh(tmp_path: Path):
    # Open surface
    vertices = [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]]
    faces = [[0, 1, 2], [0, 2, 3]]
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces)
    stl_path = tmp_path / "open_surface.stl"
    mesh.export(str(stl_path))

    evaluator = TopologyEvaluator()
    outcome = evaluator.evaluate(stl_path)

    assert outcome.gate.gate_id == "G3"
    assert outcome.gate.result == GateStatus.FAIL
    assert outcome.evidence.measurement["is_watertight"] is False
    assert "not watertight" in outcome.gate.failure_reason.lower()


def test_dimensional_evaluator_within_and_out_of_tolerance(tmp_path: Path):
    # 50.0 x 30.0 x 15.0 box
    box = trimesh.creation.box(extents=(50.0, 30.0, 15.0))
    stl_path = tmp_path / "dim_box.stl"
    box.export(str(stl_path))

    evaluator = DimensionalEvaluator()

    # Case 1: within tolerance (+/- 0.5mm)
    pass_outcome = evaluator.evaluate(
        stl_path,
        target_dimensions={"length_mm": 50.2, "width_mm": 29.9, "height_mm": 15.1},
        tolerances={"tolerance_mm": 0.5},
    )
    assert pass_outcome.gate.gate_id == "G2"
    assert pass_outcome.gate.result == GateStatus.PASS

    # Case 2: out of tolerance (target 80.0 vs actual 50.0)
    fail_outcome = evaluator.evaluate(
        stl_path,
        target_dimensions={"length_mm": 80.0, "width_mm": 30.0, "height_mm": 15.0},
        tolerances={"tolerance_mm": 0.5},
    )
    assert fail_outcome.gate.gate_id == "G2"
    assert fail_outcome.gate.result == GateStatus.FAIL
    assert "dimensional tolerance exceeded" in fail_outcome.gate.failure_reason.lower()


def test_manufacturing_evaluator_fit_and_slicer_blocking(tmp_path: Path):
    evaluator = ManufacturingEvaluator()

    # Normal part fits standard 256x256x256 bed
    normal_box = trimesh.creation.box(extents=(100.0, 100.0, 50.0))
    stl_path = tmp_path / "normal.stl"
    normal_box.export(str(stl_path))

    # Slicer available -> PASS
    pass_outcome = evaluator.evaluate(stl_path, slicer_available=True)
    assert pass_outcome.gate.gate_id == "G4"
    assert pass_outcome.gate.result == GateStatus.PASS

    # Slicer unavailable -> BLOCKED
    blocked_outcome = evaluator.evaluate(stl_path, slicer_available=False)
    assert blocked_outcome.gate.gate_id == "G4"
    assert blocked_outcome.gate.result == GateStatus.BLOCKED
    assert "unavailable" in blocked_outcome.gate.failure_reason.lower()

    # Huge part exceeds bed volume -> FAIL
    giant_box = trimesh.creation.box(extents=(300.0, 100.0, 50.0))
    giant_path = tmp_path / "giant.stl"
    giant_box.export(str(giant_path))

    fail_outcome = evaluator.evaluate(giant_path, max_bed_volume=(256.0, 256.0, 256.0))
    assert fail_outcome.gate.gate_id == "G4"
    assert fail_outcome.gate.result == GateStatus.FAIL
    assert "exceeds" in fail_outcome.gate.failure_reason.lower()


def test_evaluate_task_artifact_orchestration(tmp_path: Path):
    task_id = "test_artifact_eval"
    runtime = TaskRuntime.create(task_id, tmp_path, objective="Evaluate artifact", actor="test")

    box = trimesh.creation.box(extents=(40.0, 30.0, 20.0))
    stl_path = tmp_path / "model.stl"
    box.export(str(stl_path))
    runtime.register_artifact(stl_path, actor="test", command_or_tool="build")

    outcomes = evaluate_task_artifact(
        runtime,
        stl_path,
        target_dimensions={"length_mm": 40.0, "width_mm": 30.0, "height_mm": 20.0},
        slicer_available=True,
        actor="test",
    )

    assert len(outcomes) == 3
    gate_ids = {o.gate.gate_id for o in outcomes}
    assert gate_ids == {"G2", "G3", "G4"}
    assert all(o.gate.result == GateStatus.PASS for o in outcomes)

    # Check that gates and evidence are in authoritative state
    state = runtime.state
    assert len(state.gates) >= 3
    assert len(state.evidence) >= 3
