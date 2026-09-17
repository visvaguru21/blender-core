from typing import List
import build123d as bd
from blender_core.reconstruction.models.spec import ReconstructionSpec

class BuildError(Exception):
    """Raised when CAD generation fails."""
    pass

def build_geometry(spec: ReconstructionSpec) -> bd.Part:
    """
    Deterministically compile the geometry from the specification using build123d.
    Consumes scaffold sections, envelope type, dimensions, cavity, and thickness settings.
    """
    geom = spec.geometry
    env_type = geom.envelope_type

    try:
        if env_type == "extrude":
            solid = _build_extrude_container(geom)
        elif env_type == "loft":
            solid = _build_loft_container(geom)
        elif env_type == "asymmetric_calibrator":
            solid = _build_asymmetric_calibrator(geom)
        else:
            raise BuildError(f"Unsupported envelope_type: {env_type}")

        if getattr(geom, "edge_treatments", None):
            solid = _apply_edge_treatments(solid, geom.edge_treatments, geom)

        return solid
    except Exception as e:
        if isinstance(e, BuildError):
            raise
        raise BuildError(f"Failed to build geometry: {e}")

def _build_extrude_container(geom) -> bd.Part:
    width = geom.overall_width
    length = geom.overall_length
    height = geom.overall_height
    wall_t = geom.wall_thickness
    floor_t = geom.floor_thickness

    with bd.BuildPart() as part:
        # Outer body centered on XY, sitting on Z=0
        bd.Box(width, length, height, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        
        if not geom.closed_top:
            # Cavity breaks through top (+2mm)
            cavity_w = width - 2.0 * wall_t
            cavity_l = length - 2.0 * wall_t
            cavity_h = height - floor_t + 2.0
            with bd.Locations((0, 0, floor_t)):
                bd.Box(
                    cavity_w,
                    cavity_l,
                    cavity_h,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT
                )
        else:
            # Sealed internal cavity (ceiling exists)
            cavity_w = width - 2.0 * wall_t
            cavity_l = length - 2.0 * wall_t
            cavity_h = max(1.0, height - floor_t - 3.0)
            with bd.Locations((0, 0, floor_t)):
                bd.Box(
                    cavity_w,
                    cavity_l,
                    cavity_h,
                    align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                    mode=bd.Mode.SUBTRACT
                )

    if not part.part.is_valid:
        raise BuildError("Constructed extruded container solid is invalid.")
    return part.part

def _build_loft_container(geom) -> bd.Part:
    stations = geom.scaffold.stations
    if not stations:
        raise BuildError("Loft container requires scaffold stations.")

    wall_t = geom.wall_thickness
    floor_t = geom.floor_thickness

    with bd.BuildPart() as part:
        # 1. Outer loft
        for st in stations:
            with bd.BuildSketch(bd.Plane.XY.offset(st.z_height)):
                if st.corner_radius > 0:
                    bd.RectangleRounded(st.width, st.length, radius=st.corner_radius)
                else:
                    bd.Rectangle(st.width, st.length)
        bd.loft()

        # 2. Inner cavity loft (if not closed top)
        if not geom.closed_top:
            # Shift stations up by floor_t for inner cavity
            max_z = max(st.z_height for st in stations)
            inner_stations = []
            for st in stations:
                # Inward offset for inner wire
                inner_w = max(1.0, st.width - 2.0 * wall_t)
                inner_l = max(1.0, st.length - 2.0 * wall_t)
                # Map z relative to floor_t and extend top by 1mm
                if st.z_height == 0:
                    inner_z = floor_t
                elif st.z_height == max_z:
                    inner_z = max_z + 1.0
                else:
                    ratio = st.z_height / max_z
                    inner_z = floor_t + ratio * (max_z - floor_t)
                inner_stations.append((inner_w, inner_l, inner_z, st.corner_radius))

            for in_w, in_l, in_z, r in inner_stations:
                with bd.BuildSketch(bd.Plane.XY.offset(in_z)):
                    if r > 0 and r > wall_t:
                        bd.RectangleRounded(in_w, in_l, radius=r - wall_t)
                    else:
                        bd.Rectangle(in_w, in_l)
            bd.loft(mode=bd.Mode.SUBTRACT)

    if not part.part.is_valid:
        raise BuildError("Constructed loft container solid is invalid.")
    return part.part

def _build_asymmetric_calibrator(geom) -> bd.Part:
    width = geom.overall_width
    length = geom.overall_length
    height = geom.overall_height
    wall_t = geom.wall_thickness
    floor_t = geom.floor_thickness

    with bd.BuildPart() as part:
        # Outer body
        bd.Box(width, length, height, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        
        # Hollow cavity
        cavity_w = width - 2.0 * wall_t
        cavity_l = length - 2.0 * wall_t
        cavity_h = height - floor_t + 2.0
        with bd.Locations((0, 0, floor_t)):
            bd.Box(
                cavity_w,
                cavity_l,
                cavity_h,
                align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN),
                mode=bd.Mode.SUBTRACT
            )

        # Distinct asymmetric cut-out on right side (all through Y) at top (+Z, +X)
        notch_w = width * 0.35
        notch_l = length + 4.0 # Cuts completely through depth
        notch_h = height * 0.40
        notch_x = (width / 2.0) - (notch_w / 2.0)
        notch_y = 0.0 # Centered on Y
        notch_z = height - (notch_h / 2.0) + 0.5

        with bd.Locations((notch_x, notch_y, notch_z)):
            bd.Box(notch_w + 1.0, notch_l, notch_h + 1.0, mode=bd.Mode.SUBTRACT)

    if not part.part.is_valid:
        raise BuildError("Constructed asymmetric calibrator solid is invalid.")
    return part.part

def _apply_edge_treatments(solid: bd.Part, treatments: List, geom) -> bd.Part:
    """
    Deterministically apply ergonomic fillets and chamfers using semantic selectors.
    Bypasses the Topological Naming Problem by selecting edges dynamically via geometric invariants
    (Z displacement, elevation, and radial distance).
    """
    current_solid = solid
    height = geom.overall_height

    for t in treatments:
        with bd.BuildPart() as bp:
            bd.add(current_solid)
            edges_to_treat = []

            if t.target_selector in ["outer_vertical_corners", "inner_vertical_corners"]:
                # Vertical corner edges have substantial Z span: dz > 0.4 * height
                vert_edges = [e for e in bp.edges() if abs(e.end_point().Z - e.start_point().Z) > 0.4 * height]
                if not vert_edges:
                    raise BuildError(f"No vertical edges found matching selector '{t.target_selector}'")
                
                # Sort by radial distance from central Z axis at edge midpoint
                vert_edges.sort(key=lambda edge: (edge.center().X**2 + edge.center().Y**2))
                
                if t.target_selector == "outer_vertical_corners":
                    edges_to_treat = vert_edges[-4:]
                else: # inner_vertical_corners
                    edges_to_treat = vert_edges[:4]
                
                if len(edges_to_treat) != 4:
                    raise BuildError(
                        f"Expected 4 corner edges for '{t.target_selector}', found {len(edges_to_treat)}"
                    )

            elif t.target_selector in ["top_outer_rim", "top_inner_rim"]:
                # Horizontal edges at top elevation
                max_z = max(e.center().Z for e in bp.edges())
                top_edges = [
                    e for e in bp.edges() 
                    if abs(e.center().Z - max_z) < 1.0 and abs(e.end_point().Z - e.start_point().Z) < 0.2
                ]
                if not top_edges:
                    raise BuildError(f"No top rim edges found matching selector '{t.target_selector}'")
                
                top_edges.sort(key=lambda edge: (edge.center().X**2 + edge.center().Y**2))
                
                if t.target_selector == "top_outer_rim":
                    edges_to_treat = top_edges[-4:]
                else: # top_inner_rim
                    edges_to_treat = top_edges[:4]

                if len(edges_to_treat) != 4:
                    raise BuildError(
                        f"Expected 4 rim edges for '{t.target_selector}', found {len(edges_to_treat)}"
                    )

            elif t.target_selector == "bottom_outer_base":
                # Horizontal edges at bottom elevation (Z near 0)
                min_z = min(e.center().Z for e in bp.edges())
                bot_edges = [
                    e for e in bp.edges()
                    if abs(e.center().Z - min_z) < 1.0 and abs(e.end_point().Z - e.start_point().Z) < 0.2
                ]
                if not bot_edges:
                    raise BuildError(f"No bottom base edges found matching selector '{t.target_selector}'")
                
                bot_edges.sort(key=lambda edge: (edge.center().X**2 + edge.center().Y**2))
                edges_to_treat = bot_edges[-4:]
                if len(edges_to_treat) != 4:
                    raise BuildError(
                        f"Expected 4 base edges for '{t.target_selector}', found {len(edges_to_treat)}"
                    )
            else:
                raise BuildError(f"Unsupported target_selector: {t.target_selector}")

            # Apply treatment
            try:
                if t.treatment_type == "fillet":
                    bd.fillet(edges_to_treat, radius=t.radius_or_distance)
                elif t.treatment_type == "chamfer":
                    bd.chamfer(edges_to_treat, length=t.radius_or_distance)
                else:
                    raise BuildError(f"Unsupported treatment_type: {t.treatment_type}")
            except Exception as fe:
                raise BuildError(f"Failed to apply {t.treatment_type} with {t.target_selector}: {fe}")

            if not bp.part.is_valid:
                raise BuildError(f"Solid became invalid after applying {t.treatment_type} to {t.target_selector}")
            current_solid = bp.part

    return current_solid

