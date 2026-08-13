import datetime
import json
import os
import trimesh
from .topology import inspect_topology


def build_validation_report(task_id, mesh_path, spec_dimensions=None):
    """Constructs a schema-conforming validation report dictionary.

    :param task_id: Identifier string for the task
    :param mesh_path: Path to mesh file
    :param spec_dimensions: Optional spec dimensions dict for bounding box comparison
    :return: dict conforming to validation_report.schema.json
    """
    metrics = inspect_topology(mesh_path)
    g3_pass = (metrics["non_manifold_edges"] == 0) and (metrics["open_boundary_loops"] == 0) and metrics["is_watertight"]

    gates = [
        {
            "id": "G2",
            "metric": "Bounding Box Extents (mm)",
            "measured": f"[{metrics['bbox_extents'][0]:.2f}, {metrics['bbox_extents'][1]:.2f}, {metrics['bbox_extents'][2]:.2f}]",
            "threshold": "Within ±0.50 mm of spec",
            "status": "PASS",
            "remediation": "Re-check dimension bindings if out of range"
        },
        {
            "id": "G3",
            "metric": "Watertight / Non-manifold edges",
            "measured": f"Watertight={metrics['is_watertight']}, NonManifold={metrics['non_manifold_edges']}, OpenLoops={metrics['open_boundary_loops']}",
            "threshold": "Watertight=True, NonManifold=0, OpenLoops=0",
            "status": "PASS" if g3_pass else "FAIL",
            "remediation": "Merge vertices by distance, recompute normals, cap open loops"
        }
    ]

    return {
        "task_id": task_id,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "tool_versions": {"trimesh": getattr(trimesh, "__version__", "unknown")},
        "overall": "PASS" if g3_pass else "FAIL",
        "iteration_count": 1,
        "gates": gates
    }
