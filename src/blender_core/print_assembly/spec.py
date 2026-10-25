"""Strict job contract; lengths are millimetres and clearance is radial."""

from copy import deepcopy
from pathlib import Path
import math
import re


def number(value, name, minimum=0, strict=True):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    value = float(value)
    if not math.isfinite(value) or (value <= minimum if strict else value < minimum):
        raise ValueError(f"Invalid {name}")
    return value


def vector(value, name):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{name} needs three coordinates")
    return [number(x, name, -math.inf) for x in value]


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", value):
        raise ValueError("Part IDs must be safe names of at most 64 characters")
    return value


def keys(value, allowed, required=()):
    if not isinstance(value, dict) or set(value) - set(allowed) or set(required) - set(value):
        raise ValueError(f"Expected fields {sorted(allowed)}; required {sorted(required)}")


def normalize(raw, base_dir=Path.cwd()):
    keys(raw, {"sources", "cuts", "joints", "connector", "printer", "objective"}, {"sources"})
    spec = deepcopy(raw)
    sources = spec["sources"]
    if not isinstance(sources, list) or not 1 <= len(sources) <= 32:
        raise ValueError("Provide 1–32 source solids")
    ids = set()
    for source in sources:
        keys(source, {"id", "path", "scale_to_mm", "color"}, {"id", "path"})
        name = identifier(source["id"])
        if name in ids:
            raise ValueError("Duplicate source ID")
        ids.add(name)
        path = (Path(base_dir) / source["path"]).resolve()
        if not path.is_file() or path.suffix.lower() not in {".stl", ".3mf"}:
            raise ValueError("Sources must be existing STL or 3MF files")
        source["path"] = str(path)
        source["scale_to_mm"] = number(source.get("scale_to_mm", 1), "scale_to_mm")
        if path.suffix.lower() == ".3mf" and source["scale_to_mm"] != 1:
            raise ValueError("3MF has declared units; scale_to_mm must be 1")
        color = source.get("color", "#B0BEC5")
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            raise ValueError("Colors must be #RRGGBB")
        source["color"] = color
    printer = spec.setdefault("printer", {})
    keys(printer, {"name", "nozzle_mm", "material", "build_volume_mm"})
    printer.setdefault("name", "Bambu Lab P1S")
    printer.setdefault("material", "PLA")
    printer["nozzle_mm"] = number(printer.get("nozzle_mm", 0.4), "nozzle_mm")
    printer["build_volume_mm"] = vector(printer.get("build_volume_mm", [256, 256, 256]), "build_volume_mm")
    if min(printer["build_volume_mm"]) <= 0:
        raise ValueError("Build volume must be positive")
    cuts = spec.setdefault("cuts", [])
    joints = spec.setdefault("joints", [])
    if not isinstance(cuts, list) or len(cuts) > 8 or not isinstance(joints, list) or len(joints) > 16:
        raise ValueError("At most eight cuts and sixteen joints per preview")
    used_sources = set()
    source_ids = set(ids)
    for cut in cuts:
        keys(cut, {"source", "origin_mm", "normal", "negative_color", "positive_color"}, {"source", "origin_mm", "normal"})
        if cut["source"] not in source_ids or cut["source"] in used_sources:
            raise ValueError("One cut per named source is supported in this version")
        used_sources.add(cut["source"])
        for suffix in ("negative", "positive"):
            part_id = identifier(cut["source"] + "_" + suffix)
            if part_id in ids:
                raise ValueError("Cut output ID conflicts with a source")
            ids.add(part_id)
            color = cut.get(suffix + "_color")
            if color is not None and not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                raise ValueError("Cut colors must be #RRGGBB")
        plane(cut)
    remaining_ids = ids - used_sources
    for joint in joints:
        keys(joint, {"negative", "positive", "origin_mm", "normal"}, {"negative", "positive", "origin_mm", "normal"})
        if joint["negative"] == joint["positive"] or not {joint["negative"], joint["positive"]} <= remaining_ids:
            raise ValueError("Joint must connect two existing output solids")
        plane(joint)
    connector = spec.get("connector")
    if cuts or joints or connector is not None:
        keys(connector, {"kind", "radius_mm", "engagement_mm", "root_mm", "radial_clearance_mm", "axial_clearance_mm", "min_wall_mm", "count"},
             {"radius_mm", "engagement_mm", "root_mm", "radial_clearance_mm", "axial_clearance_mm", "min_wall_mm"})
        connector.setdefault("kind", "loose_dowels")
        if connector["kind"] not in {"loose_dowels", "integral_pins"}:
            raise ValueError("Connector kind must be loose_dowels or integral_pins")
        for key in set(connector) - {"count", "kind"}:
            connector[key] = number(connector[key], key)
        connector.setdefault("count", 2)
        if type(connector["count"]) is not int or not 1 <= connector["count"] <= 4:
            raise ValueError("Connector count must be 1–4")
        if 2 * connector["radius_mm"] < 3 * printer["nozzle_mm"]:
            raise ValueError("Connector diameter must span at least three nozzle diameters")
    objective = spec.setdefault("objective", {})
    keys(objective, {"min_time_savings_percent", "min_filament_savings_percent", "max_time_regression_percent", "max_filament_regression_percent"})
    for key, default in (("min_time_savings_percent", 5), ("min_filament_savings_percent", 5),
                         ("max_time_regression_percent", 0), ("max_filament_regression_percent", 0)):
        objective[key] = number(objective.get(key, default), key, 0, strict=False)
    return spec


def plane(value):
    value["origin_mm"] = vector(value["origin_mm"], "origin_mm")
    normal = vector(value["normal"], "normal")
    length = math.sqrt(sum(x * x for x in normal))
    if length <= 1e-12:
        raise ValueError("Cut normal must be nonzero")
    value["normal"] = [x / length for x in normal]
