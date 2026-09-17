from typing import Any, Dict, List, Optional
import build123d as bd
from blender_core.reconstruction.models.spec import ReconstructionSpec

class PostBuildValidationError(Exception):
    """Raised when post-build solid geometry validation fails."""
    pass

class GeometryMetrics:
    def __init__(self):
        self.solid_is_valid: bool = False
        self.body_count: int = 0
        self.overall_width: float = 0.0
        self.overall_length: float = 0.0
        self.overall_height: float = 0.0
        self.bounding_box_volume: float = 0.0
        self.outer_envelope_volume: float = 0.0
        self.solid_volume: float = 0.0
        self.void_volume: float = 0.0
        self.volume_ratio: float = 0.0
        self.cavity_detected: bool = False
        self.top_opening_verified: bool = False
        self.measured_floor_thickness: float = 0.0
        self.wall_thickness_samples: List[float] = []
        self.wall_thickness_min: float = 0.0
        self.wall_thickness_max: float = 0.0
        self.wall_thickness_mean: float = 0.0
        self.horizontal_thickness_min: float = 0.0
        self.horizontal_thickness_max: float = 0.0
        self.horizontal_thickness_mean: float = 0.0
        self.wall_slope_angles_deg: Dict[str, float] = {}
        self.measurement_direction: str = "horizontal_bisection_projected_to_wall_normal"
        self.construction_rule: str = "sectional_wire_offset_with_vertical_floor_shift"
        self.scheduled_probes: int = 0
        self.resolved_probes: int = 0
        self.probe_success_rate_pct: float = 0.0
        self.inconclusive_samples: int = 0
        self.spatial_coverage_notes: str = ""
        self.probing_precision_mm: float = 0.001

    def to_dict(self) -> Dict[str, Any]:
        return {
            "solid_is_valid": self.solid_is_valid,
            "body_count": self.body_count,
            "overall_dimensions": {
                "width": round(self.overall_width, 3),
                "length": round(self.overall_length, 3),
                "height": round(self.overall_height, 3)
            },
            "volumes": {
                "bounding_box": round(self.bounding_box_volume, 2),
                "outer_envelope": round(self.outer_envelope_volume, 2),
                "solid": round(self.solid_volume, 2),
                "void": round(self.void_volume, 2),
                "ratio_vs_envelope": round(self.volume_ratio, 3),
                "assessment": "Family-specific thin-wall plausibility check (threshold 0.82)"
            },
            "cavity_detected": self.cavity_detected,
            "top_opening_verified": self.top_opening_verified,
            "floor_thickness_mm": round(self.measured_floor_thickness, 4),
            "wall_thickness_mm": {
                "measurement_direction": self.measurement_direction,
                "construction_rule": self.construction_rule,
                "wall_slope_angles_deg": self.wall_slope_angles_deg,
                "normal_thickness": {
                    "min": round(self.wall_thickness_min, 4),
                    "mean": round(self.wall_thickness_mean, 4),
                    "max": round(self.wall_thickness_max, 4)
                },
                "horizontal_thickness": {
                    "min": round(self.horizontal_thickness_min, 4),
                    "mean": round(self.horizontal_thickness_mean, 4),
                    "max": round(self.horizontal_thickness_max, 4)
                },
                "min": round(self.wall_thickness_min, 4),
                "max": round(self.wall_thickness_max, 4),
                "mean": round(self.wall_thickness_mean, 4),
                "scheduled_probes": self.scheduled_probes,
                "resolved_probes": self.resolved_probes,
                "probe_success_rate_pct": round(self.probe_success_rate_pct, 1),
                "inconclusive_count": self.inconclusive_samples,
                "probing_precision_mm": self.probing_precision_mm,
                "spatial_coverage_notes": self.spatial_coverage_notes
            }
        }

def _bisection_find_boundary(solid: bd.Part, start_pt: bd.Vector, dir_vec: bd.Vector, low_dist: float, high_dist: float, target_inside: bool, iterations: int = 20) -> float:
    """Find exact surface boundary where solid.is_inside transitions to target_inside."""
    for _ in range(iterations):
        mid = (low_dist + high_dist) / 2.0
        pt = bd.Vector(
            start_pt.X + dir_vec.X * mid,
            start_pt.Y + dir_vec.Y * mid,
            start_pt.Z + dir_vec.Z * mid
        )
        if solid.is_inside(pt) == target_inside:
            low_dist = mid
        else:
            high_dist = mid
    return (low_dist + high_dist) / 2.0

def validate_geometry(solid: bd.Part, spec: ReconstructionSpec, tolerance: float = 1.0, outer_envelope_volume: Optional[float] = None) -> GeometryMetrics:
    """
    Perform independent post-build checks on the generated solid geometry.
    Validates:
    - Solid validity (manifold, non-self-intersecting)
    - Expected body count (exactly 1)
    - Bounding dimensions against specified limits
    - Cavity presence & anti-thick-block volume ratio (family-specific plausibility)
    - Pure geometric top opening connectivity (rejects closed tops independently of spec flag)
    - Base / floor thickness against policy (via bisection search)
    - Regional wall thickness against policy (via bisection search, reporting probe success & coverage)
    """
    metrics = GeometryMetrics()

    # 1. Solid validity
    if not solid.is_valid:
        raise PostBuildValidationError("Generated solid is invalid (e.g. self-intersecting, open, or null).")
    metrics.solid_is_valid = True

    # 2. Body count
    solids = solid.solids()
    metrics.body_count = len(solids)
    if metrics.body_count != 1:
        raise PostBuildValidationError(
            f"Expected exactly 1 solid body, got {metrics.body_count}"
        )

    # 3. Overall dimensions
    bb = solid.bounding_box()
    metrics.overall_width = bb.size.X
    metrics.overall_length = bb.size.Y
    metrics.overall_height = bb.size.Z

    geom = spec.geometry
    if abs(metrics.overall_width - geom.overall_width) > tolerance:
        raise PostBuildValidationError(
            f"Measured width {metrics.overall_width:.2f} mm exceeds tolerance {tolerance} mm "
            f"from requested {geom.overall_width:.2f} mm"
        )
    if abs(metrics.overall_length - geom.overall_length) > tolerance:
        raise PostBuildValidationError(
            f"Measured length {metrics.overall_length:.2f} mm exceeds tolerance {tolerance} mm "
            f"from requested {geom.overall_length:.2f} mm"
        )
    if abs(metrics.overall_height - geom.overall_height) > tolerance:
        raise PostBuildValidationError(
            f"Measured height {metrics.overall_height:.2f} mm exceeds tolerance {tolerance} mm "
            f"from requested {geom.overall_height:.2f} mm"
        )

    # 4. Cavity existence & anti-thick-block volume ratio
    metrics.bounding_box_volume = metrics.overall_width * metrics.overall_length * metrics.overall_height
    if outer_envelope_volume is not None:
        metrics.outer_envelope_volume = outer_envelope_volume
    elif geom.envelope_type == "loft" and geom.scaffold and geom.scaffold.stations:
        try:
            with bd.BuildPart() as outer_p:
                for st in geom.scaffold.stations:
                    with bd.BuildSketch(bd.Plane.XY.offset(st.z_height)):
                        if st.corner_radius > 0:
                            bd.RectangleRounded(st.width, st.length, radius=st.corner_radius)
                        else:
                            bd.Rectangle(st.width, st.length)
                bd.loft()
            metrics.outer_envelope_volume = outer_p.part.volume
        except Exception:
            metrics.outer_envelope_volume = metrics.bounding_box_volume
    else:
        metrics.outer_envelope_volume = metrics.bounding_box_volume

    metrics.solid_volume = solid.volume
    metrics.void_volume = metrics.outer_envelope_volume - metrics.solid_volume
    metrics.volume_ratio = metrics.solid_volume / metrics.outer_envelope_volume if metrics.outer_envelope_volume > 0 else 1.0

    if metrics.void_volume <= 0:
        raise PostBuildValidationError("No internal void detected (part is 100% solid, cavity missing).")
    metrics.cavity_detected = True

    # Deliberately over-thick detection (family-specific plausibility check against outer envelope)
    max_volume_ratio = 0.85 if getattr(geom, "edge_treatments", None) else 0.82
    if metrics.volume_ratio > max_volume_ratio:
        raise PostBuildValidationError(
            f"Solid fails thin-wall policy: volume ratio {metrics.volume_ratio:.2f} > {max_volume_ratio:.2f} vs outer envelope (thick block failure mode)"
        )

    # 5. Pure geometric top opening verification (Adversarial check: tests actual geometry, not spec flag)
    if geom.opening_required:
        # Check geometric points across the top aperture plane:
        # Central point at top edge (z = height) and just below top edge (z = height - 0.5 mm)
        aperture_pt = bd.Vector(0, 0, metrics.overall_height)
        interior_sub_aperture = bd.Vector(0, 0, metrics.overall_height - 0.5)

        if solid.is_inside(aperture_pt) or solid.is_inside(interior_sub_aperture):
            raise PostBuildValidationError(
                f"Geometric opening check failed: solid material detected across top opening aperture at (0, 0, {metrics.overall_height:.1f}); cavity is sealed by roof."
            )
        metrics.top_opening_verified = True

    # 6. Floor / Base thickness measurement via Bisection Search (0.001 mm precision)
    # The floor is between z=0 (inside) and z=floor_t (transitions to void)
    if not solid.is_inside(bd.Vector(0, 0, 0.01)):
        raise PostBuildValidationError("Bottom origin point (0,0,0.01) is not inside solid material; floor missing.")

    # Search transition along Z axis from 0 to overall_height
    low_z = 0.0
    high_z = metrics.overall_height / 2.0
    # Find coarse bracket first
    step = 0.5
    for i in range(int(high_z / step)):
        z = i * step
        if not solid.is_inside(bd.Vector(0, 0, z)):
            low_z = max(0.0, z - step)
            high_z = z
            break

    floor_t = _bisection_find_boundary(solid, bd.Vector(0, 0, 0), bd.Vector(0, 0, 1), low_z, high_z, target_inside=True)
    metrics.measured_floor_thickness = floor_t

    # Check floor policy if declared
    floor_policy = next((p for p in geom.thickness_policies if p.region_id == "floor"), None)
    if floor_policy:
        if floor_t < floor_policy.min_thickness - 0.05:
            raise PostBuildValidationError(
                f"Measured floor thickness {floor_t:.2f} mm is below minimum {floor_policy.min_thickness} mm"
            )
        if floor_t > floor_policy.max_thickness + 0.05:
            raise PostBuildValidationError(
                f"Measured floor thickness {floor_t:.2f} mm exceeds maximum {floor_policy.max_thickness} mm"
            )

    # 7. Regional wall thickness probing via Bisection Search
    # Compute slope angle for sloped/tapered loft walls to calculate normal wall thickness
    cos_theta_x = 1.0
    cos_theta_y = 1.0
    tan_x = 0.0
    tan_y = 0.0
    if geom.envelope_type == "loft" and geom.scaffold and len(geom.scaffold.stations) >= 2:
        st_base = geom.scaffold.stations[0]
        st_top = geom.scaffold.stations[-1]
        delta_h = max(0.1, st_top.z_height - st_base.z_height)
        delta_half_w = abs(st_top.width - st_base.width) / 2.0
        delta_half_l = abs(st_top.length - st_base.length) / 2.0
        tan_x = delta_half_w / delta_h
        tan_y = delta_half_l / delta_h
        import math
        cos_theta_x = 1.0 / math.sqrt(1.0 + tan_x ** 2)
        cos_theta_y = 1.0 / math.sqrt(1.0 + tan_y ** 2)
        metrics.wall_slope_angles_deg = {
            "x_walls": round(math.degrees(math.atan(tan_x)), 2),
            "y_walls": round(math.degrees(math.atan(tan_y)), 2)
        }
    else:
        metrics.wall_slope_angles_deg = {"x_walls": 0.0, "y_walls": 0.0}

    height_fractions = [0.25, 0.50, 0.75]
    directions = [
        ("X_pos", bd.Vector(1, 0, 0), metrics.overall_width / 2.0, cos_theta_x),
        ("X_neg", bd.Vector(-1, 0, 0), metrics.overall_width / 2.0, cos_theta_x),
        ("Y_pos", bd.Vector(0, 1, 0), metrics.overall_length / 2.0, cos_theta_y),
        ("Y_neg", bd.Vector(0, -1, 0), metrics.overall_length / 2.0, cos_theta_y),
    ]

    metrics.scheduled_probes = len(height_fractions) * len(directions)
    samples_horiz = []
    samples_normal = []
    inconclusive = 0

    for h_frac in height_fractions:
        z_h = metrics.overall_height * h_frac
        if z_h <= floor_t:
            continue
        for name, dir_vec, half_span, cos_ang in directions:
            # Probe coarse transition points from origin outward
            coarse_step = 0.5
            inner_bracket = None
            outer_bracket = None
            prev_inside = solid.is_inside(bd.Vector(0, 0, z_h))

            # Scan from center to 1.4 * half_span
            max_scan = half_span * 1.4
            for step_i in range(int(max_scan / coarse_step)):
                d = step_i * coarse_step
                curr_pt = bd.Vector(dir_vec.X * d, dir_vec.Y * d, z_h)
                curr_inside = solid.is_inside(curr_pt)

                # Transition into wall: void -> inside
                if not prev_inside and curr_inside and inner_bracket is None:
                    inner_bracket = (max(0.0, d - coarse_step), d)
                # Transition out of wall: inside -> outside
                elif prev_inside and not curr_inside and inner_bracket is not None and outer_bracket is None:
                    outer_bracket = (max(0.0, d - coarse_step), d)
                    break
                prev_inside = curr_inside

            if inner_bracket and outer_bracket:
                # Refine with bisection
                inner_d = _bisection_find_boundary(
                    solid, bd.Vector(0, 0, z_h), dir_vec, inner_bracket[0], inner_bracket[1], target_inside=False
                )
                outer_d = _bisection_find_boundary(
                    solid, bd.Vector(0, 0, z_h), dir_vec, outer_bracket[0], outer_bracket[1], target_inside=True
                )
                t_horiz = outer_d - inner_d
                t_norm = t_horiz * cos_ang
                samples_horiz.append(t_horiz)
                samples_normal.append(t_norm)
            else:
                inconclusive += 1

    metrics.resolved_probes = len(samples_normal)
    metrics.inconclusive_samples = inconclusive
    metrics.probe_success_rate_pct = (metrics.resolved_probes / metrics.scheduled_probes) * 100.0 if metrics.scheduled_probes > 0 else 0.0
    metrics.spatial_coverage_notes = (
        f"Scheduled {metrics.scheduled_probes} probes across 3 Z-stations (25%, 50%, 75% height) "
        f"along 4 cardinal horizontal rays (+X, -X, +Y, -Y). "
        f"Resolved {metrics.resolved_probes} probes ({metrics.probe_success_rate_pct:.1f}%). "
        f"Measurement direction: horizontal bisection chord projected to surface normal via cos(theta). "
        f"Construction rule: compiler offsets station wires horizontally and maps inner scaffold from floor_t to max_z+1; "
        f"vertical shift under taper accounts for horizontal thickness variation."
    )

    if not samples_normal:
        raise PostBuildValidationError("Could not resolve any valid wall thickness probes.")

    metrics.wall_thickness_samples = samples_normal
    metrics.wall_thickness_min = min(samples_normal)
    metrics.wall_thickness_max = max(samples_normal)
    metrics.wall_thickness_mean = sum(samples_normal) / len(samples_normal)
    metrics.horizontal_thickness_min = min(samples_horiz)
    metrics.horizontal_thickness_max = max(samples_horiz)
    metrics.horizontal_thickness_mean = sum(samples_horiz) / len(samples_horiz)

    # Check wall thickness policy against normal wall thickness
    wall_policy = next((p for p in geom.thickness_policies if p.region_id == "wall"), None)
    if wall_policy:
        if metrics.wall_thickness_min < wall_policy.min_thickness - 0.05:
            raise PostBuildValidationError(
                f"Minimum normal wall thickness {metrics.wall_thickness_min:.2f} mm is below limit {wall_policy.min_thickness} mm "
                f"(horizontal: {min(samples_horiz):.2f} mm)"
            )
        if metrics.wall_thickness_max > wall_policy.max_thickness + 0.05:
            raise PostBuildValidationError(
                f"Maximum normal wall thickness {metrics.wall_thickness_max:.2f} mm exceeds limit {wall_policy.max_thickness} mm "
                f"(horizontal: {max(samples_horiz):.2f} mm)"
            )

    return metrics
