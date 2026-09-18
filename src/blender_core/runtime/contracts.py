"""Versioned, evidence-bound contracts for the CAD task runtime.

These records deliberately keep *what was observed* separate from *whether a
requirement passed*.  The module has no CAD-backend dependency so it can be
used to describe unavailable tools and failed builds just as faithfully as a
successful one.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from datetime import datetime, timezone
from enum import Enum
import hashlib
import mimetypes
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid


SCHEMA_VERSION = "1.0"


def utc_now() -> str:
    """Return an unambiguous UTC timestamp suitable for persisted records."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return "{0}-{1}".format(prefix, uuid.uuid4().hex)


class EvidenceProvenance(str, Enum):
    """How trustworthy or direct a piece of evidence is.

    This is intentionally not a gate outcome.  For example, a measured value
    may cause a gate to fail, while an inferred value can still be useful
    context without being enough evidence to ship a part.
    """

    VERIFIED = "VERIFIED"
    MEASURED = "MEASURED"
    OBSERVED = "OBSERVED"
    INFERRED = "INFERRED"
    ASSUMED = "ASSUMED"
    UNKNOWN = "UNKNOWN"


class GateStatus(str, Enum):
    """The outcome of a requirement-specific verification gate."""

    PASS = "PASS"
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class LifecyclePhase(str, Enum):
    DEFINE = "DEFINE"
    PLAN = "PLAN"
    BUILD = "BUILD"
    VERIFY = "VERIFY"
    REVIEW = "REVIEW"
    SHIP = "SHIP"
    DISCOVER = "DISCOVER"
    MEASURE = "MEASURE"
    DIAGNOSE = "DIAGNOSE"
    REPAIR = "REPAIR"
    REVERIFY = "REVERIFY"
    ESCALATE = "ESCALATE"
    BLOCKED = "BLOCKED"


class CapabilityStatus(str, Enum):
    ACTIVE = "active"
    EXPERIMENTAL = "experimental"
    REFERENCE_ONLY = "reference-only"
    UNAVAILABLE = "unavailable"


class FailureCategory(str, Enum):
    SPECIFICATION = "SPECIFICATION"
    CAD_BACKEND = "CAD_BACKEND"
    BLENDER = "BLENDER"
    MESH = "MESH"
    DIMENSION = "DIMENSION"
    SLICER = "SLICER"
    ENVIRONMENT = "ENVIRONMENT"
    DEPENDENCY = "DEPENDENCY"
    SECURITY = "SECURITY"
    REASONING = "REASONING"


def _plain(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return _plain(asdict(value))
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


class ContractRecord:
    """Shared serialisation helper for persisted runtime contracts."""

    schema_version: str

    def to_dict(self) -> Dict[str, Any]:
        return _plain(self)


@dataclass
class Evidence(ContractRecord):
    evidence_id: str
    provenance: EvidenceProvenance
    summary: str
    artifact_id: Optional[str] = None
    artifact_sha256: Optional[str] = None
    measurement: Dict[str, Any] = field(default_factory=dict)
    source: Optional[str] = None
    captured_by: str = "system"
    captured_at: str = field(default_factory=utc_now)
    schema_version: str = SCHEMA_VERSION

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Evidence":
        data = dict(data)
        data["provenance"] = EvidenceProvenance(data["provenance"])
        return cls(**data)


@dataclass
class ArtifactManifest(ContractRecord):
    artifact_id: str
    path: str
    workspace_scope: str
    sha256: str
    media_type: str
    source_artifacts: List[str] = field(default_factory=list)
    producing_command: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    repository_revision: Optional[str] = None
    tool_versions: Dict[str, str] = field(default_factory=dict)
    qa_results: Dict[str, Any] = field(default_factory=dict)
    slicing_results: Dict[str, Any] = field(default_factory=dict)
    decisions: List[Dict[str, Any]] = field(default_factory=list)
    release_status: str = "UNRELEASED"
    state_revision: int = 0
    created_at: str = field(default_factory=utc_now)
    schema_version: str = SCHEMA_VERSION

    @classmethod
    def from_file(
        cls,
        path: Path,
        workspace_scope: str,
        state_revision: int,
        **kwargs: Any
    ) -> "ArtifactManifest":
        """Create a manifest using bytes read from the actual artifact.

        The caller is responsible for checking that ``path`` is in the allowed
        workspace before this method is used.
        """
        if not path.is_file():
            raise ValueError("Artifact must be an existing file: {0}".format(path))
        digest = hashlib.sha256()
        with path.open("rb") as artifact:
            for block in iter(lambda: artifact.read(1024 * 1024), b""):
                digest.update(block)
        media_type = kwargs.pop("media_type", None) or mimetypes.guess_type(str(path))[0]
        return cls(
            artifact_id=kwargs.pop("artifact_id", new_id("artifact")),
            path=str(path),
            workspace_scope=workspace_scope,
            sha256=digest.hexdigest(),
            media_type=media_type or "application/octet-stream",
            state_revision=state_revision,
            **kwargs
        )

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ArtifactManifest":
        return cls(**dict(data))


@dataclass
class GateResult(ContractRecord):
    gate_id: str
    requirement_id: str
    result: GateStatus
    evidence_ids: List[str]
    evaluator: str
    measurement_method: str
    tolerances: Dict[str, Any] = field(default_factory=dict)
    failure_reason: Optional[str] = None
    required: bool = True
    verification_context_sha256: Optional[str] = None
    evaluated_at: str = field(default_factory=utc_now)
    schema_version: str = SCHEMA_VERSION

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GateResult":
        data = dict(data)
        data["result"] = GateStatus(data["result"])
        return cls(**data)


@dataclass
class FailureRecord(ContractRecord):
    failure_id: str
    category: FailureCategory
    message: str
    action_fingerprint: str
    phase: LifecyclePhase
    evidence_ids: List[str] = field(default_factory=list)
    retry_strategy: Optional[str] = None
    occurred_at: str = field(default_factory=utc_now)
    schema_version: str = SCHEMA_VERSION

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FailureRecord":
        data = dict(data)
        data["category"] = FailureCategory(data["category"])
        data["phase"] = LifecyclePhase(data["phase"])
        return cls(**data)


@dataclass
class ConversionReport(ContractRecord):
    conversion_id: str
    source_schema: str
    source_revision: str
    target_schema: str
    target_revision: str
    normalized_units: Optional[str]
    preserved_fields: List[str] = field(default_factory=list)
    dropped_fields: List[str] = field(default_factory=list)
    generated_fields: List[str] = field(default_factory=list)
    validation_errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    provenance: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now)
    schema_version: str = SCHEMA_VERSION

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversionReport":
        return cls(**dict(data))


@dataclass
class Capability(ContractRecord):
    skill_id: str
    lifecycle_roles: List[str]
    intents: List[str]
    geometry_types: List[str]
    manufacturing_methods: List[str]
    required_tools: List[str]
    required_services: List[str]
    input_artifacts: List[str]
    output_artifacts: List[str]
    risk_level: str
    estimated_cost: str
    expected_latency: str
    failure_categories: List[str]
    recovery_strategies: List[str]
    status: CapabilityStatus = CapabilityStatus.ACTIVE
    status_reason: Optional[str] = None
    schema_version: str = SCHEMA_VERSION

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Capability":
        data = dict(data)
        data["status"] = CapabilityStatus(data.get("status", CapabilityStatus.ACTIVE.value))
        return cls(**data)


@dataclass
class TaskEvent(ContractRecord):
    event_id: str
    event_type: str
    actor: str
    command_or_tool: str
    timestamp: str
    input_revision: int
    output_revision: int
    evidence_ids: List[str] = field(default_factory=list)
    payload: Dict[str, Any] = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    @classmethod
    def new(
        cls,
        event_type: str,
        actor: str,
        command_or_tool: str,
        input_revision: int,
        output_revision: int,
        evidence_ids: Optional[List[str]] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> "TaskEvent":
        return cls(
            event_id=new_id("event"),
            event_type=event_type,
            actor=actor,
            command_or_tool=command_or_tool,
            timestamp=utc_now(),
            input_revision=input_revision,
            output_revision=output_revision,
            evidence_ids=list(evidence_ids or []),
            payload=dict(payload or {}),
        )

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TaskEvent":
        return cls(**dict(data))


@dataclass
class TaskState(ContractRecord):
    task_id: str
    objective: str = ""
    requirements: List[Dict[str, Any]] = field(default_factory=list)
    assumptions: List[Dict[str, Any]] = field(default_factory=list)
    constraints: List[Dict[str, Any]] = field(default_factory=list)
    selected_backend: Optional[str] = None
    active_skills: List[str] = field(default_factory=list)
    artifacts: List[Dict[str, Any]] = field(default_factory=list)
    measurements: List[Dict[str, Any]] = field(default_factory=list)
    gates: List[Dict[str, Any]] = field(default_factory=list)
    failures: List[Dict[str, Any]] = field(default_factory=list)
    repairs: List[Dict[str, Any]] = field(default_factory=list)
    risk: Dict[str, Any] = field(default_factory=dict)
    completion_criteria: List[Dict[str, Any]] = field(default_factory=list)
    current_phase: LifecyclePhase = LifecyclePhase.DEFINE
    state_revision: int = 0
    evidence: List[Dict[str, Any]] = field(default_factory=list)
    capabilities: List[Dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    schema_version: str = SCHEMA_VERSION

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TaskState":
        data = dict(data)
        data["current_phase"] = LifecyclePhase(data["current_phase"])
        return cls(**data)
