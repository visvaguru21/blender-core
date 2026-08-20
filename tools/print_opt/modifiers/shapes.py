"""Modifier Geometry Synthesis Engine.

Generates clean, watertight modifier meshes (cylinders, boxes, offset hulls)
for insertion into 3MF project packages.
"""

from typing import Dict, Any, Optional
import numpy as np
import trimesh


def generate_modifier_mesh(
    modifier_spec: Dict[str, Any],
    parent_mesh: Optional[trimesh.Trimesh] = None
) -> trimesh.Trimesh:
    """Generates a watertight trimesh object for a modifier specification.

    :param modifier_spec: Modifier spec containing 'shape', 'bounds', 'center'
    :param parent_mesh: Optional parent mesh for reference
    :return: Watertight trimesh.Trimesh object
    """
    bounds = modifier_spec.get("bounds", {})
    shape = bounds.get("shape", modifier_spec.get("shape", "box"))
    center = modifier_spec.get("center", [0.0, 0.0, 0.0])

    if shape == "cylinder":
        radius = float(bounds.get("radius", 6.0))
        height = float(bounds.get("height", 20.0))
        mesh = trimesh.creation.cylinder(radius=radius, height=height, sections=32)
        mesh.apply_translation(center)

    elif shape == "box" or shape == "bounding_box":
        extents = bounds.get("extents", [10.0, 10.0, 10.0])
        ext_clean = [max(0.8, float(x)) for x in extents]
        mesh = trimesh.creation.box(extents=ext_clean)
        mesh.apply_translation(center)

    elif shape == "planar_region":
        mesh = trimesh.creation.box(extents=[20.0, 20.0, 2.0])
        mesh.apply_translation(center)

    else:
        mesh = trimesh.creation.box(extents=[10.0, 10.0, 10.0])
        mesh.apply_translation(center)

    # Ensure modifier geometry stays strictly within parent bounds if parent_mesh provided
    if parent_mesh is not None:
        p_min, p_max = parent_mesh.bounds
        m_min, m_max = mesh.bounds
        shift = np.zeros(3)
        for ax in range(3):
            if m_min[ax] < p_min[ax]:
                shift[ax] += (p_min[ax] - m_min[ax])
            if m_max[ax] > p_max[ax]:
                shift[ax] -= (m_max[ax] - p_max[ax])
        if np.any(np.abs(shift) > 1e-4):
            mesh.apply_translation(shift)

    return mesh
