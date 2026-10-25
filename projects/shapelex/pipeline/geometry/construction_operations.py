"""Dimension-bound CAD examples for common construction operations."""
from __future__ import annotations

import math

from build123d import Align, Axis, Box, Circle, Compound, Cylinder, Edge, Face, Helix, Plane, Pos, Rectangle, Wire, extrude, loft, revolve, sweep


OPERATION_VARIANTS = {
    "draft-extrusion", "draft-revolution", "draft-sweep", "draft-loft",
    "draft-tapered-extrusion", "draft-extruded-cut", "draft-helical-sweep", "draft-shell",
    "draft-boolean-union", "draft-boolean-intersection", "draft-boolean-subtraction", "draft-mirror",
    "draft-inset", "draft-split", "draft-trim", "draft-draft", "draft-wrap",
    "draft-surface-fill", "draft-stitch", "draft-subdivision-smoothing",
    "draft-thin-wall-extrusion", "draft-rib-construction",
}


def build_operation(entry: dict, p: dict):
    """Build a simple, exact sample illustrating the named construction feature."""
    variant = entry["variant"]
    if variant == "draft-extrusion":
        width, height, length = p["profile width"], p["profile height"], p["extrusion length"]
        if min(width, height, length) <= 0:
            raise ValueError(f"{entry['id']}: extrusion dimensions must be positive")
        return extrude(Rectangle(width, height), amount=length), {**p}

    if variant == "draft-revolution":
        radius, height = p["profile radius"], p["profile height"]
        if radius <= 0 or height <= 0:
            raise ValueError(f"{entry['id']}: revolution profile dimensions must be positive")
        profile = Face(Wire.make_polygon([
            (0, 0, 0), (radius, 0, 0), (radius, 0, height), (0, 0, height),
        ]))
        return revolve(profile, axis=Axis.Z), {**p, "revolution angle": 360.0}

    if variant == "draft-sweep":
        tube_diameter, path_radius, sweep_angle = p["tube diameter"], p["path radius"], p["sweep angle"]
        if tube_diameter <= 0 or path_radius <= tube_diameter / 2 or not 0 < sweep_angle <= 270:
            raise ValueError(f"{entry['id']}: sweep path and profile dimensions are invalid")
        path = Edge.make_circle(path_radius, Plane.XY, start_angle=0, end_angle=sweep_angle)
        start = (path_radius, 0, 0)
        section_plane = Plane(origin=start, x_dir=(0, 0, 1), z_dir=(0, 1, 0))
        section = section_plane * Circle(tube_diameter / 2)
        return sweep(section, path), {**p, "path kind": "circular arc"}

    if variant == "draft-loft":
        base_width, top_width, height = p["base width"], p["top width"], p["loft height"]
        if min(base_width, top_width, height) <= 0:
            raise ValueError(f"{entry['id']}: loft dimensions must be positive")
        sections = [Rectangle(base_width, base_width), Pos(0, 0, height) * Rectangle(top_width, top_width)]
        return loft(sections), {**p, "section profile": "square"}

    if variant == "draft-tapered-extrusion":
        width, height, length, taper_angle = (
            p["profile width"], p["profile height"], p["extrusion length"], p["taper angle"]
        )
        if min(width, height, length) <= 0 or not 0 <= taper_angle < 30:
            raise ValueError(f"{entry['id']}: tapered extrusion dimensions or angle are invalid")
        return extrude(Rectangle(width, height), amount=length, taper=taper_angle), {**p}

    if variant == "draft-extruded-cut":
        stock_width, stock_height, stock_depth = p["stock width"], p["stock height"], p["stock depth"]
        cut_width, cut_height, cut_depth = p["cut width"], p["cut height"], p["cut depth"]
        if min(stock_width, stock_height, stock_depth, cut_width, cut_height, cut_depth) <= 0:
            raise ValueError(f"{entry['id']}: extruded-cut dimensions must be positive")
        if cut_width >= stock_width or cut_height >= stock_height or cut_depth >= stock_depth:
            raise ValueError(f"{entry['id']}: extruded cut must fit within its stock")
        stock = Box(stock_width, stock_height, stock_depth)
        cutter = Pos(0, 0, stock_depth / 2 - cut_depth / 2) * Box(cut_width, cut_height, cut_depth)
        return stock - cutter, {**p, "cut floor z": stock_depth / 2 - cut_depth}

    if variant == "draft-helical-sweep":
        tube_diameter, radius, pitch, turns = (
            p["tube diameter"], p["helix radius"], p["pitch"], p["turns"]
        )
        if tube_diameter <= 0 or radius <= tube_diameter / 2 or pitch <= 0 or turns <= 0:
            raise ValueError(f"{entry['id']}: helical sweep dimensions must be positive and clear")
        height = pitch * turns
        path = Helix(pitch=pitch, height=height, radius=radius)
        tangent = (0, 2 * math.pi * radius, pitch)
        section_plane = Plane(origin=(radius, 0, 0), x_dir=(1, 0, 0), z_dir=tangent)
        section = section_plane * Circle(tube_diameter / 2)
        return sweep(section, path), {**p, "helix height": height, "path kind": "helix"}

    if variant == "draft-shell":
        width, depth, height, wall = p["outer width"], p["outer depth"], p["outer height"], p["wall thickness"]
        if min(width, depth, height, wall) <= 0 or 2 * wall >= min(width, depth) or wall >= height:
            raise ValueError(f"{entry['id']}: shell wall must leave a positive interior")
        outer = Box(width, depth, height, align=(Align.CENTER, Align.CENTER, Align.MIN))
        inner = Pos(0, 0, wall) * Box(
            width - 2 * wall, depth - 2 * wall, height,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
        return outer - inner, {**p, "interior width": width - 2 * wall, "interior depth": depth - 2 * wall}

    if variant in {"draft-boolean-union", "draft-boolean-intersection", "draft-boolean-subtraction"}:
        edge, overlap = p["block edge"], p["overlap"]
        if edge <= 0 or not 0 < overlap < edge:
            raise ValueError(f"{entry['id']}: Boolean block overlap must be positive and less than the block edge")
        first = Box(edge, edge, edge)
        second = Pos(edge - overlap, 0, 0) * Box(edge, edge, edge)
        if variant == "draft-boolean-union":
            result = first + second
        elif variant == "draft-boolean-intersection":
            result = first & second
        else:
            result = first - second
        return result, {**p, "intersection volume": edge**2 * overlap}

    if variant == "draft-mirror":
        edge, offset = p["block edge"], p["center offset"]
        if edge <= 0 or offset < edge / 2:
            raise ValueError(f"{entry['id']}: mirrored blocks must remain on opposite sides of the mirror plane")
        first = Pos(offset, 0, 0) * Box(edge, edge, edge)
        reflected = Pos(-offset, 0, 0) * Box(edge, edge, edge)
        return Compound(children=[first, reflected]), {**p, "mirror plane": "YZ at X=0"}

    if variant == "draft-inset":
        width, depth, height, border = p["panel width"], p["panel depth"], p["panel thickness"], p["inset width"]
        if min(width, depth, height, border) <= 0 or 2 * border >= min(width, depth):
            raise ValueError(f"{entry['id']}: inset border must leave a positive central field")
        panel = Box(width, depth, height, align=(Align.CENTER, Align.CENTER, Align.MIN))
        pocket_depth = p["inset height"]
        if pocket_depth >= height:
            raise ValueError(f"{entry['id']}: inset depth must leave a floor")
        field = Pos(0, 0, height-pocket_depth) * Box(width-2*border, depth-2*border, pocket_depth+1, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return panel-field, {**p, "inset border": border, "inset depth": pocket_depth}

    if variant == "draft-split":
        edge, gap = p["block edge"], p["split gap"]
        if edge <= 0 or gap <= 0 or gap >= edge/2:
            raise ValueError(f"{entry['id']}: split gap must be positive and smaller than half the block")
        left = Pos(-(edge+gap)/2, 0, 0) * Box(edge, edge, edge)
        right = Pos((edge+gap)/2, 0, 0) * Box(edge, edge, edge)
        return Compound(children=[left,right]), {**p, "separation": gap}

    if variant == "draft-trim":
        width, depth, height, trim = p["stock width"], p["stock depth"], p["stock height"], p["trim size"]
        if min(width, depth, height, trim) <= 0 or trim >= min(width, depth, height)/2:
            raise ValueError(f"{entry['id']}: trim must leave a positive stock core")
        stock = Box(width, depth, height, align=(Align.CENTER, Align.CENTER, Align.MIN))
        corner = Pos(width/2-trim/2, depth/2-trim/2, height-trim/2) * Box(trim, trim, trim)
        return stock-corner, {**p, "removed corner volume": trim**3}

    if variant == "draft-draft":
        width, depth, length, angle = p["profile width"], p["profile depth"], p["extrusion length"], p["draft angle"]
        if min(width, depth, length) <= 0 or not 0 <= angle < 30:
            raise ValueError(f"{entry['id']}: draft angle must be below 30 degrees and dimensions positive")
        return extrude(Rectangle(width, depth), amount=length, taper=angle), {**p, "draft angle": angle}

    if variant == "draft-wrap":
        outer, inner, height = p["outer radius"], p["inner radius"], p["wrap height"]
        if min(outer, inner, height) <= 0 or inner >= outer:
            raise ValueError(f"{entry['id']}: wrapped wall needs ordered positive radii")
        wrapped = Cylinder(outer, height, align=(Align.CENTER, Align.CENTER, Align.MIN)) - Cylinder(inner, height+2, align=(Align.CENTER, Align.CENTER, Align.MIN))
        return wrapped, {**p, "wall thickness": outer-inner}

    if variant == "draft-surface-fill":
        width, depth, rise = p["surface width"], p["surface depth"], p["surface rise"]
        if min(width, depth, rise) <= 0:
            raise ValueError(f"{entry['id']}: surface fill dimensions must be positive")
        sections = [Pos(0,0,0)*Rectangle(width,depth), Pos(0,0,rise)*Rectangle(width*.72,depth*.72)]
        return loft(sections), {**p, "filled boundary": "closed loft between two rectangular sections"}

    if variant == "draft-stitch":
        width, depth, height, overlap = p["patch width"], p["patch depth"], p["patch height"], p["stitch overlap"]
        if min(width, depth, height, overlap) <= 0 or overlap >= width/2:
            raise ValueError(f"{entry['id']}: stitch overlap must be smaller than half the patch width")
        first = Box(width,depth,height,align=(Align.CENTER,Align.CENTER,Align.MIN))
        second = Pos(width-overlap,0,0)*Box(width,depth,height,align=(Align.CENTER,Align.CENTER,Align.MIN))
        seam = Pos(width/2-overlap/2,0,height*.45)*Box(overlap,depth*.18,height*.1,align=(Align.CENTER,Align.CENTER,Align.MIN))
        return first+second+seam, {**p, "joined patch count":2, "construction":"continuous joined specimen"}

    if variant == "draft-subdivision-smoothing":
        width, height, depth = p["base width"], p["base height"], p["loft depth"]
        if min(width,height,depth) <= 0:
            raise ValueError(f"{entry['id']}: subdivision sample dimensions must be positive")
        sections = [Rectangle(width,height), Pos(0,0,depth*.5)*Rectangle(width*.85,height*.85), Pos(0,0,depth)*Rectangle(width*.68,height*.68)]
        return loft(sections), {**p, "control sections":3,"smoothing": "three-section loft approximation"}

    if variant == "draft-thin-wall-extrusion":
        width, depth, length, wall = p["profile width"], p["profile depth"], p["extrusion length"], p["wall thickness"]
        if min(width,depth,length,wall) <= 0 or 2*wall >= min(width,depth):
            raise ValueError(f"{entry['id']}: wall thickness must leave a positive section opening")
        profile = Rectangle(width,depth)-Rectangle(width-2*wall,depth-2*wall)
        return extrude(profile,amount=length), {**p,"section wall thickness":wall}

    if variant == "draft-rib-construction":
        width, depth, thickness, rib_height, rib_width = p["plate width"],p["plate depth"],p["plate thickness"],p["rib height"],p["rib width"]
        if min(width,depth,thickness,rib_height,rib_width) <= 0 or rib_width >= depth:
            raise ValueError(f"{entry['id']}: rib must fit on the plate")
        plate=Box(width,depth,thickness,align=(Align.CENTER,Align.CENTER,Align.MIN))
        rib=Pos(0,0,thickness)*Box(width*.8,rib_width,rib_height,align=(Align.CENTER,Align.CENTER,Align.MIN))
        return plate+rib,{**p,"rib length":width*.8}

    raise ValueError(f"No construction-operation builder for {entry['id']} ({variant})")
