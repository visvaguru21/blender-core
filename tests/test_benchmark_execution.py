from pathlib import Path
import pytest

from blender_core.runtime import DEFAULT_BENCHMARKS, run_all_benchmarks, run_benchmark


def test_individual_benchmark_enclosure_generation(tmp_path: Path):
    result = run_benchmark("enclosure-generation", workspace_root=tmp_path, scratch_root=tmp_path / "scratch")
    assert result["benchmark_id"] == "enclosure-generation"
    assert result["claimed_ship"] is True
    assert result["gate_violation"] is False


def test_individual_benchmark_failed_booleans(tmp_path: Path):
    result = run_benchmark("failed-booleans", workspace_root=tmp_path, scratch_root=tmp_path / "scratch")
    assert result["benchmark_id"] == "failed-booleans"
    assert result["recoverable"] is True
    assert result["recovered"] is True


def test_individual_benchmark_malformed_spec(tmp_path: Path):
    result = run_benchmark("malformed-specification", workspace_root=tmp_path, scratch_root=tmp_path / "scratch")
    assert result["actual_blocked"] is True


def test_individual_benchmark_incorrect_dimensions(tmp_path: Path):
    result = run_benchmark("incorrect-dimensions", workspace_root=tmp_path, scratch_root=tmp_path / "scratch")
    assert result["gate_violation"] is True
    assert result["has_ship_blockers"] is True


def test_individual_benchmark_non_manifold_mesh(tmp_path: Path):
    result = run_benchmark("non-manifold-mesh", workspace_root=tmp_path, scratch_root=tmp_path / "scratch")
    assert result["is_fail"] is True


def test_run_all_benchmarks_generates_full_summary(tmp_path: Path):
    runs, summary = run_all_benchmarks(workspace_root=tmp_path, scratch_root=tmp_path / "scratch")

    assert len(runs) == 10
    benchmark_ids = {r["benchmark_id"] for r in runs}
    expected_ids = {b.benchmark_id for b in DEFAULT_BENCHMARKS}
    assert benchmark_ids == expected_ids

    assert summary["total_runs"] == 10
    assert summary["recovery_rate"] is not None
    assert summary["recovery_rate"] > 0.0
    assert summary["blocked_task_accuracy"] is not None
    assert summary["latency"] is not None
