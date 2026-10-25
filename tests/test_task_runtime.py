"""Regression tests for the evidence-bound task runtime (stdlib only)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import threading
import unittest

from blender_core.runtime import (
    CapabilityRegistry,
    DEFAULT_BENCHMARKS,
    EvidenceProvenance,
    FailureCategory,
    GateError,
    GateResult,
    GateStatus,
    LifecyclePhase,
    RetryError,
    TaskRuntime,
    WorkspacePathError,
    evaluate_runs,
    normalized_part_to_build_spec,
    part_spec_to_normalized_part,
)


ROOT = Path(__file__).resolve().parents[1]


class TaskRuntimeTests(unittest.TestCase):
    def make_runtime(self):
        temporary = tempfile.TemporaryDirectory(prefix="blender-core-runtime-")
        root = Path(temporary.name)
        (root / ".agents" / "skills").mkdir(parents=True)
        runtime = TaskRuntime.create("runtime-test", root, objective="exercise runtime", actor="test")
        self.addCleanup(temporary.cleanup)
        return runtime, root

    def move_to_verify(self, runtime):
        runtime.transition(LifecyclePhase.PLAN, "test", "test")
        runtime.transition(LifecyclePhase.BUILD, "test", "test")
        runtime.transition(LifecyclePhase.VERIFY, "test", "test")

    def test_events_and_revisioned_artifact_manifest(self):
        runtime, root = self.make_runtime()
        manifest = runtime.write_json_artifact(
            "inputs/part.json", {"size": 12}, actor="test", command_or_tool="test"
        )
        state = runtime.state
        self.assertEqual(state.state_revision, 1)
        self.assertEqual(manifest.state_revision, 1)
        self.assertTrue((root / manifest.path).is_file())
        self.assertEqual(len(manifest.sha256), 64)
        events = runtime.store.load_events()
        self.assertEqual(events[0].event_type, "task_created")
        self.assertEqual(events[-1].input_revision, 0)
        self.assertEqual(events[-1].output_revision, 1)

    def test_evidence_provenance_is_not_gate_status(self):
        self.assertNotIn(EvidenceProvenance.MEASURED.value, {item.value for item in GateStatus})
        self.assertNotIn(GateStatus.PASS.value, {item.value for item in EvidenceProvenance})

    def test_ship_requires_direct_evidence_backed_gate(self):
        runtime, _ = self.make_runtime()
        self.move_to_verify(runtime)
        runtime.transition(LifecyclePhase.REVIEW, "test", "test")
        with self.assertRaises(GateError):
            runtime.transition(LifecyclePhase.SHIP, "test", "test")

        evidence = runtime.record_evidence(
            EvidenceProvenance.MEASURED,
            "Independent caliper measurement",
            actor="test",
            command_or_tool="test",
            measurement={"width_mm": 20.0},
        )
        runtime.record_gate(
            GateResult(
                gate_id="G2", requirement_id="width", result=GateStatus.PASS,
                evidence_ids=[evidence.evidence_id], evaluator="test", measurement_method="caliper",
                tolerances={"width_mm": 0.1},
            ),
            actor="test", command_or_tool="test",
        )
        runtime.transition(LifecyclePhase.SHIP, "test", "test")
        self.assertEqual(runtime.state.current_phase, LifecyclePhase.SHIP)

    def test_changed_artifact_bytes_block_ship(self):
        runtime, root = self.make_runtime()
        manifest = runtime.write_json_artifact(
            "verified.json", {"width_mm": 20}, actor="test", command_or_tool="test"
        )
        evidence = runtime.record_evidence(
            EvidenceProvenance.MEASURED,
            "Measured registered artifact",
            actor="test",
            command_or_tool="test",
            artifact_id=manifest.artifact_id,
            measurement={"width_mm": 20.0},
        )
        runtime.record_gate(
            GateResult(
                gate_id="G2", requirement_id="width", result=GateStatus.PASS,
                evidence_ids=[evidence.evidence_id], evaluator="test",
                measurement_method="fixture", tolerances={"width_mm": 0.1},
            ),
            actor="test", command_or_tool="test",
        )
        artifact_path = root / manifest.path
        artifact_path.write_text('{"width_mm": 99}\n', encoding="utf-8")
        self.assertTrue(
            any("bytes changed" in item for item in runtime.ship_blockers())
        )

    def test_required_completion_gate_cannot_be_downgraded(self):
        runtime, _ = self.make_runtime()
        runtime.update_task(
            actor="test",
            command_or_tool="test",
            completion_criteria=[{
                "gate_id": "G2", "requirement_id": "width", "required": True,
            }],
        )
        evidence = runtime.record_evidence(
            EvidenceProvenance.MEASURED,
            "Measured width",
            actor="test",
            command_or_tool="test",
            measurement={"width_mm": 20.0},
        )
        with self.assertRaises(GateError):
            runtime.record_gate(
                GateResult(
                    gate_id="G2", requirement_id="width", result=GateStatus.FAIL,
                    evidence_ids=[evidence.evidence_id], evaluator="test",
                    measurement_method="fixture", failure_reason="outside tolerance",
                    required=False,
                ),
                actor="test", command_or_tool="test",
            )

    def test_requirement_change_invalidates_existing_gates(self):
        runtime, _ = self.make_runtime()
        evidence = runtime.record_evidence(
            EvidenceProvenance.MEASURED,
            "Measured width",
            actor="test",
            command_or_tool="test",
            measurement={"width_mm": 20.0},
        )
        runtime.record_gate(
            GateResult(
                gate_id="G2", requirement_id="width", result=GateStatus.PASS,
                evidence_ids=[evidence.evidence_id], evaluator="test",
                measurement_method="fixture",
            ),
            actor="test", command_or_tool="test",
        )
        self.assertEqual(len(runtime.state.gates), 1)
        runtime.update_task(
            actor="test",
            command_or_tool="test",
            requirements=[{"id": "width", "value_mm": 25.0}],
        )
        self.assertEqual(runtime.state.gates, [])

    def test_concurrent_mutations_are_serialized(self):
        runtime, root = self.make_runtime()
        stores = [
            type(runtime.store)(
                runtime.store.task_id,
                root,
                root / "artifacts",
            )
            for _ in range(12)
        ]
        errors = []

        def update(index):
            try:
                stores[index].mutate(
                    "thread_update",
                    "test",
                    "test",
                    lambda state: state.assumptions.append({"index": index}),
                )
            except Exception as exc:  # pragma: no cover - assertion reports details.
                errors.append(exc)

        threads = [threading.Thread(target=update, args=(index,)) for index in range(12)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)

        self.assertEqual(errors, [])
        state = runtime.state
        self.assertEqual(state.state_revision, 12)
        self.assertEqual(len(state.assumptions), 12)
        transitions = [
            (event.input_revision, event.output_revision)
            for event in runtime.store.load_events()[1:]
        ]
        self.assertEqual(transitions, [(index, index + 1) for index in range(12)])

    def test_interrupted_commit_is_recovered_without_duplicate_events(self):
        runtime, _ = self.make_runtime()
        store = runtime.store
        append_event_once = store._append_event_once

        def interrupt_after_state_write(_event):
            raise RuntimeError("simulated interruption")

        store._append_event_once = interrupt_after_state_write
        try:
            with self.assertRaisesRegex(RuntimeError, "simulated interruption"):
                store.mutate(
                    "interrupted_update",
                    "test",
                    "test",
                    lambda state: state.assumptions.append({"recovered": True}),
                )
        finally:
            store._append_event_once = append_event_once

        self.assertTrue(store.transaction_path.is_file())
        recovered = store.load_state()
        self.assertEqual(recovered.state_revision, 1)
        self.assertEqual(recovered.assumptions, [{"recovered": True}])
        self.assertFalse(store.transaction_path.exists())
        events = store.load_events()
        self.assertEqual([event.event_type for event in events], [
            "task_created",
            "interrupted_update",
        ])

        store.load_state()
        self.assertEqual(len(store.load_events()), 2)

    def test_pass_gate_rejects_assumption_only_evidence(self):
        runtime, _ = self.make_runtime()
        assumed = runtime.record_evidence(
            EvidenceProvenance.ASSUMED, "Default wall thickness", actor="test", command_or_tool="test"
        )
        with self.assertRaises(GateError):
            runtime.record_gate(
                GateResult(
                    gate_id="G2", requirement_id="wall", result=GateStatus.PASS,
                    evidence_ids=[assumed.evidence_id], evaluator="test", measurement_method="assumption",
                ), actor="test", command_or_tool="test",
            )

    def test_repair_requires_a_changed_action_fingerprint(self):
        runtime, _ = self.make_runtime()
        runtime.transition(LifecyclePhase.PLAN, "test", "test")
        runtime.transition(LifecyclePhase.BUILD, "test", "test")
        command = ["openscad", "bad.scad"]
        runtime.record_failure(
            FailureCategory.CAD_BACKEND, "Boolean failed", command, actor="test", command_or_tool="test"
        )
        with self.assertRaises(RetryError):
            runtime.begin_repair(
                FailureCategory.CAD_BACKEND, "Run it again", command, actor="test", command_or_tool="test"
            )
        repair_id = runtime.begin_repair(
            FailureCategory.CAD_BACKEND,
            "Use a simplified boolean fixture",
            ["openscad", "simplified.scad"],
            actor="test", command_or_tool="test",
        )
        self.assertTrue(repair_id.startswith("repair-"))
        self.assertEqual(runtime.state.current_phase, LifecyclePhase.REPAIR)

    def test_workspace_escape_is_rejected(self):
        runtime, root = self.make_runtime()
        escaped = root.parent / "outside-runtime-test.txt"
        escaped.write_text("outside", encoding="utf-8")
        self.addCleanup(lambda: escaped.exists() and escaped.unlink())
        with self.assertRaises(WorkspacePathError):
            runtime.register_artifact(escaped, actor="test", command_or_tool="test")

    def test_registry_retains_all_existing_skills_and_marks_missing_tools(self):
        registry = CapabilityRegistry.discover(ROOT)
        discovered_ids = {item.skill_id for item in registry.all()}
        expected_ids = {
            path.parent.name for path in (ROOT / ".agents" / "skills").glob("*/SKILL.md")
        }
        self.assertEqual(discovered_ids, expected_ids)
        self.assertIn("repo-maintain", discovered_ids)
        snapshot = {
            "binaries": {"blender": {"available": False}, "bambu_studio": {"available": False}},
            "services": {},
        }
        states = {item.skill_id: item for item in registry.classify(snapshot)}
        self.assertEqual(states["blender-verified-workflow"].status.value, "unavailable")
        self.assertEqual(states["adaptive-print-optimization"].status.value, "experimental")
        self.assertEqual(states["advisor-orchestrator-cad"].status.value, "reference-only")
        selected = registry.select(snapshot, "design", trivial=True)
        self.assertEqual([item.skill_id for item in selected], ["cad-spec-driven-design"])

    def test_conversion_reports_make_lossy_boundaries_explicit(self):
        spec = {
            "id": "adapter-test", "backend": "openscad",
            "dimensions": {"length_mm": 40, "width_mm": 20, "height_mm": 10},
            "features": [{"type": "hole", "name": "mount", "params": {"diameter": 3.2}}],
        }
        part, first = part_spec_to_normalized_part(spec)
        build_spec, second = normalized_part_to_build_spec(part)
        self.assertEqual(first.source_schema, "PartSpec")
        self.assertEqual(second.target_schema, "BuildSpec")
        self.assertEqual(build_spec["units"], "mm")
        self.assertIn("clearances", second.dropped_fields)

    def test_benchmarks_and_metrics_cover_the_requested_failure_modes(self):
        self.assertEqual(len(DEFAULT_BENCHMARKS), 10)
        self.assertIn("missing-blender", {item.benchmark_id for item in DEFAULT_BENCHMARKS})
        summary = evaluate_runs([
            {
                "recoverable": True, "recovered": True, "claimed_ship": True, "gate_violation": False,
                "human_intervention": False, "tool_actions": 2, "successful_tool_actions": 2,
                "latency_ms": 10, "regression": False, "action_fingerprints": ["one", "two"],
                "expected_blocked": False, "actual_blocked": False,
            },
            {
                "recoverable": True, "recovered": False, "claimed_ship": True, "gate_violation": True,
                "human_intervention": True, "tool_actions": 2, "successful_tool_actions": 1,
                "latency_ms": 30, "regression": True, "action_fingerprints": ["one", "one"],
                "expected_blocked": True, "actual_blocked": False,
            },
        ])
        self.assertEqual(summary.recovery_rate, 0.5)
        self.assertEqual(summary.false_confidence_rate, 0.5)
        self.assertEqual(summary.repeated_action_rate, 0.25)
        self.assertEqual(summary.blocked_task_accuracy, 0.5)


if __name__ == "__main__":
    unittest.main()
