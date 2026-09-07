"""Evidence-bound task runtime public API."""

from .capabilities import CapabilityRegistry
from .contracts import (
    ArtifactManifest,
    Capability,
    CapabilityStatus,
    ConversionReport,
    Evidence,
    EvidenceProvenance,
    FailureCategory,
    FailureRecord,
    GateResult,
    GateStatus,
    LifecyclePhase,
    TaskEvent,
    TaskState,
)
from .conversion import (
    backend_request_to_artifact_manifest,
    build_spec_to_backend_request,
    normalized_part_to_build_spec,
    part_spec_to_normalized_part,
)
from .discovery import discover_capabilities
from .evaluation import EvaluationSummary, evaluate_runs
from .benchmarks import BenchmarkTask, DEFAULT_BENCHMARKS
from .lifecycle import GateError, LifecycleError, RetryError, TaskRuntime, action_fingerprint
from .security import CommandPolicy, CommandPolicyError, WorkspacePathError, resolve_in_scope
from .store import StateConflictError, TaskStore

__all__ = [
    "ArtifactManifest", "BenchmarkTask", "Capability", "CapabilityRegistry", "CapabilityStatus", "CommandPolicy",
    "CommandPolicyError", "ConversionReport", "Evidence", "EvidenceProvenance", "FailureCategory",
    "FailureRecord", "GateError", "GateResult", "GateStatus", "LifecycleError", "LifecyclePhase",
    "RetryError", "StateConflictError", "TaskEvent", "TaskRuntime", "TaskState", "TaskStore",
    "WorkspacePathError", "action_fingerprint", "backend_request_to_artifact_manifest",
    "build_spec_to_backend_request", "discover_capabilities", "DEFAULT_BENCHMARKS", "EvaluationSummary", "evaluate_runs", "normalized_part_to_build_spec",
    "part_spec_to_normalized_part", "resolve_in_scope",
]
