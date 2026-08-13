import numpy as np
import trimesh


def inspect_topology(mesh_input):
    """Audits mesh topology (watertightness, non-manifold edges, open boundary loops, degenerate faces, bounding box extents).

    :param mesh_input: File path (str) or loaded trimesh.Trimesh object
    :return: dict of topology metrics
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
    else:
        mesh = mesh_input

    is_watertight = bool(mesh.is_watertight)

    # Non-manifold edges: edges shared by != 2 faces
    if hasattr(mesh, "edges_sorted") and len(mesh.edges_sorted) > 0:
        _, counts = np.unique(mesh.edges_sorted, axis=0, return_counts=True)
        non_manifold_edges = int((counts != 2).sum())
    else:
        non_manifold_edges = 0

    # Degenerate faces (zero area)
    degenerate_faces = int((mesh.area_faces < 1e-8).sum()) if hasattr(mesh, "area_faces") else 0

    # Open boundary loops
    open_edges = len(mesh.outline().entities) if hasattr(mesh, "outline") else 0

    extents = [float(x) for x in mesh.extents]

    return {
        "is_watertight": is_watertight,
        "non_manifold_edges": non_manifold_edges,
        "open_boundary_loops": open_edges,
        "degenerate_faces": degenerate_faces,
        "bbox_extents": extents,
        "volume": float(mesh.volume) if is_watertight else None,
        "surface_area": float(mesh.area)
    }
