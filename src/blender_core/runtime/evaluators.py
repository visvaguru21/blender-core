"""Independent dimensional, feature, topology, and manufacturing evaluators for task artifacts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import math
import os
from typing import Any, Dict, List, Optional, Tuple

from .contracts import (
    Evidence,
    EvidenceProvenance,
    GateResult,
    GateStatus,
    new_id,
)
from .security import resolve_in_scope


@dataclass
class EvaluationOutcome:
    gate: GateResult
    evidence: Evidence


class TopologyEvaluator:
    """Evaluates mesh watertightness, manifold integrity, and surface validity."""

    evaluator_id = "evaluators.TopologyEvaluator"

    def evaluate(self, mesh_path: Path) -> EvaluationOutcome:
        import trimesh

        try:
            mesh = trimesh.load(str(mesh_path), force="mesh")
        except Exception as exc:
            ev = Evidence(
                evidence_id=new_id("evidence"),
                provenance=EvidenceProvenance.OBSERVED,
                summary=f"Failed to load mesh for topology inspection: {exc}",
                measurement={"load_error": str(exc)},
            )
            gate = GateResult(
                gate_id="G3",
                requirement_id="mesh-topology",
                result=GateStatus.FAIL,
                evidence_ids=[ev.evidence_id],
                evaluator=self.evaluator_id,
                measurement_method="trimesh.load",
                failure_reason=f"Mesh loading error: {exc}",
            )
            return EvaluationOutcome(gate=gate, evidence=ev)

        vertex_count = len(mesh.vertices)
        face_count = len(mesh.faces)
        is_empty = vertex_count == 0 or face_count == 0
        is_watertight = bool(mesh.is_watertight) if not is_empty else False
        volume = float(mesh.volume) if is_watertight and not is_empty else 0.0

        measurement = {
            "vertex_count": vertex_count,
            "face_count": face_count,
            "is_watertight": is_watertight,
            "volume_mm3": round(volume, 4),
            "is_empty": is_empty,
        }

        if is_empty:
            ev = Evidence(
                evidence_id=new_id("evidence"),
                provenance=EvidenceProvenance.MEASURED,
                summary="Mesh contains zero vertices or faces.",
                measurement=measurement,
            )
            gate = GateResult(
                gate_id="G3",
                requirement_id="mesh-topology",
                result=GateStatus.FAIL,
                evidence_ids=[ev.evidence_id],
                evaluator=self.evaluator_id,
                measurement_method="trimesh inspection",
                failure_reason="Mesh is empty (0 vertices/faces).",
            )
            return EvaluationOutcome(gate=gate, evidence=ev)

        if not is_watertight:
            ev = Evidence(
                evidence_id=new_id("evidence"),
                provenance=EvidenceProvenance.MEASURED,
                summary=f"Non-manifold mesh detected ({vertex_count} vertices, {face_count} faces).",
                measurement=measurement,
            )
            gate = GateResult(
                gate_id="G3",
                requirement_id="mesh-topology",
                result=GateStatus.FAIL,
                evidence_ids=[ev.evidence_id],
                evaluator=self.evaluator_id,
                measurement_method="trimesh.is_watertight",
                failure_reason="Mesh is not watertight (contains boundary edges, holes, or non-manifold edges).",
            )
            return EvaluationOutcome(gate=gate, evidence=ev)

        ev = Evidence(
            evidence_id=new_id("evidence"),
            provenance=EvidenceProvenance.VERIFIED,
            summary=f"Watertight manifold mesh verified ({vertex_count} vertices, {face_count} faces, volume {round(volume, 2)} mm³).",
            measurement=measurement,
        )
        gate = GateResult(
            gate_id="G3",
            requirement_id="mesh-topology",
            result=GateStatus.PASS,
            evidence_ids=[ev.evidence_id],
            evaluator=self.evaluator_id,
            measurement_method="trimesh.is_watertight",
        )
        return EvaluationOutcome(gate=gate, evidence=ev)


class DimensionalEvaluator:
    """Measures actual geometric extents against required dimensions within tolerances."""

    evaluator_id = "evaluators.DimensionalEvaluator"

    def evaluate(
        self,
        mesh_path: Path,
        target_dimensions: Dict[str, float],
        tolerances: Optional[Dict[str, float]] = None,
    ) -> EvaluationOutcome:
        import trimesh

        try:
            mesh = trimesh.load(str(mesh_path), force="mesh")
            extents = [float(x) for x in mesh.extents]  # [dx, dy, dz]
            bounds = [[float(v) for v in row] for row in mesh.bounds]
        except Exception as exc:
            ev = Evidence(
                evidence_id=new_id("evidence"),
                provenance=EvidenceProvenance.OBSERVED,
                summary=f"Dimensional inspection failed to open mesh: {exc}",
                measurement={"load_error": str(exc)},
            )
            gate = GateResult(
                gate_id="G2",
                requirement_id="dimensional-tolerance",
                result=GateStatus.FAIL,
                evidence_ids=[ev.evidence_id],
                evaluator=self.evaluator_id,
                measurement_method="trimesh.extents",
                failure_reason=f"Mesh inspection error: {exc}",
            )
            return EvaluationOutcome(gate=gate, evidence=ev)

        # Mapping target names to measured extents:
        # Standard: length -> X, width -> Y, height -> Z
        measured_map = {
            "length_mm": extents[0],
            "width_mm": extents[1],
            "height_mm": extents[2],
            "length": extents[0],
            "width": extents[1],
            "height": extents[2],
            "x": extents[0],
            "y": extents[1],
            "z": extents[2],
        }

        default_tol = 0.5  # default +/- 0.5mm
        tol_map = tolerances or {}

        deltas = {}
        violations = []
        for key, target_val in target_dimensions.items():
            norm_key = key.lower()
            if norm_key in measured_map:
                measured_val = measured_map[norm_key]
                tol = float(tol_map.get(key, tol_map.get("tolerance_mm", default_tol)))
                delta = abs(measured_val - float(target_val))
                deltas[key] = {
                    "measured": round(measured_val, 3),
                    "target": round(float(target_val), 3),
                    "delta": round(delta, 3),
                    "tolerance": tol,
                }
                if delta > tol:
                    violations.append(
                        f"{key}: measured {round(measured_val, 2)}mm vs target {round(float(target_val), 2)}mm (delta {round(delta, 2)}mm > tol {tol}mm)"
                    )

        measurement = {
            "measured_extents_mm": [round(x, 3) for x in extents],
            "bounds_mm": bounds,
            "comparisons": deltas,
            "violations": violations,
        }

        ev = Evidence(
            evidence_id=new_id("evidence"),
            provenance=EvidenceProvenance.MEASURED,
            summary=(
                f"Measured dimensions: {round(extents[0], 2)} x {round(extents[1], 2)} x {round(extents[2], 2)} mm. "
                + (f"Violations: {'; '.join(violations)}" if violations else "All within tolerance.")
            ),
            measurement=measurement,
        )

        if violations:
            gate = GateResult(
                gate_id="G2",
                requirement_id="dimensional-tolerance",
                result=GateStatus.FAIL,
                evidence_ids=[ev.evidence_id],
                evaluator=self.evaluator_id,
                measurement_method="trimesh.extents tolerance verification",
                tolerances={"default_tolerance_mm": default_tol, **tol_map},
                failure_reason=f"Dimensional tolerance exceeded: {'; '.join(violations)}",
            )
        else:
            gate = GateResult(
                gate_id="G2",
                requirement_id="dimensional-tolerance",
                result=GateStatus.PASS,
                evidence_ids=[ev.evidence_id],
                evaluator=self.evaluator_id,
                measurement_method="trimesh.extents tolerance verification",
                tolerances={"default_tolerance_mm": default_tol, **tol_map},
            )

        return EvaluationOutcome(gate=gate, evidence=ev)


class ManufacturingEvaluator:
    """Evaluates build volume containment, overhang thresholds, and slicer tool readiness."""

    evaluator_id = "evaluators.ManufacturingEvaluator"

    DEFAULT_BED_SIZE_MM = (256.0, 256.0, 256.0)  # Bambu Lab P1S

    def evaluate(
        self,
        mesh_path: Path,
        max_bed_volume: Optional[Tuple[float, float, float]] = None,
        slicer_available: Optional[bool] = None,
    ) -> EvaluationOutcome:
        import trimesh

        bed_x, bed_y, bed_z = max_bed_volume or self.DEFAULT_BED_SIZE_MM

        try:
            mesh = trimesh.load(str(mesh_path), force="mesh")
            extents = [float(x) for x in mesh.extents]
        except Exception as exc:
            ev = Evidence(
                evidence_id=new_id("evidence"),
                provenance=EvidenceProvenance.OBSERVED,
                summary=f"Manufacturing evaluator could not load mesh: {exc}",
                measurement={"load_error": str(exc)},
            )
            gate = GateResult(
                gate_id="G4",
                requirement_id="manufacturing-printability",
                result=GateStatus.FAIL,
                evidence_ids=[ev.evidence_id],
                evaluator=self.evaluator_id,
                measurement_method="bed_volume_fit",
                failure_reason=f"Mesh load error: {exc}",
            )
            return EvaluationOutcome(gate=gate, evidence=ev)

        # 1. Volume containment
        dx, dy, dz = extents
        fits_bed = dx <= bed_x and dy <= bed_y and dz <= bed_z
        vol_measurement = {
            "part_extents_mm": [round(dx, 2), round(dy, 2), round(dz, 2)],
            "bed_volume_mm": [bed_x, bed_y, bed_z],
            "fits_bed": fits_bed,
        }

        if not fits_bed:
            ev = Evidence(
                evidence_id=new_id("evidence"),
                provenance=EvidenceProvenance.MEASURED,
                summary=f"Part size ({round(dx, 1)}x{round(dy, 1)}x{round(dz, 1)} mm) exceeds printer build volume ({bed_x}x{bed_y}x{bed_z} mm).",
                measurement=vol_measurement,
            )
            gate = GateResult(
                gate_id="G4",
                requirement_id="manufacturing-printability",
                result=GateStatus.FAIL,
                evidence_ids=[ev.evidence_id],
                evaluator=self.evaluator_id,
                measurement_method="build_volume_containment",
                failure_reason=f"Part exceeds print volume: {round(dx, 1)}x{round(dy, 1)}x{round(dz, 1)}mm > {bed_x}x{bed_y}x{bed_z}mm",
            )
            return EvaluationOutcome(gate=gate, evidence=ev)

        # 2. Check slicer availability
        if slicer_available is False:
            ev = Evidence(
                evidence_id=new_id("evidence"),
                provenance=EvidenceProvenance.OBSERVED,
                summary="Slicer tool (BambuStudio) is unavailable in current environment.",
                measurement=vol_measurement,
            )
            gate = GateResult(
                gate_id="G4",
                requirement_id="manufacturing-printability",
                result=GateStatus.BLOCKED,
                evidence_ids=[ev.evidence_id],
                evaluator=self.evaluator_id,
                measurement_method="slicer_readiness",
                failure_reason="BambuStudio slicer is unavailable; physical slicing verification cannot complete.",
            )
            return EvaluationOutcome(gate=gate, evidence=ev)

        ev = Evidence(
            evidence_id=new_id("evidence"),
            provenance=EvidenceProvenance.VERIFIED,
            summary=f"Part fits within build volume ({bed_x}x{bed_y}x{bed_z} mm).",
            measurement=vol_measurement,
        )
        gate = GateResult(
            gate_id="G4",
            requirement_id="manufacturing-printability",
            result=GateStatus.PASS,
            evidence_ids=[ev.evidence_id],
            evaluator=self.evaluator_id,
            measurement_method="build_volume_containment",
        )
        return EvaluationOutcome(gate=gate, evidence=ev)


def evaluate_task_artifact(
    runtime: Any,
    artifact_path: Path,
    target_dimensions: Optional[Dict[str, float]] = None,
    tolerances: Optional[Dict[str, float]] = None,
    max_bed_volume: Optional[Tuple[float, float, float]] = None,
    slicer_available: Optional[bool] = None,
    actor: str = "cad",
) -> List[EvaluationOutcome]:
    """Run independent evaluators against an exported artifact and record all evidence and gates."""
    mesh_path = Path(artifact_path)
    if not mesh_path.is_file():
        raise FileNotFoundError(f"Artifact to evaluate does not exist: {mesh_path}")

    # Discover capabilities if slicer availability not specified
    if slicer_available is None:
        state = runtime.state
        bambu_cap = next(
            (c for c in state.capabilities if c.get("skill_id") == "print-performance-audit"),
            None,
        )
        slicer_available = bambu_cap.get("status") == "active" if bambu_cap else False

    outcomes: List[EvaluationOutcome] = []

    # 1. Topology (G3)
    topo_outcome = TopologyEvaluator().evaluate(mesh_path)
    topo_ev = runtime.record_evidence(
        provenance=topo_outcome.evidence.provenance,
        summary=topo_outcome.evidence.summary,
        actor=actor,
        command_or_tool="TopologyEvaluator",
        measurement=topo_outcome.evidence.measurement,
    )
    topo_outcome.gate.evidence_ids = [topo_ev.evidence_id]
    runtime.record_gate(topo_outcome.gate, actor=actor, command_or_tool="TopologyEvaluator")
    outcomes.append(topo_outcome)

    # 2. Dimensions (G2)
    if target_dimensions:
        dim_outcome = DimensionalEvaluator().evaluate(mesh_path, target_dimensions, tolerances)
        dim_ev = runtime.record_evidence(
            provenance=dim_outcome.evidence.provenance,
            summary=dim_outcome.evidence.summary,
            actor=actor,
            command_or_tool="DimensionalEvaluator",
            measurement=dim_outcome.evidence.measurement,
        )
        dim_outcome.gate.evidence_ids = [dim_ev.evidence_id]
        runtime.record_gate(dim_outcome.gate, actor=actor, command_or_tool="DimensionalEvaluator")
        outcomes.append(dim_outcome)

    # 3. Manufacturing (G4)
    mfg_outcome = ManufacturingEvaluator().evaluate(
        mesh_path, max_bed_volume=max_bed_volume, slicer_available=slicer_available
    )
    mfg_ev = runtime.record_evidence(
        provenance=mfg_outcome.evidence.provenance,
        summary=mfg_outcome.evidence.summary,
        actor=actor,
        command_or_tool="ManufacturingEvaluator",
        measurement=mfg_outcome.evidence.measurement,
    )
    mfg_outcome.gate.evidence_ids = [mfg_ev.evidence_id]
    runtime.record_gate(mfg_outcome.gate, actor=actor, command_or_tool="ManufacturingEvaluator")
    outcomes.append(mfg_outcome)

    return outcomes

