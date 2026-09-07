"""Explicit adapters between the repository's intentionally separate schemas."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict, Tuple

from blender_core.codegen.ir import NormalizedPart, normalize_spec

from .contracts import ArtifactManifest, ConversionReport, new_id


PART_SPEC_SCHEMA = "PartSpec"
NORMALIZED_PART_SCHEMA = "NormalizedPart"
BUILD_SPEC_SCHEMA = "BuildSpec"
BACKEND_REQUEST_SCHEMA = "BackendRequest"


def _report(
    source_schema: str,
    target_schema: str,
    preserved_fields: list,
    dropped_fields: list = None,
    generated_fields: list = None,
    warnings: list = None,
    provenance: Dict[str, Any] = None,
) -> ConversionReport:
    return ConversionReport(
        conversion_id=new_id("conversion"),
        source_schema=source_schema,
        source_revision="1.0",
        target_schema=target_schema,
        target_revision="1.0",
        normalized_units="mm",
        preserved_fields=preserved_fields,
        dropped_fields=dropped_fields or [],
        generated_fields=generated_fields or [],
        validation_errors=[],
        warnings=warnings or [],
        provenance=provenance or {},
    )


def part_spec_to_normalized_part(spec: Dict[str, Any]) -> Tuple[NormalizedPart, ConversionReport]:
    """Adapt codegen PartSpec without expanding NormalizedPart's semantics."""
    part = normalize_spec(spec)
    report = _report(
        PART_SPEC_SCHEMA,
        NORMALIZED_PART_SCHEMA,
        preserved_fields=["id", "backend", "template_id", "dimensions", "features", "clearances", "printer", "notes"],
        generated_fields=["wall_mm", "clearance defaults", "printer defaults"],
        warnings=[
            "NormalizedPart is a code-generation IR, not a replacement for task evidence or manufacturing metadata."
        ],
        provenance={"source_id": spec.get("id"), "adapter": "part_spec_to_normalized_part"},
    )
    return part, report


def normalized_part_to_build_spec(
    part: NormalizedPart,
    task_id: str = None,
    source_artifacts: list = None,
) -> Tuple[Dict[str, Any], ConversionReport]:
    """Create a blueprint BuildSpec projection with declared generated fields."""
    task_id = task_id or part.id
    dimensions = [
        {"name": "length", "value": part.length_mm, "unit": "mm", "confidence": "INFERRED", "source": "NormalizedPart"},
        {"name": "width", "value": part.width_mm, "unit": "mm", "confidence": "INFERRED", "source": "NormalizedPart"},
        {"name": "height", "value": part.height_mm, "unit": "mm", "confidence": "INFERRED", "source": "NormalizedPart"},
        {"name": "wall", "value": part.wall_mm, "unit": "mm", "confidence": "INFERRED", "source": "NormalizedPart"},
    ]
    build_spec = {
        "task_id": task_id,
        "source": {"type": "SPEC", "files": list(source_artifacts or [])},
        "target": "fdm-p1s",
        "pipeline": "parametric",
        "tier": 0,
        "units": "mm",
        "orientation": "z-up",
        "origin": "base-center",
        "dimensions": dimensions,
        "features": [
            {"name": feature.name, "type": feature.type, "params": feature.params, "confidence": "INFERRED"}
            for feature in part.features
        ],
        "assumptions": [],
        "deliverables": [{"format": "STL", "path": "artifacts/{0}/model.stl".format(task_id)}],
        "gates_required": ["G1", "G2", "G3", "G4"],
        "provenance": {"backend": part.backend, "template_id": part.template_id, "notes": part.notes},
    }
    report = _report(
        NORMALIZED_PART_SCHEMA,
        BUILD_SPEC_SCHEMA,
        preserved_fields=["id", "dimensions", "features", "backend", "template_id", "notes"],
        dropped_fields=["printer.bed_mm", "clearances"],
        generated_fields=["target", "pipeline", "tier", "orientation", "origin", "gates_required", "deliverables"],
        warnings=[
            "BuildSpec dimensions are inferred until an evidence source establishes their values.",
            "Clearance and printer settings remain in the source PartSpec; this adapter does not claim they are represented by BuildSpec."
        ],
        provenance={"adapter": "normalized_part_to_build_spec", "source_part": part.id},
    )
    return build_spec, report


def build_spec_to_backend_request(
    build_spec: Dict[str, Any],
    backend: str,
) -> Tuple[Dict[str, Any], ConversionReport]:
    """Turn BuildSpec into an executable backend request without mutating either."""
    dimension_map = {
        item["name"]: item["value"]
        for item in build_spec.get("dimensions", [])
        if isinstance(item, dict) and "name" in item and "value" in item
    }
    request = {
        "schema_version": "1.0",
        "task_id": build_spec["task_id"],
        "backend": backend,
        "units": build_spec.get("units", "mm"),
        "orientation": build_spec.get("orientation"),
        "origin": build_spec.get("origin"),
        "dimensions": dimension_map,
        "features": list(build_spec.get("features", [])),
        "constraints": {"target": build_spec.get("target"), "gates_required": build_spec.get("gates_required", [])},
        "provenance": build_spec.get("provenance", {}),
    }
    report = _report(
        BUILD_SPEC_SCHEMA,
        BACKEND_REQUEST_SCHEMA,
        preserved_fields=["task_id", "units", "orientation", "origin", "dimensions", "features", "provenance"],
        dropped_fields=["assumptions", "deliverables"],
        generated_fields=["backend", "constraints"],
        warnings=["Backend request is execution input only; retain BuildSpec for evidence and approvals."],
        provenance={"adapter": "build_spec_to_backend_request", "target_backend": backend},
    )
    return request, report


def backend_request_to_artifact_manifest(
    request: Dict[str, Any],
    manifest: ArtifactManifest,
) -> Tuple[ArtifactManifest, ConversionReport]:
    """Bind a produced artifact to the exact request that generated it."""
    manifest.parameters = dict(manifest.parameters)
    manifest.parameters.setdefault("backend_request", request)
    report = _report(
        BACKEND_REQUEST_SCHEMA,
        "ArtifactManifest",
        preserved_fields=["backend", "task_id", "dimensions", "features", "provenance"],
        generated_fields=["sha256", "media_type", "state_revision", "tool_versions"],
        warnings=["The artifact manifest records bytes and lineage; it does not certify feature correctness."],
        provenance={"adapter": "backend_request_to_artifact_manifest", "artifact_id": manifest.artifact_id},
    )
    return manifest, report


def optimizer_spec_to_normalized_part(opt_spec: Dict[str, Any]) -> Tuple[NormalizedPart, ConversionReport]:
    """Adapt Optimizer part specification to NormalizedPart code-generation IR."""
    part_id = opt_spec.get("part_id") or opt_spec.get("name") or new_id("part")
    l = float(opt_spec.get("length_mm") or opt_spec.get("length") or 50.0)
    w = float(opt_spec.get("width_mm") or opt_spec.get("width") or 40.0)
    h = float(opt_spec.get("height_mm") or opt_spec.get("height") or 20.0)
    wall = float(opt_spec.get("wall_thickness_mm") or opt_spec.get("wall") or 2.0)
    backend = opt_spec.get("backend", "openscad")

    spec = {
        "id": part_id,
        "backend": backend,
        "dimensions": {"length": l, "width": w, "height": h, "wall": wall},
        "features": list(opt_spec.get("features", [])),
        "notes": f"Converted from Optimizer part spec (material: {opt_spec.get('material', 'PLA')})",
    }
    part, inner_report = part_spec_to_normalized_part(spec)
    report = _report(
        "OptimizerPartSpec",
        NORMALIZED_PART_SCHEMA,
        preserved_fields=["length_mm", "width_mm", "height_mm", "wall_thickness_mm", "features"],
        dropped_fields=["intent", "material", "calibration"],
        generated_fields=["id", "backend", "clearances"],
        warnings=["Material and print intent dropped during conversion to geometry IR."],
        provenance={"adapter": "optimizer_spec_to_normalized_part", "source_id": part_id},
    )
    return part, report


def normalized_part_to_optimizer_spec(
    part: NormalizedPart,
    printer_profile: Optional[str] = None,
    material_profile: Optional[str] = None,
) -> Tuple[Dict[str, Any], ConversionReport]:
    """Adapt NormalizedPart into an Optimizer optimize request dictionary."""
    opt_payload = {
        "printer_profile": printer_profile or "generic_04_nozzle",
        "material_profile": material_profile or "PLA",
        "part": {
            "length_mm": part.length_mm,
            "width_mm": part.width_mm,
            "height_mm": part.height_mm,
            "wall_thickness_mm": part.wall_mm,
            "material": material_profile or "PLA",
            "intent": "functional",
        },
    }
    report = _report(
        NORMALIZED_PART_SCHEMA,
        "OptimizeRequest",
        preserved_fields=["length_mm", "width_mm", "height_mm", "wall_mm"],
        generated_fields=["printer_profile", "material_profile", "intent"],
        warnings=["Intent defaulted to 'functional'; verify with task requirements."],
        provenance={"adapter": "normalized_part_to_optimizer_spec", "source_part": part.id},
    )
    return opt_payload, report


def template_params_to_part_spec(
    template_id: str,
    parameters: Dict[str, Any],
    backend: str = "openscad",
) -> Tuple[Dict[str, Any], ConversionReport]:
    """Adapt ParamaCraft template parameters into a PartSpec specification."""
    l = float(parameters.get("length") or parameters.get("width_x") or parameters.get("x") or 50.0)
    w = float(parameters.get("width") or parameters.get("depth_y") or parameters.get("y") or 40.0)
    h = float(parameters.get("height") or parameters.get("height_z") or parameters.get("z") or 20.0)
    wall = float(parameters.get("wall") or parameters.get("wall_thickness") or 2.0)

    part_spec = {
        "id": f"{template_id}_spec",
        "backend": backend,
        "template_id": template_id,
        "dimensions": {"length": l, "width": w, "height": h, "wall": wall},
        "features": [],
        "notes": f"Constructed from template '{template_id}' parameters",
    }
    report = _report(
        "TemplateParameters",
        PART_SPEC_SCHEMA,
        preserved_fields=list(parameters.keys()),
        generated_fields=["id", "backend", "dimensions", "features"],
        provenance={"adapter": "template_params_to_part_spec", "template_id": template_id},
    )
    return part_spec, report


def backend_request_to_executor_args(request: Dict[str, Any]) -> Tuple[List[str], ConversionReport]:
    """Turn a BackendRequest into audited, allowlist-safe argv arguments."""
    backend = request.get("backend", "openscad").lower()
    task_id = request.get("task_id", "part")
    args = ["cad", "export-stl", task_id, "--backend", backend]
    report = _report(
        BACKEND_REQUEST_SCHEMA,
        "ExecutorArgs",
        preserved_fields=["backend", "task_id"],
        generated_fields=["cli_command"],
        warnings=["Executor args produce an audited CLI invocation only."],
        provenance={"adapter": "backend_request_to_executor_args", "target_backend": backend},
    )
    return args, report

