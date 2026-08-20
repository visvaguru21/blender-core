"""Zone Segmentation Engine.

Partitions 3D mesh geometry into optimization zones per the 9-zone taxonomy:
fastener, thin_wall, stress_riser, neck, cantilever, bearing_surface,
cosmetic, bulk_interior, overhang.
"""

from typing import List, Dict, Any, Optional
import numpy as np
import trimesh

from tools.print_opt.analysis.features import detect_features
from tools.print_opt.analysis.thickness import compute_thickness_field
from tools.print_opt.analysis.sections import compute_cross_sections
from tools.print_opt.analysis.overhangs import analyze_overhangs


def segment_zones(
    mesh_input: Any,
    line_width_mm: float = 0.42,
    layer_height_mm: float = 0.20
) -> Dict[str, Any]:
    """Partitions the model into 9-zone taxonomy with criticality scores and bounding definitions.

    :param mesh_input: File path (str) or trimesh.Trimesh object
    :param line_width_mm: Extrusion nozzle line width in mm (default 0.42)
    :param layer_height_mm: Default layer height in mm (default 0.20)
    :return: Dict containing segmented zones, zone counts, and critical zone summaries
    """
    if isinstance(mesh_input, str):
        mesh = trimesh.load(mesh_input, force="mesh")
    else:
        mesh = mesh_input

    zones: List[Dict[str, Any]] = []

    # 1. Feature Analysis
    feat = detect_features(mesh)
    thick = compute_thickness_field(mesh)
    sect = compute_cross_sections(mesh)
    overhang = analyze_overhangs(mesh)

    # ---------------------------------------------------------
    # Zone 1: Fasteners (Bolt Bosses / Through-holes)
    # ---------------------------------------------------------
    for hole in feat.get("fastener_holes", []):
        r_hole = hole["radius"]
        r_mod = r_hole + (3.0 * line_width_mm) + 1.0  # reinforcement collar
        zones.append({
            "id": f"zone_fastener_{hole['id']}",
            "type": "fastener",
            "criticality": 0.90,
            "center": hole["center"],
            "bounds": {
                "shape": "cylinder",
                "radius": round(r_mod, 2),
                "inner_radius": round(r_hole, 2),
                "height": hole["height"] + 2.0,
                "axis": hole.get("axis", [0.0, 0.0, 1.0])
            },
            "evidence": f"Fastener bore Ø{hole['diameter']}mm ({hole.get('matched_standard', 'custom')})",
            "detection_method": "cylindrical_slice_fit",
            "default_treatment": "Concentric wall loops (5) + dense infill (60%)"
        })

    # ---------------------------------------------------------
    # Zone 2: Necks / Bottlenecks (Section-modulus minimums)
    # ---------------------------------------------------------
    bottlenecks = sect.get("bottlenecks", [])
    # Calculate mesh solidity (mesh volume / bounding box volume)
    bbox_vol = float(np.prod(mesh.extents))
    solidity = float(mesh.volume) / bbox_vol if bbox_vol > 0 else 1.0
    is_thin_or_hollow = thick.get("is_thin_walled", False) or solidity < 0.25

    # ---------------------------------------------------------
    # Zone 2: Necks & Structural Bottlenecks (Top 2 most severe)
    # ---------------------------------------------------------
    # Only synthesize neck modifiers for solid structural models, not hollow shells/baskets
    if bottlenecks and not is_thin_or_hollow and solidity >= 0.35:
        sorted_bns = sorted(bottlenecks, key=lambda b: b["reduction_ratio"])[:2]
        for i, bn in enumerate(sorted_bns, 1):
            zones.append({
                "id": f"zone_neck_{i}",
                "type": "neck",
                "criticality": 0.95,
                "center": bn["location"],
                "bounds": {
                    "shape": "box",
                    "extents": [
                        round(float(mesh.extents[0] * 0.9), 2),
                        round(float(mesh.extents[1] * 0.9), 2),
                        round(float(mesh.extents[2] * 0.25), 2),
                    ]
                },
                "evidence": f"Cross-section bottleneck (area {bn['area_mm2']}mm² reduced to {int(bn['reduction_ratio']*100)}% of mean)",
                "detection_method": "cross_section_profile",
                "default_treatment": "Heavy wall reinforcement (5-6 walls) + 50% gyroid infill"
            })

    # ---------------------------------------------------------
    # Zone 3: Stress Risers (Top 2 most severe isolated notches)
    # ---------------------------------------------------------
    stress_risers = feat.get("stress_risers", [])
    # Only synthesize localized corner modifiers for dense load-bearing structural parts, NOT hollow trays/organizers/boxes/vases!
    if not is_thin_or_hollow and solidity >= 0.35 and not thick.get("is_thin_walled", False):
        for riser in stress_risers[:2]:
            zones.append({
                "id": f"zone_{riser['id']}",
                "type": "stress_riser",
                "criticality": 0.85,
                "center": riser["location"],
                "bounds": {
                    "shape": "box",
                    "extents": [8.0, 8.0, 8.0]
                },
                "evidence": "Sharp concave corner (high dihedral angle stress concentration)",
                "detection_method": "face_adjacency_dihedral_angle",
                "default_treatment": "Reinforced walls (4-5) + gyroid infill (40%)"
            })

    # ---------------------------------------------------------
    # Zone 4: Thin Walls (< 3 extrusion widths)
    # ---------------------------------------------------------
    if thick.get("is_thin_walled", False) or is_thin_or_hollow:
        zones.append({
            "id": "zone_thin_wall_global",
            "type": "thin_wall",
            "criticality": 0.70,
            "center": [float(c) for c in mesh.centroid],
            "bounds": {
                "shape": "bounding_box",
                "extents": [round(float(x), 2) for x in mesh.extents]
            },
            "evidence": f"Local thickness p10 = {thick.get('p10_thickness_mm')}mm (< 4 x line_width)",
            "detection_method": "inward_normal_ray_field",
            "default_treatment": "Enable detect_thin_wall, clamp wall loops to local thickness"
        })

    # ---------------------------------------------------------
    # Zone 5: Bearing / Planar Mating Surfaces
    # ---------------------------------------------------------
    for flat in feat.get("planar_faces", [])[:3]:  # Top 3 largest flats
        zones.append({
            "id": f"zone_mating_{flat['id']}",
            "type": "bearing_surface",
            "criticality": 0.60,
            "center": flat["centroid"],
            "bounds": {
                "shape": "planar_region",
                "normal": flat["normal"],
                "area_mm2": flat["area_mm2"]
            },
            "evidence": f"Large planar face ({flat['area_mm2']}mm², {flat['area_pct']}% of total area)",
            "detection_method": "coplanar_facet_cluster",
            "default_treatment": "Preserve high precision, standard outer wall speed, smooth surface"
        })

    # ---------------------------------------------------------
    # Zone 6: Overhangs
    # ---------------------------------------------------------
    if overhang.get("support_needed", False):
        zones.append({
            "id": "zone_overhang_support",
            "type": "overhang",
            "criticality": 0.65,
            "center": [float(c) for c in mesh.centroid],
            "bounds": {
                "shape": "overhang_facets",
                "area_mm2": overhang["overhang_area_mm2"]
            },
            "evidence": f"Overhang area {overhang['overhang_area_mm2']}mm² ({overhang['overhang_pct']}% of surface)",
            "detection_method": "normal_angle_vs_build_vector",
            "default_treatment": "Support enforcer/blocker or orientation optimization"
        })

    # ---------------------------------------------------------
    # Zone 7: Bulk Interior (Primary Optimization Target for solid parts!)
    # ---------------------------------------------------------
    # Only synthesize bulk interior core for solid objects (solidity > 0.25), not open hollow shells/baskets!
    extents = mesh.extents
    if float(np.min(extents)) > 15.0 and not is_thin_or_hollow:
        inset_extents = [max(4.0, float(extents[i]) - (8.0 * line_width_mm * 2)) for i in range(3)]
        zones.append({
            "id": "zone_bulk_interior",
            "type": "bulk_interior",
            "criticality": 0.10,
            "center": [float(c) for c in mesh.centroid],
            "bounds": {
                "shape": "box",
                "extents": [round(x, 2) for x in inset_extents]
            },
            "evidence": "Interior core volume situated far from structural features and cosmetic surfaces",
            "detection_method": "geometric_volume_inset",
            "default_treatment": "Sparse infill reduction (5-10% lightning/gyroid) & 2 walls for massive speed/material savings"
        })

    return {
        "zones": zones,
        "zone_count": len(zones),
        "critical_zones_count": len([z for z in zones if z["criticality"] >= 0.80]),
        "has_bulk_interior": any(z["type"] == "bulk_interior" for z in zones),
        "has_fastener_zones": any(z["type"] == "fastener" for z in zones),
        "has_neck_zones": any(z["type"] == "neck" for z in zones),
    }
