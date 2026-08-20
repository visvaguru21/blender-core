"""Integration tests for end-to-end adaptive optimization pipeline."""

import os
import trimesh

from tools.print_opt.pipeline import PrintOptimizerPipeline


def test_pipeline_end_to_end(tmp_path):
    outdir = str(tmp_path / "test_run")
    mesh_path = str(tmp_path / "test_bracket.stl")

    # Create bracket mesh with hole
    box = trimesh.creation.box(extents=(60, 40, 20))
    hole = trimesh.creation.cylinder(radius=2.5, height=30)
    mesh = box.difference(hole)
    mesh.export(mesh_path)

    pipeline = PrintOptimizerPipeline()
    report = pipeline.run_optimization(
        input_mesh_path=mesh_path,
        output_dir=outdir,
        intent_override="functional-structural"
    )

    assert report["status"] == "PASS"
    assert "baseline" in report
    assert "optimized" in report
    assert "delta" in report
    assert "disclaimer" in report
    assert os.path.exists(report["artifacts"]["baseline_3mf"])
    assert os.path.exists(report["artifacts"]["optimized_3mf"])
    assert os.path.exists(report["artifacts"]["report_json"])
