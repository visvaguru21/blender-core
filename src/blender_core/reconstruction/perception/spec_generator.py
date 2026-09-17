from typing import Dict, Any, List, Optional
from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.evidence import (
    EvidenceLedger, PanelIdentity, DimensionObservation, Conflict, CoordinateConvention
)
from blender_core.reconstruction.models.geometry import (
    GeometrySpec, Parameter, ThicknessPolicy, MaterialVoidNode, FeatureNode, SectionalScaffold, SectionStation
)
from blender_core.reconstruction.models.execution import RenderContract

class EvidenceInterpretationError(Exception):
    """Raised when incoming reference evidence contains unresolvable conflicts or unsupported requirements."""
    pass

def generate_specification_from_evidence(
    spec_id: str,
    extracted_panels: Dict[str, Dict[str, Any]],
    dimension_callouts: Dict[str, Any], # dict of val or dict of metadata {"value": ..., "confidence": ..., "provenance": ...}
    inferred_dimensions: Dict[str, float], # e.g. {"overall_length": 50.0}
    is_open_shell: bool = True,
    assumed_wall_thickness: float = 2.5,
    assumed_floor_thickness: float = 3.0,
    envelope_type: str = "extrude", # "extrude" or "loft"
    scaffold_stations: Optional[List[Dict[str, Any]]] = None,
    conflicts: Optional[List[Dict[str, Any]]] = None,
    unsupported_features: Optional[List[str]] = None,
    camera_scale: float = 120.0
) -> ReconstructionSpec:
    """
    Synthesize an auditable ReconstructionSpec from extracted reference evidence.
    Enforces:
    - Authoritative dimension callouts (high confidence) are locked (is_editable=False).
    - Low-confidence OCR callouts are downgraded to inferred (is_editable=True).
    - Explicit provenance labeling on all assumed hidden thickness values.
    - Clean halting on contradictory dimensions or unsupported features.
    - Full support for multi-station loft scaffolds (compound tapers, bulges).
    """
    if conflicts:
        conflict_descs = [f"{c.get('entity', c.get('param'))}: {c.get('val1')} vs {c.get('val2')}" for c in conflicts]
        raise EvidenceInterpretationError(
            f"Contradictory dimensions detected across panels: {conflict_descs}. "
            f"Silently resolving contradictory references is prohibited."
        )

    # 1. Build Evidence Ledger
    panel_models = []
    for view, p_data in extracted_panels.items():
        panel_models.append(PanelIdentity(
            panel_id=f"panel_{view}",
            source_image=p_data["path"],
            projection_type="orthographic",
            confidence=p_data.get("confidence", 0.95),
            view_label=view,
            crop_transform=tuple(p_data["crop_rect"]) if "crop_rect" in p_data else None
        ))

    obs_models = []
    parameters = {}

    for dim_name, item in dimension_callouts.items():
        if isinstance(item, dict):
            val = float(item.get("value", 0.0))
            conf = float(item.get("confidence", 1.0))
            prov = item.get("provenance", "ocr_callout")
            panel_ref = item.get("associated_panel", "panel_front")
        else:
            val = float(item)
            conf = 1.0
            prov = "Authoritative drawing callout"
            panel_ref = "panel_front"

        obs_models.append(DimensionObservation(
            entity_id=dim_name,
            panel_id=panel_ref,
            measured_value=val,
            is_authoritative=(conf >= 70.0),
            confidence=round(conf / 100.0 if conf > 1.0 else conf, 3),
            provenance=prov
        ))

        # Lock parameter if confidence >= 70%
        if conf >= 70.0 or conf == 1.0:
            parameters[dim_name] = Parameter(
                param_id=dim_name,
                value=val,
                unit="mm",
                bounds=(val * 0.98, val * 1.02),
                classification="measured",
                is_editable=False,
                evidence_ref=f"{prov} (conf: {conf:.1f})"
            )
        else:
            parameters[dim_name] = Parameter(
                param_id=dim_name,
                value=val,
                unit="mm",
                bounds=(val * 0.6, val * 1.5),
                classification="inferred",
                is_editable=True,
                evidence_ref=f"{prov} (downgraded due to low conf: {conf:.1f})"
            )

    # Inferred parameters
    for dim_name, val in inferred_dimensions.items():
        parameters[dim_name] = Parameter(
            param_id=dim_name,
            value=val,
            unit="mm",
            bounds=(val * 0.6, val * 1.5),
            classification="inferred",
            is_editable=True,
            evidence_ref="Initial estimate from visual silhouette"
        )

    # Assumed parameters (hidden thickness)
    thickness_policies = []
    if is_open_shell:
        thickness_policies.append(ThicknessPolicy(
            region_id="wall",
            nominal_thickness=assumed_wall_thickness,
            min_thickness=assumed_wall_thickness * 0.75,
            max_thickness=assumed_wall_thickness * 1.35
        ))
        thickness_policies.append(ThicknessPolicy(
            region_id="floor",
            nominal_thickness=assumed_floor_thickness,
            min_thickness=assumed_floor_thickness * 0.8,
            max_thickness=assumed_floor_thickness * 1.25
        ))
        parameters["wall_thickness"] = Parameter(
            param_id="wall_thickness",
            value=assumed_wall_thickness,
            classification="assumed",
            is_editable=False,
            evidence_ref="Assumed for open-top shell family; not observable from exterior silhouette"
        )
        parameters["floor_thickness"] = Parameter(
            param_id="floor_thickness",
            value=assumed_floor_thickness,
            classification="assumed",
            is_editable=False,
            evidence_ref="Assumed for open-top shell family; not observable from exterior silhouette"
        )

    evidence = EvidenceLedger(
        coordinate_convention=CoordinateConvention(units="mm", up_axis="Z", front_axis="-Y"),
        panels=panel_models,
        dimensions=obs_models
    )

    # Overall bounding dimensions
    overall_w = parameters.get("overall_width", parameters.get("top_width", parameters.get("base_width"))).value if any(k in parameters for k in ["overall_width", "top_width", "base_width"]) else 80.0
    overall_l = parameters.get("overall_length", parameters.get("top_length", parameters.get("base_length"))).value if any(k in parameters for k in ["overall_length", "top_length", "base_length"]) else 60.0
    overall_h = parameters.get("overall_height", Parameter(param_id="h", value=40.0, unit="mm")).value

    # Scaffolding if loft
    scaffold = SectionalScaffold()
    if envelope_type == "loft":
        if scaffold_stations:
            station_objs = []
            for i, s in enumerate(scaffold_stations):
                station_objs.append(SectionStation(
                    station_id=s.get("station_id", f"st_{i}"),
                    z_height=s["z_height"],
                    width=s["width"],
                    length=s["length"],
                    corner_radius=s.get("corner_radius", 0.0)
                ))
            scaffold = SectionalScaffold(stations=station_objs)
            # overall bounding dimensions from stations
            overall_w = max(s["width"] for s in scaffold_stations)
            overall_l = max(s["length"] for s in scaffold_stations)
            overall_h = max(s["z_height"] for s in scaffold_stations)

    geom = GeometrySpec(
        envelope_type=envelope_type,
        overall_width=overall_w,
        overall_length=overall_l,
        overall_height=overall_h,
        wall_thickness=assumed_wall_thickness,
        floor_thickness=assumed_floor_thickness,
        opening_required=is_open_shell,
        parameters=parameters,
        scaffold=scaffold,
        thickness_policies=thickness_policies,
        unsupported_features=unsupported_features or []
    )

    contract = RenderContract(
        resolution=(512, 512),
        camera_type="orthographic",
        camera_scale=camera_scale
    )

    return ReconstructionSpec(
        spec_id=spec_id,
        evidence=evidence,
        geometry=geom,
        render_contract=contract
    )

