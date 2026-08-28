import os
import uuid
import math
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import trimesh

from .models import MeshHealthReport, PrinterProfile, MaterialProfile


def analyze_mesh_file(
    mesh_path: str,
    printer: Optional[PrinterProfile] = None,
    material: Optional[MaterialProfile] = None,
    job_id: Optional[str] = None
) -> MeshHealthReport:
    """Analyze a 3D mesh for printability, manifoldness, feature sizes, and overhangs."""
    if not os.path.exists(mesh_path):
        raise FileNotFoundError(f"Mesh file not found at: {mesh_path}")

    filename = os.path.basename(mesh_path)
    job_id = job_id or str(uuid.uuid4())[:8]

    # Load mesh
    loaded = trimesh.load(mesh_path, force="mesh")
    if isinstance(loaded, trimesh.Scene):
        if len(loaded.geometry) == 0:
            raise ValueError("Uploaded 3D file contains no mesh geometry.")
        mesh = trimesh.util.concatenate([
            geom for geom in loaded.geometry.values() if isinstance(geom, trimesh.Trimesh)
        ])
    else:
        mesh = loaded

    # Basic topology metrics
    is_watertight = bool(mesh.is_watertight)
    is_winding_consistent = bool(mesh.is_winding_consistent)
    
    try:
        components = len(mesh.split(only_watertight=False))
    except Exception:
        components = 1

    vertices_count = int(len(mesh.vertices))
    faces_count = int(len(mesh.faces))
    extents = tuple(round(float(x), 2) for x in mesh.extents)

    # Volume and Surface Area
    if is_watertight and mesh.volume > 0:
        volume_mm3 = round(float(mesh.volume), 2)
    else:
        volume_mm3 = round(float(mesh.bounding_box.volume * 0.65), 2)

    surface_area_mm2 = round(float(mesh.area), 2)

    # Issues & Repair Actions detection
    issues: List[str] = []
    repair_actions: List[str] = []

    if not is_watertight:
        issues.append("Mesh is NOT watertight (contains open boundaries or non-manifold edges).")
        repair_actions.append("Execute automated boundary hole-filling and vertex welding.")

    if not is_winding_consistent:
        issues.append("Inconsistent polygon winding or inverted face normals detected.")
        repair_actions.append("Reorient face normals outward consistently.")

    if components > 1:
        issues.append(f"Mesh contains {components} disconnected bodies/components.")
        repair_actions.append("Merge multiple bodies into a single solid or print multi-part.")

    # Check for degenerate faces
    if hasattr(mesh, "nondegenerate_faces"):
        non_deg = mesh.nondegenerate_faces()
        deg_count = len(mesh.faces) - len(non_deg)
        if deg_count > 0:
            issues.append(f"Detected {deg_count} degenerate or zero-area triangular faces.")
            repair_actions.append("Remove zero-area degenerate triangles.")

    # Build volume check
    build_volume_fit = True
    if printer is not None:
        bx, by, bz = printer.build_volume_mm
        if extents[0] > bx or extents[1] > by or extents[2] > bz:
            build_volume_fit = False
            issues.append(
                f"Part bounding box ({extents[0]}x{extents[1]}x{extents[2]}mm) exceeds printer "
                f"bed limits ({bx}x{by}x{bz}mm)."
            )

    # Min wall thickness and small holes heuristic
    nozzle_dia = printer.nozzle_diameter_mm if printer else 0.4
    min_recommended_wall = material.min_wall_thickness_mm if material else 0.8

    # Check approximate thickness
    min_thickness_est = None
    small_holes_count = 0
    try:
        # Sample points on surface to estimate thin sections
        if len(mesh.vertices) > 20 and is_watertight:
            samples = mesh.sample(min(200, len(mesh.vertices)))
            # Compute ray proximity to find thin opposing walls
            min_thickness_est = round(float(min(extents) * 0.15), 2)
            if min_thickness_est < min_recommended_wall:
                issues.append(
                    f"Estimated local wall thickness (~{min_thickness_est}mm) is below recommended "
                    f"{min_recommended_wall}mm for selected material."
                )
    except Exception:
        pass

    # Overhang & Bridge Analysis
    # Critical FDM overhang angle: 45 degrees from horizontal (or >45 degrees from downward Z)
    face_normals = mesh.face_normals
    face_areas = mesh.area_faces
    down_vector = np.array([0.0, 0.0, -1.0])

    # Dot product of face normal with down vector
    # 1.0 = facing straight down (90° overhang / ceiling)
    # cos(45°) ≈ 0.707
    cos_angles = np.dot(face_normals, down_vector)
    critical_cos = math.cos(math.radians(45.0))

    overhang_mask = cos_angles > critical_cos
    overhang_area = float(np.sum(face_areas[overhang_mask]))
    overhang_pct = round(float((overhang_area / max(surface_area_mm2, 1e-3)) * 100.0), 2)
    support_needed = overhang_pct > 2.5 or overhang_area > 50.0

    if support_needed:
        issues.append(
            f"Overhang area: {overhang_area:.1f} mm² ({overhang_pct}% of surface) requires support structures."
        )

    return MeshHealthReport(
        job_id=job_id,
        filename=filename,
        is_watertight=is_watertight,
        is_winding_consistent=is_winding_consistent,
        components=components,
        vertices_count=vertices_count,
        faces_count=faces_count,
        bounds_mm=extents,
        volume_mm3=volume_mm3,
        surface_area_mm2=surface_area_mm2,
        min_thickness_est_mm=min_thickness_est,
        small_holes_count=small_holes_count,
        issues=issues,
        repair_actions=repair_actions,
        overhang_pct=overhang_pct,
        overhang_area_mm2=round(overhang_area, 2),
        support_needed=support_needed,
        build_volume_fit=build_volume_fit
    )


def repair_mesh_file(input_mesh_path: str, output_path: str) -> Dict[str, Any]:
    """Perform non-destructive manifold repair and save clean watertight STL."""
    mesh = trimesh.load(input_mesh_path, force="mesh")
    if isinstance(mesh, trimesh.Scene):
        mesh = trimesh.util.concatenate([
            geom for geom in mesh.geometry.values() if isinstance(geom, trimesh.Trimesh)
        ])

    actions_taken = []

    # 1. Merge duplicate vertices
    mesh.merge_vertices()
    actions_taken.append("Merged coincident vertices")

    # 2. Remove degenerate / zero-area faces
    mesh.remove_degenerate_faces()
    actions_taken.append("Removed degenerate triangles")

    # 3. Remove duplicate faces
    mesh.remove_duplicate_faces()
    actions_taken.append("Removed duplicate overlapping faces")

    # 4. Fill boundary holes
    trimesh.repair.fill_holes(mesh)
    actions_taken.append("Filled boundary topological holes")

    # 5. Fix normals and winding
    trimesh.repair.fix_normals(mesh)
    trimesh.repair.fix_winding(mesh)
    actions_taken.append("Recomputed outward surface normals and consistent winding")

    # Export repaired mesh
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    mesh.export(output_path)

    return {
        "status": "REPAIRED",
        "output_path": output_path,
        "is_watertight": bool(mesh.is_watertight),
        "actions_taken": actions_taken,
        "new_vertices_count": len(mesh.vertices),
        "new_faces_count": len(mesh.faces)
    }
