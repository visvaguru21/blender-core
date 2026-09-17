from blender_core.reconstruction.models.spec import ReconstructionSpec

class PreflightError(Exception):
    """Raised when specification preflight validation fails."""
    pass

SUPPORTED_FEATURES = {"envelope", "cavity", "fillet", "chamfer", "draft", "opening"}

def validate_spec(spec: ReconstructionSpec):
    """
    Perform preflight checks on the specification before CAD compilation.
    Checks parameter bounds, units, dependencies, dimension conflicts, and thickness policy.
    """
    _check_units(spec)
    _check_unsupported_features(spec)
    _check_perspective_distortion(spec)
    _check_proportional_consistency(spec)
    _check_multiview_dimension_consistency(spec)
    _check_overall_dimensions(spec)
    _check_thickness_policy(spec)
    _check_sectional_scaffold(spec)
    _check_parameter_bounds(spec)
    _check_acyclic_dependencies(spec)

def _check_perspective_distortion(spec: ReconstructionSpec):
    ev = spec.evidence
    if hasattr(ev, "is_orthographic") and not ev.is_orthographic:
        raise PreflightError(
            "Perspective projection detected (is_orthographic=False). Orthographic CAD reconstruction from perspective concept art is underdetermined."
        )
    if hasattr(ev, "perspective_distortion_score") and ev.perspective_distortion_score > 0.3:
        raise PreflightError(
            f"Perspective distortion score {ev.perspective_distortion_score:.2f} exceeds threshold 0.30. Input is underdetermined for orthographic CAD."
        )
    for panel in ev.panels:
        if panel.projection_type == "perspective":
            raise PreflightError(
                f"Panel '{panel.panel_id}' has projection_type='perspective'. Orthographic CAD reconstruction requires parallel projection."
            )

def _check_proportional_consistency(spec: ReconstructionSpec):
    ratios = spec.evidence.proportional_ratios
    if not ratios:
        return
    
    # Map ratios by (primary_axis, reference_axis)
    ratio_map = {}
    for r in ratios:
        p = r.primary_axis.lower()
        ref = r.reference_axis.lower()
        if p == ref:
            continue
        val = float(r.ratio_value)
        if val <= 0:
            raise PreflightError(f"Proportional ratio '{r.ratio_id}' must be positive, got {val}")
        ratio_map[(p, ref)] = val
        if (ref, p) not in ratio_map:
            ratio_map[(ref, p)] = 1.0 / val

    # Check transitive relationships: (a, b) * (b, c) ~ (a, c)
    axes = ["width", "length", "height"]
    for i in range(len(axes)):
        for j in range(len(axes)):
            for k in range(len(axes)):
                if i != j and j != k and i != k:
                    a, b, c = axes[i], axes[j], axes[k]
                    if (a, b) in ratio_map and (b, c) in ratio_map and (a, c) in ratio_map:
                        derived = ratio_map[(a, b)] * ratio_map[(b, c)]
                        declared = ratio_map[(a, c)]
                        err_pct = abs(derived - declared) / declared
                        if err_pct > 0.05:
                            raise PreflightError(
                                f"Transitive proportional ratio inconsistency: ({a}:{b})={ratio_map[(a, b)]:.3f} * "
                                f"({b}:{c})={ratio_map[(b, c)]:.3f} = {derived:.3f}, which disagrees with declared "
                                f"({a}:{c})={declared:.3f} by {err_pct*100.0:.1f}% (> 5% tolerance)."
                            )

def _check_multiview_dimension_consistency(spec: ReconstructionSpec):
    # 1. Check explicit conflicts in evidence ledger
    if spec.evidence.conflicts:
        conflict_descs = [f"{c.conflict_id}: {c.description}" for c in spec.evidence.conflicts]
        raise PreflightError(f"Preflight halted: Unresolved dimension conflicts in evidence ledger: {conflict_descs}")

    # 2. Check dimension observations for the same entity across different panels
    seen_dims = {}
    for obs in spec.evidence.dimensions:
        ent = obs.entity_id.lower().replace("-", "_")
        if ent in ["w", "width", "overall_width"]:
            canonical = "overall_width"
        elif ent in ["l", "length", "overall_length"]:
            canonical = "overall_length"
        elif ent in ["h", "height", "overall_height"]:
            canonical = "overall_height"
        else:
            canonical = ent

        if canonical in seen_dims:
            prev_obs = seen_dims[canonical]
            if prev_obs.panel_id != obs.panel_id and abs(prev_obs.measured_value - obs.measured_value) > 0.5:
                raise PreflightError(
                    f"Multi-view dimension contradiction detected for physical entity '{canonical}': "
                    f"View '{prev_obs.panel_id}' specifies {prev_obs.measured_value} mm while "
                    f"view '{obs.panel_id}' specifies {obs.measured_value} mm. "
                    f"Shared physical axes must be consistent across views."
                )
        else:
            seen_dims[canonical] = obs

    # 3. Check parameters against overall geometry bounds if both specified
    geom = spec.geometry
    if "overall_width" in geom.parameters and abs(geom.parameters["overall_width"].value - geom.overall_width) > 0.5:
        raise PreflightError(
            f"Internal parameter conflict: geometry.overall_width={geom.overall_width} mm contradicts "
            f"parameters['overall_width']={geom.parameters['overall_width'].value} mm."
        )
    if "overall_length" in geom.parameters and abs(geom.parameters["overall_length"].value - geom.overall_length) > 0.5:
        raise PreflightError(
            f"Internal parameter conflict: geometry.overall_length={geom.overall_length} mm contradicts "
            f"parameters['overall_length']={geom.parameters['overall_length'].value} mm."
        )
    if "overall_height" in geom.parameters and abs(geom.parameters["overall_height"].value - geom.overall_height) > 0.5:
        raise PreflightError(
            f"Internal parameter conflict: geometry.overall_height={geom.overall_height} mm contradicts "
            f"parameters['overall_height']={geom.parameters['overall_height'].value} mm."
        )

def _check_units(spec: ReconstructionSpec):
    expected_unit = spec.evidence.coordinate_convention.units
    if expected_unit != "mm":
        raise PreflightError(f"Reconstruction MVP requires units 'mm', got '{expected_unit}'")
    for param_id, param in spec.geometry.parameters.items():
        if param.unit != expected_unit:
            raise PreflightError(f"Parameter {param_id} unit '{param.unit}' mismatches expected '{expected_unit}'")

def _check_unsupported_features(spec: ReconstructionSpec):
    if spec.geometry.unsupported_features:
        raise PreflightError(
            f"Specification declares unsupported features: {spec.geometry.unsupported_features}"
        )
    for feature in spec.geometry.feature_graph:
        if feature.feature_type not in SUPPORTED_FEATURES:
            raise PreflightError(
                f"Feature '{feature.feature_id}' has unsupported type '{feature.feature_type}'. "
                f"Supported types: {sorted(list(SUPPORTED_FEATURES))}"
            )

def _check_overall_dimensions(spec: ReconstructionSpec):
    geom = spec.geometry
    if geom.overall_width <= 0 or geom.overall_length <= 0 or geom.overall_height <= 0:
        raise PreflightError(
            f"Overall dimensions must be positive: width={geom.overall_width}, "
            f"length={geom.overall_length}, height={geom.overall_height}"
        )
    if geom.wall_thickness <= 0:
        raise PreflightError(f"Wall thickness must be positive, got {geom.wall_thickness}")
    if geom.floor_thickness <= 0:
        raise PreflightError(f"Floor thickness must be positive, got {geom.floor_thickness}")
    if geom.wall_thickness * 2 >= geom.overall_width:
        raise PreflightError(
            f"Wall thickness ({geom.wall_thickness}*2={geom.wall_thickness*2}) exceeds or equals width ({geom.overall_width})"
        )
    if geom.wall_thickness * 2 >= geom.overall_length:
        raise PreflightError(
            f"Wall thickness ({geom.wall_thickness}*2={geom.wall_thickness*2}) exceeds or equals length ({geom.overall_length})"
        )
    if geom.floor_thickness >= geom.overall_height:
        raise PreflightError(
            f"Floor thickness ({geom.floor_thickness}) exceeds or equals height ({geom.overall_height})"
        )

def _check_thickness_policy(spec: ReconstructionSpec):
    geom = spec.geometry
    if not geom.thickness_policies:
        raise PreflightError("At least one thickness policy (e.g. 'wall') is required for thin-walled containers.")
    for policy in geom.thickness_policies:
        if policy.min_thickness <= 0:
            raise PreflightError(f"Policy '{policy.region_id}' min_thickness must be > 0")
        if policy.min_thickness > policy.nominal_thickness or policy.nominal_thickness > policy.max_thickness:
            raise PreflightError(
                f"Policy '{policy.region_id}' has inconsistent bounds: "
                f"min={policy.min_thickness}, nom={policy.nominal_thickness}, max={policy.max_thickness}"
            )

def _check_sectional_scaffold(spec: ReconstructionSpec):
    stations = spec.geometry.scaffold.stations
    if not stations:
        return
    if len(stations) < 2:
        raise PreflightError("Sectional scaffold requires at least 2 stations (base and top).")
    
    last_z = -1e9
    for st in stations:
        if st.z_height < last_z:
            raise PreflightError(f"Scaffold stations must have monotonically increasing z_height: {st.station_id}")
        if st.width <= 0 or st.length <= 0:
            raise PreflightError(f"Station '{st.station_id}' dimensions must be > 0: width={st.width}, length={st.length}")
        last_z = st.z_height

def _check_parameter_bounds(spec: ReconstructionSpec):
    for param_id, param in spec.geometry.parameters.items():
        if param.bounds:
            min_val, max_val = param.bounds
            if not (min_val <= param.value <= max_val):
                raise PreflightError(f"Parameter '{param_id}' value {param.value} is out of bounds [{min_val}, {max_val}]")

def _check_acyclic_dependencies(spec: ReconstructionSpec):
    visited = set()
    def visit(node_id, path):
        if node_id in path:
            raise PreflightError(f"Cyclic dependency detected involving feature '{node_id}'")
        if node_id in visited:
            return
        path.add(node_id)
        node = next((n for n in spec.geometry.feature_graph if n.feature_id == node_id), None)
        if node:
            for dep in node.dependencies:
                visit(dep, path)
        path.remove(node_id)
        visited.add(node_id)
        
    for node in spec.geometry.feature_graph:
        visit(node.feature_id, set())
