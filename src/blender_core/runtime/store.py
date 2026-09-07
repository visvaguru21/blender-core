"""Atomic task-state storage, append-only events, and revisioned artifacts."""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from .contracts import ArtifactManifest, TaskEvent, TaskState, utc_now
from .schema import validate_contract
from .security import WorkspacePathError, relative_in_scope, resolve_in_scope


_TASK_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class StateConflictError(RuntimeError):
    """Raised if a caller attempts to persist an unexpected state revision."""


class TaskStore:
    """Owns the persisted source of truth for one task.

    ``state.json`` is the materialised authoritative state.  ``events.jsonl``
    is append-only history.  ``job.json`` may be emitted as a legacy projection,
    but it is never read to make release or transition decisions.
    """

    def __init__(self, task_id: str, workspace_root: Path, artifacts_root: Path):
        if not _TASK_ID_PATTERN.fullmatch(task_id or ""):
            raise ValueError("task_id must contain only letters, digits, '.', '_' or '-'")
        self.task_id = task_id
        self.workspace_root = Path(workspace_root).resolve()
        self.artifacts_root = resolve_in_scope(self.workspace_root, Path(artifacts_root))
        self.task_dir = resolve_in_scope(self.artifacts_root, Path(task_id))
        self.state_path = self.task_dir / "state.json"
        self.events_path = self.task_dir / "events.jsonl"
        self.manifests_dir = self.task_dir / "manifests"
        self.revisions_dir = self.task_dir / "revisions"
        self.snapshot_path = self.task_dir / "capability_snapshot.json"
        self.recovery_memory_path = self.task_dir / "recovery_memory.json"

    def exists(self) -> bool:
        return self.state_path.is_file()

    def initialize(self, state: TaskState, created_by: str = "system") -> None:
        if self.exists():
            raise FileExistsError("Task already exists: {0}".format(self.task_id))
        if state.task_id != self.task_id:
            raise ValueError("State task_id does not match store task_id")
        if state.state_revision != 0:
            raise ValueError("A newly created task must start at revision 0")
        self.task_dir.mkdir(parents=True, exist_ok=False)
        self.manifests_dir.mkdir()
        self.revisions_dir.mkdir()
        validate_contract("task_state", state)
        self._atomic_write_json(self.state_path, state.to_dict())
        event = TaskEvent.new(
            event_type="task_created",
            actor=created_by,
            command_or_tool="runtime.create_task",
            input_revision=0,
            output_revision=0,
            payload={"task_id": self.task_id},
        )
        validate_contract("task_event", event)
        self._append_event(event)

    def load_state(self) -> TaskState:
        if not self.exists():
            raise FileNotFoundError("No task state for {0}".format(self.task_id))
        with self.state_path.open("r", encoding="utf-8") as state_file:
            state = TaskState.from_dict(json.load(state_file))
        validate_contract("task_state", state)
        return state

    def load_events(self) -> List[TaskEvent]:
        if not self.events_path.exists():
            return []
        events: List[TaskEvent] = []
        with self.events_path.open("r", encoding="utf-8") as event_file:
            for line in event_file:
                if line.strip():
                    event = TaskEvent.from_dict(json.loads(line))
                    validate_contract("task_event", event)
                    events.append(event)
        return events

    def mutate(
        self,
        event_type: str,
        actor: str,
        command_or_tool: str,
        mutator: Callable[[TaskState], None],
        evidence_ids: Optional[List[str]] = None,
        payload: Optional[Dict[str, Any]] = None,
        expected_revision: Optional[int] = None,
    ) -> Tuple[TaskState, TaskEvent]:
        """Apply one materialised-state mutation and record its event history."""
        current = self.load_state()
        if expected_revision is not None and current.state_revision != expected_revision:
            raise StateConflictError(
                "Expected revision {0}, found {1}".format(expected_revision, current.state_revision)
            )
        updated = copy.deepcopy(current)
        mutator(updated)
        updated.state_revision = current.state_revision + 1
        updated.updated_at = utc_now()
        event = TaskEvent.new(
            event_type=event_type,
            actor=actor,
            command_or_tool=command_or_tool,
            input_revision=current.state_revision,
            output_revision=updated.state_revision,
            evidence_ids=evidence_ids,
            payload=payload,
        )
        validate_contract("task_state", updated)
        validate_contract("task_event", event)
        # The event is written before the state.  If a process stops between the
        # two writes, the event log preserves the recoverable intended revision.
        self._append_event(event)
        self._atomic_write_json(self.state_path, updated.to_dict())
        return updated, event

    def revision_directory(self, revision: int, create: bool = False) -> Path:
        if revision < 0:
            raise ValueError("revision must be non-negative")
        directory = self.revisions_dir / "r{0:06d}".format(revision)
        if create:
            directory.mkdir(parents=True, exist_ok=True)
        return directory

    def next_revision_path(self, filename: str) -> Path:
        if not filename or Path(filename).is_absolute():
            raise WorkspacePathError("Artifact filename must be a relative path")
        next_revision = self.load_state().state_revision + 1
        directory = self.revision_directory(next_revision, create=True)
        return resolve_in_scope(directory, Path(filename))

    def task_path(self, path: Path, must_exist: bool = False) -> Path:
        return resolve_in_scope(self.task_dir, Path(path), must_exist=must_exist)

    def workspace_relative_path(self, path: Path) -> str:
        return relative_in_scope(self.workspace_root, path)

    def write_manifest(self, manifest: ArtifactManifest) -> Path:
        validate_contract("artifact_manifest", manifest)
        target = self.manifests_dir / "{0}.json".format(manifest.artifact_id)
        self._atomic_write_json(target, manifest.to_dict())
        return target

    def write_snapshot(self, snapshot: Dict[str, Any]) -> Path:
        self._atomic_write_json(self.snapshot_path, snapshot)
        return self.snapshot_path

    def read_recovery_memory(self) -> List[Dict[str, Any]]:
        if not self.recovery_memory_path.exists():
            return []
        with self.recovery_memory_path.open("r", encoding="utf-8") as memory_file:
            data = json.load(memory_file)
        return list(data.get("observations", []))

    def append_recovery_observation(self, observation: Dict[str, Any]) -> None:
        observations = self.read_recovery_memory()
        observations.append(observation)
        self._atomic_write_json(
            self.recovery_memory_path,
            {"schema_version": "1.0", "advisory_only": True, "observations": observations},
        )

    def write_legacy_projection(self, state: TaskState) -> Path:
        """Write compatibility data for older scripts without granting it authority."""
        outputs = {
            item.get("artifact_id", "artifact-{0}".format(index)): item.get("path")
            for index, item in enumerate(state.artifacts)
        }
        projection = {
            "task_id": state.task_id,
            "stage": state.current_phase.value.lower(),
            "backend": state.selected_backend,
            "outputs": outputs,
            "qa": {"gates": state.gates},
            "warnings": [
                "Legacy projection only; state.json and events.jsonl are authoritative."
            ],
            "state_revision": state.state_revision,
            "authoritative_state": "state.json",
        }
        target = self.task_dir / "job.json"
        self._atomic_write_json(target, projection)
        return target

    @staticmethod
    def _atomic_write_json(path: Path, value: Dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(".{0}.{1}.tmp".format(path.name, os.getpid()))
        with temporary.open("w", encoding="utf-8") as output:
            json.dump(value, output, indent=2, sort_keys=True)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(str(temporary), str(path))

    def _append_event(self, event: TaskEvent) -> None:
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        with self.events_path.open("a", encoding="utf-8") as event_file:
            event_file.write(json.dumps(event.to_dict(), sort_keys=True) + "\n")
            event_file.flush()
            os.fsync(event_file.fileno())
