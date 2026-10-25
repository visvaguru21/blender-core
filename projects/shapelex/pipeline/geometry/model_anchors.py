"""Shared model-space annotation anchors in millimetres."""
import math


def named_world_anchors(entry: dict) -> dict[str, tuple[float, float, float]]:
    """Named anchors shared by CPU and Blender; coordinates use model parameters."""
    p = entry.get("parameters", {})
    term = entry["id"]
    if term == "bezel":
        opening, opening_h = p["opening width"], p["opening height"]
        rim = p["rim width"]
        base_z = p["housing height"] / 2
        z = base_z + p["rim height"]
        return {
            "open_l": (-opening / 2, 0, z), "open_r": (opening / 2, 0, z),
            "open_f": (0, -opening_h / 2, z), "open_b": (0, opening_h / 2, z),
            "rim_out_l": (-opening / 2 - rim, 0, z), "rim_top": (0, 0, z),
            "rim_label": (-(opening / 2 + rim / 2), 0, z),
            "rim_base": (0, 0, base_z),
        }
    if term == "counterbore":
        through, bore = p["hole diameter"], p["counterbore diameter"]
        top = p["plate thickness"] / 2
        return {
            "through_l": (-through / 2, 0, top), "through_r": (through / 2, 0, top),
            "bore_l": (-bore / 2, 0, top), "bore_r": (bore / 2, 0, top),
            "feature_floor": (0, 0, top - p["depth"]),
        }
    if term == "fillet":
        radius=p["radius"];cx=p["base length"]/2-radius;cy=-p["base width"]/2+radius;z=p["base height"]/2
        arc=radius/math.sqrt(2)
        return {"arc_point":(cx+arc,cy-arc,z),"arc_center":(cx,cy,z),
                "length_l":(-p["base length"]/2,cy,z),"length_r":(p["base length"]/2,cy,z),
                "width_f":(0,-p["base width"]/2,z),"width_b":(0,p["base width"]/2,z),
                "height_b":(0,0,-z),"height_t":(0,0,z)}
    if term == "stadium":
        length, width = p["overall length"], p["width"]
        x = length / 2 - width / 2
        return {
            "length_l": (-length / 2, 0, 8), "length_r": (length / 2, 0, 8),
            "width_f": (0, -width / 2, 8), "width_b": (0, width / 2, 8),
            "radius_point": (length / 2, 0, 8), "radius_center": (x,0,8),
        }
    return {}

