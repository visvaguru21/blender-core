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
    backend_request_to_executor_args,
    build_spec_to_backend_request,
    normalized_part_to_build_spec,
    normalized_part_to_optimizer_spec,
    optimizer_spec_to_normalized_part,
    part_spec_to_normalized_part,
    template_params_to_part_spec,
)

from .discovery import discover_capabilities
from .evaluation import EvaluationSummary, evaluate_runs
from .benchmarks import BenchmarkTask, DEFAULT_BENCHMARKS, run_all_benchmarks, run_benchmark
from .evaluators import (
    DimensionalEvaluator,
    EvaluationOutcome,
    ManufacturingEvaluator,
    TopologyEvaluator,
    evaluate_task_artifact,
)
from .lifecycle import GateError, LifecycleError, RetryError, TaskRuntime, action_fingerprint
from .security import (
    CommandPolicy,
    CommandPolicyError,
    WorkspacePathError,
    default_command_policy,
    resolve_in_scope,
    run_command_in_policy,
)
from .store import StateConflictError, TaskStore

__all__ = [
    "ArtifactManifest", "BenchmarkTask", "Capability", "CapabilityRegistry", "CapabilityStatus", "CommandPolicy",
    "CommandPolicyError", "ConversionReport", "DimensionalEvaluator", "EvaluationOutcome", "Evidence",
    "EvidenceProvenance", "FailureCategory", "FailureRecord", "GateError", "GateResult", "GateStatus",
    "LifecycleError", "LifecyclePhase", "ManufacturingEvaluator", "RetryError", "StateConflictError",
    "TaskEvent", "TaskRuntime", "TaskState", "TaskStore", "TopologyEvaluator", "WorkspacePathError",
    "action_fingerprint", "backend_request_to_artifact_manifest", "backend_request_to_executor_args",
    "build_spec_to_backend_request", "default_command_policy", "discover_capabilities", "DEFAULT_BENCHMARKS",
    "EvaluationSummary", "evaluate_runs", "evaluate_task_artifact", "normalized_part_to_build_spec",
    "normalized_part_to_optimizer_spec", "optimizer_spec_to_normalized_part", "part_spec_to_normalized_part",
    "resolve_in_scope", "run_all_benchmarks", "run_benchmark", "run_command_in_policy",
    "template_params_to_part_spec",
]


