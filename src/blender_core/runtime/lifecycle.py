"""Evidence-gated lifecycle runtime built on TaskStore."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from .capabilities import CapabilityRegistry
from .contracts import (
    ArtifactManifest,
    Capability,
    Evidence,
    EvidenceProvenance,
    FailureCategory,
    FailureRecord,
    GateResult,
    GateStatus,
    LifecyclePhase,
    TaskState,
    new_id,
    utc_now,
)
from .discovery import discover_capabilities
from .schema import validate_contract
from .security import resolve_in_scope
from .store import TaskStore


class LifecycleError(RuntimeError):
    """Raised when a requested lifecycle operation is not permitted."""


class GateError(LifecycleError):
    """Raised when a gate lacks sufficient evidence or blocks release."""


class RetryError(LifecycleError):
    """Raised for a repeated action or exhausted targeted-repair budget."""


_TRANSITIONS = {
    LifecyclePhase.DEFINE: {LifecyclePhase.DISCOVER, LifecyclePhase.PLAN, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.DISCOVER: {LifecyclePhase.DEFINE, LifecyclePhase.PLAN, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.PLAN: {LifecyclePhase.BUILD, LifecyclePhase.DISCOVER, LifecyclePhase.MEASURE, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.BUILD: {LifecyclePhase.VERIFY, LifecyclePhase.DIAGNOSE, LifecyclePhase.REPAIR, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.VERIFY: {LifecyclePhase.REVIEW, LifecyclePhase.MEASURE, LifecyclePhase.DIAGNOSE, LifecyclePhase.REPAIR, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.MEASURE: {LifecyclePhase.VERIFY, LifecyclePhase.REVIEW, LifecyclePhase.DIAGNOSE, LifecyclePhase.REPAIR, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.DIAGNOSE: {LifecyclePhase.REPAIR, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.REPAIR: {LifecyclePhase.REVERIFY, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.REVERIFY: {LifecyclePhase.REVIEW, LifecyclePhase.DIAGNOSE, LifecyclePhase.REPAIR, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.REVIEW: {LifecyclePhase.SHIP, LifecyclePhase.MEASURE, LifecyclePhase.DIAGNOSE, LifecyclePhase.REPAIR, LifecyclePhase.ESCALATE, LifecyclePhase.BLOCKED},
    LifecyclePhase.ESCALATE: {LifecyclePhase.DISCOVER, LifecyclePhase.PLAN, LifecyclePhase.BLOCKED},
    LifecyclePhase.BLOCKED: {LifecyclePhase.DISCOVER, LifecyclePhase.PLAN, LifecyclePhase.ESCALATE},
    LifecyclePhase.SHIP: set(),
}

_DIRECT_EVIDENCE = {
    EvidenceProvenance.VERIFIED.value,
    EvidenceProvenance.MEASURED.value,
    EvidenceProvenance.OBSERVED.value,
}


def action_fingerprint(
    command: Union[Sequence[str], str],
    parameters: Optional[Dict[str, Any]],
    backend: Optional[str],
    input_hashes: Optional[Iterable[str]],
    failure_category: FailureCategory,
) -> str:
    """Hash the meaningful action inputs used to prevent blind retries."""
    payload = {
        "command": command if isinstance(command, str) else list(command),
        "parameters": parameters or {},
        "backend": backend,
        "input_hashes": sorted(input_hashes or []),
        "failure_category": failure_category.value,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class TaskRuntime:
    """Coordinates the current state projection with append-only task events."""

    def __init__(self, store: TaskStore):
        self.store = store

    @classmethod
    def create(
        cls,
        task_id: str,
        workspace_root: Path,
        artifacts_root: Optional[Path] = None,
        objective: str = "",
        actor: str = "system",
    ) -> "TaskRuntime":
        workspace_root = Path(workspace_root).resolve()
        store = TaskStore(
            task_id,
            workspace_root,
            artifacts_root or workspace_root / "artifacts",
        )
        # Discovery happens before creating state or selecting a backend.
        snapshot = discover_capabilities(workspace_root)
        registry = CapabilityRegistry.discover(workspace_root)
        capabilities = [item.to_dict() for item in registry.classify(snapshot)]
        state = TaskState(task_id=task_id, objective=objective, capabilities=capabilities)
        store.initialize(state, created_by=actor)
        store.write_snapshot(snapshot)
        store.write_legacy_projection(state)
        return cls(store)

    @classmethod
    def open(
        cls,
        task_id: str,
        workspace_root: Path,
        artifacts_root: Optional[Path] = None,
    ) -> "TaskRuntime":
        workspace_root = Path(workspace_root).resolve()
        return cls(TaskStore(task_id, workspace_root, artifacts_root or workspace_root / "artifacts"))

    @property
    def state(self) -> TaskState:
        return self.store.load_state()

    def refresh_capabilities(self, actor: str = "system") -> Dict[str, Any]:
        snapshot = discover_capabilities(self.store.workspace_root)
        registry = CapabilityRegistry.discover(self.store.workspace_root)
        classified = [item.to_dict() for item in registry.classify(snapshot)]

        def mutate(state: TaskState) -> None:
            state.capabilities = classified

        updated, _ = self.store.mutate(
            "capabilities_refreshed", actor, "runtime.discover_capabilities", mutate,
            payload={"snapshot": self.store.workspace_relative_path(self.store.snapshot_path)},
        )
        self.store.write_snapshot(snapshot)
        self.store.write_legacy_projection(updated)
        return snapshot

    def select_capabilities(
        self,
        intent: str,
        lifecycle_role: Optional[str] = None,
        trivial: bool = True,
        actor: str = "system",
    ) -> List[Capability]:
        if not self.store.snapshot_path.exists():
            self.refresh_capabilities(actor=actor)
        with self.store.snapshot_path.open("r", encoding="utf-8") as snapshot_file:
            snapshot = json.load(snapshot_file)
        registry = CapabilityRegistry.discover(self.store.workspace_root)
        selected = registry.select(snapshot, intent, lifecycle_role, trivial)

        def mutate(state: TaskState) -> None:
            state.active_skills = [item.skill_id for item in selected]

        updated, _ = self.store.mutate(
            "capabilities_selected", actor, "runtime.select_capabilities", mutate,
            payload={"intent": intent, "lifecycle_role": lifecycle_role, "selected": [item.skill_id for item in selected]},
        )
        self.store.write_legacy_projection(updated)
        return selected

    def transition(
        self,
        target: LifecyclePhase,
        actor: str,
        command_or_tool: str,
        evidence_ids: Optional[List[str]] = None,
        reason: Optional[str] = None,
    ) -> TaskState:
        current = self.state
        if target == current.current_phase:
            return current
        if target not in _TRANSITIONS[current.current_phase]:
            raise LifecycleError(
                "Transition {0} -> {1} is not allowed".format(
                    current.current_phase.value, target.value
                )
            )
        if target == LifecyclePhase.SHIP:
            blockers = self.ship_blockers(current)
            if blockers:
                raise GateError("Task cannot ship: {0}".format("; ".join(blockers)))

        def mutate(state: TaskState) -> None:
            state.current_phase = target

        updated, _ = self.store.mutate(
            "phase_transition", actor, command_or_tool, mutate,
            evidence_ids=evidence_ids,
            payload={"from": current.current_phase.value, "to": target.value, "reason": reason},
            expected_revision=current.state_revision,
        )
        self.store.write_legacy_projection(updated)
        return updated

    def update_task(
        self,
        actor: str,
        command_or_tool: str,
        objective: Optional[str] = None,
        requirements: Optional[List[Dict[str, Any]]] = None,
        assumptions: Optional[List[Dict[str, Any]]] = None,
        constraints: Optional[List[Dict[str, Any]]] = None,
        selected_backend: Optional[str] = None,
        completion_criteria: Optional[List[Dict[str, Any]]] = None,
    ) -> TaskState:
        invalidate_gates = any(
            value is not None
            for value in (
                objective,
                requirements,
                assumptions,
                constraints,
                selected_backend,
                completion_criteria,
            )
        )

        def mutate(state: TaskState) -> None:
            if objective is not None:
                state.objective = objective
            if requirements is not None:
                state.requirements = requirements
            if assumptions is not None:
                state.assumptions = assumptions
            if constraints is not None:
                state.constraints = constraints
            if selected_backend is not None:
                state.selected_backend = selected_backend
            if completion_criteria is not None:
                state.completion_criteria = completion_criteria
            if invalidate_gates:
                state.gates = []

        updated, _ = self.store.mutate(
            "task_updated",
            actor,
            command_or_tool,
            mutate,
            payload={"verification_invalidated": invalidate_gates},
        )
        self.store.write_legacy_projection(updated)
        return updated

    def write_json_artifact(
        self,
        filename: str,
        data: Dict[str, Any],
        actor: str,
        command_or_tool: str,
        source_artifacts: Optional[List[str]] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> ArtifactManifest:
        path = self.store.next_revision_path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as artifact_file:
            json.dump(data, artifact_file, indent=2, sort_keys=True)
            artifact_file.write("\n")
        return self.register_artifact(
            path, actor, command_or_tool, source_artifacts=source_artifacts, parameters=parameters,
            media_type="application/json",
        )

    def register_artifact(
        self,
        path: Path,
        actor: str,
        command_or_tool: str,
        workspace_scope: str = "task",
        source_artifacts: Optional[List[str]] = None,
        parameters: Optional[Dict[str, Any]] = None,
        tool_versions: Optional[Dict[str, str]] = None,
        qa_results: Optional[Dict[str, Any]] = None,
        slicing_results: Optional[Dict[str, Any]] = None,
        decisions: Optional[List[Dict[str, Any]]] = None,
        media_type: Optional[str] = None,
    ) -> ArtifactManifest:
        current = self.state
        safe_path = resolve_in_scope(self.store.workspace_root, Path(path), must_exist=True)
        manifest = ArtifactManifest.from_file(
            safe_path,
            workspace_scope=workspace_scope,
            state_revision=current.state_revision + 1,
            source_artifacts=list(source_artifacts or []),
            producing_command=command_or_tool,
            parameters=dict(parameters or {}),
            repository_revision=self._repository_revision(),
            tool_versions=dict(tool_versions or {}),
            qa_results=dict(qa_results or {}),
            slicing_results=dict(slicing_results or {}),
            decisions=list(decisions or []),
            media_type=media_type,
        )
        manifest.path = self.store.workspace_relative_path(safe_path)
        self.store.write_manifest(manifest)

        def mutate(state: TaskState) -> None:
            state.artifacts.append(manifest.to_dict())

        updated, _ = self.store.mutate(
            "artifact_registered", actor, command_or_tool, mutate,
            payload={"artifact_id": manifest.artifact_id, "sha256": manifest.sha256, "path": manifest.path},
            expected_revision=current.state_revision,
        )
        self.store.write_legacy_projection(updated)
        return manifest

    def record_evidence(
        self,
        provenance: EvidenceProvenance,
        summary: str,
        actor: str,
        command_or_tool: str,
        artifact_id: Optional[str] = None,
        measurement: Optional[Dict[str, Any]] = None,
        source: Optional[str] = None,
    ) -> Evidence:
        current = self.state
        artifact_sha = None
        if artifact_id:
            matching = [item for item in current.artifacts if item.get("artifact_id") == artifact_id]
            if not matching:
                raise ValueError("Unknown artifact_id: {0}".format(artifact_id))
            artifact_sha = matching[-1].get("sha256")
        evidence = Evidence(
            evidence_id=new_id("evidence"), provenance=provenance, summary=summary,
            artifact_id=artifact_id, artifact_sha256=artifact_sha, measurement=dict(measurement or {}),
            source=source, captured_by=actor,
        )
        validate_contract("evidence", evidence)

        def mutate(state: TaskState) -> None:
            state.evidence.append(evidence.to_dict())
            if evidence.measurement:
                state.measurements.append({"evidence_id": evidence.evidence_id, **evidence.measurement})

        updated, _ = self.store.mutate(
            "evidence_recorded", actor, command_or_tool, mutate,
            evidence_ids=[evidence.evidence_id], payload={"provenance": provenance.value},
            expected_revision=current.state_revision,
        )
        self.store.write_legacy_projection(updated)
        return evidence

    def record_gate(
        self,
        gate: GateResult,
        actor: str,
        command_or_tool: str,
    ) -> GateResult:
        current = self.state
        gate_key = (gate.gate_id, gate.requirement_id)
        required_criteria = {
            (item.get("gate_id"), item.get("requirement_id"))
            for item in current.completion_criteria
            if item.get("required", True)
        }
        if gate_key in required_criteria and not gate.required:
            raise GateError("A required completion criterion cannot be recorded as optional")
        known_evidence = {item.get("evidence_id"): item for item in current.evidence}
        unknown_evidence = [item for item in gate.evidence_ids if item not in known_evidence]
        if unknown_evidence:
            raise GateError("Gate references unknown evidence: {0}".format(", ".join(unknown_evidence)))
        if gate.result == GateStatus.PASS:
            if not gate.evidence_ids:
                raise GateError("A PASS gate requires evidence")
            direct = [
                known_evidence[item].get("provenance")
                for item in gate.evidence_ids
                if known_evidence[item].get("provenance") in _DIRECT_EVIDENCE
            ]
            if not direct:
                raise GateError("A PASS gate requires VERIFIED, MEASURED, or OBSERVED evidence")
        if gate.result == GateStatus.NOT_APPLICABLE and not gate.failure_reason:
            raise GateError("A NOT_APPLICABLE gate requires an applicability reason")
        if gate.result in {GateStatus.FAIL, GateStatus.BLOCKED} and not gate.failure_reason:
            raise GateError("A failing or blocked gate requires a reason")
        gate.verification_context_sha256 = self._verification_context_hash(current)
        validate_contract("gate_result", gate)

        def mutate(state: TaskState) -> None:
            # Materialised state contains the latest result for each requirement,
            # while the event log retains every previous evaluation.
            state.gates = [
                item for item in state.gates
                if not (item.get("gate_id") == gate.gate_id and item.get("requirement_id") == gate.requirement_id)
            ]
            state.gates.append(gate.to_dict())

        updated, _ = self.store.mutate(
            "gate_recorded", actor, command_or_tool, mutate,
            evidence_ids=gate.evidence_ids,
            payload={"gate_id": gate.gate_id, "requirement_id": gate.requirement_id, "result": gate.result.value},
            expected_revision=current.state_revision,
        )
        self.store.write_legacy_projection(updated)
        return gate

    def record_failure(
        self,
        category: FailureCategory,
        message: str,
        command: Union[Sequence[str], str],
        actor: str,
        command_or_tool: str,
        parameters: Optional[Dict[str, Any]] = None,
        input_hashes: Optional[Iterable[str]] = None,
        evidence_ids: Optional[List[str]] = None,
    ) -> FailureRecord:
        current = self.state
        failure = FailureRecord(
            failure_id=new_id("failure"), category=category, message=message,
            action_fingerprint=action_fingerprint(
                command, parameters, current.selected_backend, input_hashes, category
            ),
            phase=current.current_phase, evidence_ids=list(evidence_ids or []),
        )
        validate_contract("failure_record", failure)

        def mutate(state: TaskState) -> None:
            state.failures.append(failure.to_dict())

        updated, _ = self.store.mutate(
            "failure_recorded", actor, command_or_tool, mutate,
            evidence_ids=failure.evidence_ids,
            payload={"failure_id": failure.failure_id, "category": category.value, "action_fingerprint": failure.action_fingerprint},
            expected_revision=current.state_revision,
        )
        self.store.write_legacy_projection(updated)
        return failure

    def begin_repair(
        self,
        failure_category: FailureCategory,
        strategy: str,
        command: Union[Sequence[str], str],
        actor: str,
        command_or_tool: str,
        parameters: Optional[Dict[str, Any]] = None,
        input_hashes: Optional[Iterable[str]] = None,
        max_attempts: int = 3,
    ) -> str:
        """Enter REPAIR only with a changed, bounded strategy."""
        current = self.state
        if current.current_phase not in {LifecyclePhase.BUILD, LifecyclePhase.VERIFY, LifecyclePhase.MEASURE, LifecyclePhase.DIAGNOSE, LifecyclePhase.REVERIFY}:
            raise LifecycleError("Repair cannot start from {0}".format(current.current_phase.value))
        if not strategy or not strategy.strip():
            raise RetryError("A repair requires a concrete new strategy")
        fingerprint = action_fingerprint(
            command, parameters, current.selected_backend, input_hashes, failure_category
        )
        previous = [item for item in current.failures if item.get("category") == failure_category.value]
        if any(item.get("action_fingerprint") == fingerprint for item in previous):
            raise RetryError("Refusing to repeat an identical failed action")
        attempts = [item for item in current.repairs if item.get("failure_category") == failure_category.value]
        if len(attempts) >= max_attempts:
            raise RetryError("Targeted repair budget exhausted for {0}".format(failure_category.value))
        repair_id = new_id("repair")

        def mutate(state: TaskState) -> None:
            state.current_phase = LifecyclePhase.REPAIR
            state.repairs.append({
                "repair_id": repair_id,
                "failure_category": failure_category.value,
                "strategy": strategy,
                "action_fingerprint": fingerprint,
                "attempt": len(attempts) + 1,
                "started_at": utc_now(),
            })

        updated, _ = self.store.mutate(
            "repair_started", actor, command_or_tool, mutate,
            payload={"repair_id": repair_id, "strategy": strategy, "action_fingerprint": fingerprint},
            expected_revision=current.state_revision,
        )
        self.store.write_legacy_projection(updated)
        return repair_id

    def record_recovery_observation(
        self,
        strategy: str,
        preconditions: Dict[str, Any],
        outcome: Dict[str, Any],
        actor: str,
    ) -> None:
        """Persist advisory recovery memory without changing current evidence."""
        self.store.append_recovery_observation({
            "recorded_at": utc_now(), "recorded_by": actor, "strategy": strategy,
            "preconditions": dict(preconditions), "outcome": dict(outcome),
            "advisory_only": True,
            "note": "Does not override task-specific measurements or gate evidence.",
        })

    def ship_blockers(self, state: Optional[TaskState] = None) -> List[str]:
        state = state or self.state
        gates = {(item.get("gate_id"), item.get("requirement_id")): item for item in state.gates}
        blockers: List[str] = []
        if not any(item.get("required", True) for item in state.gates):
            blockers.append("No required verification gates have been recorded")
        for criterion in state.completion_criteria:
            if not criterion.get("required", True):
                continue
            key = (criterion.get("gate_id"), criterion.get("requirement_id"))
            if key not in gates:
                blockers.append("Missing required gate {0}/{1}".format(*key))
            elif not gates[key].get("required", True):
                blockers.append("Required gate {0}/{1} was downgraded to optional".format(*key))
        expected_context = self._verification_context_hash(state)
        manifests = {item.get("artifact_id"): item for item in state.artifacts}
        evidence = {item.get("evidence_id"): item for item in state.evidence}
        for gate in state.gates:
            if not gate.get("required", True):
                continue
            status = gate.get("result")
            label = "{0}/{1}".format(gate.get("gate_id"), gate.get("requirement_id"))
            if gate.get("verification_context_sha256") != expected_context:
                blockers.append("Required gate {0} was evaluated against stale requirements".format(label))
                continue
            if status in {GateStatus.FAIL.value, GateStatus.BLOCKED.value}:
                blockers.append("Required gate {0} is {1}".format(label, status))
                continue
            if status == GateStatus.PASS.value:
                supported = [
                    evidence.get(evidence_id, {}).get("provenance")
                    for evidence_id in gate.get("evidence_ids", [])
                ]
                if not any(item in _DIRECT_EVIDENCE for item in supported):
                    blockers.append("Required PASS gate {0} lacks sufficient direct evidence".format(label))
                for evidence_id in gate.get("evidence_ids", []):
                    item = evidence.get(evidence_id, {})
                    artifact_id = item.get("artifact_id")
                    if not artifact_id:
                        continue
                    manifest = manifests.get(artifact_id)
                    if not manifest:
                        blockers.append(
                            "Required PASS gate {0} references a missing artifact".format(label)
                        )
                        continue
                    expected_sha = manifest.get("sha256")
                    if item.get("artifact_sha256") != expected_sha:
                        blockers.append(
                            "Required PASS gate {0} evidence is for stale artifact bytes".format(label)
                        )
                        continue
                    try:
                        artifact_path = resolve_in_scope(
                            self.store.workspace_root,
                            Path(manifest.get("path", "")),
                            must_exist=True,
                        )
                        actual_sha = self._sha256_file(artifact_path)
                    except (OSError, ValueError):
                        blockers.append(
                            "Required PASS gate {0} artifact is missing or out of scope".format(label)
                        )
                        continue
                    if actual_sha != expected_sha:
                        blockers.append(
                            "Required PASS gate {0} artifact bytes changed after verification".format(label)
                        )
        return blockers

    @staticmethod
    def _verification_context_hash(state: TaskState) -> str:
        payload = {
            "objective": state.objective,
            "requirements": state.requirements,
            "assumptions": state.assumptions,
            "constraints": state.constraints,
            "selected_backend": state.selected_backend,
            "completion_criteria": state.completion_criteria,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    @staticmethod
    def _sha256_file(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as artifact_file:
            for block in iter(lambda: artifact_file.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    def _repository_revision(self) -> Optional[str]:
        try:
            process = subprocess.run(
                ["git", "-C", str(self.store.workspace_root), "rev-parse", "HEAD"],
                capture_output=True, text=True, timeout=5, check=False,
            )
        except OSError:
            return None
        return process.stdout.strip() if process.returncode == 0 else None
