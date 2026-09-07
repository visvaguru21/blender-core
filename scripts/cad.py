#!/usr/bin/env python3
"""
6-Stage CAD Lifecycle CLI.

Wraps existing paramacraft.py and skill CLIs to enforce:
  DEFINE → PLAN → BUILD → VERIFY → REVIEW → SHIP

Usage:
  cad new <name>
  cad wizard           # interactive spec wizard
  cad route <text>     # NL router: suggest backend/skills
  cad spec <name> [--spec-json ...]
  cad generate <name> [--backend openscad|build123d|blender|fusion] [--out out/]
  cad export-stl <name> [--backend ...] [--out out/]
  cad plan <name> [--profile functional-structural|decorative]
  cad build <name> [--params '{...}'] [--print-opt]
  cad test <name>
  cad review <name> [--print-opt]
  cad ship <name>
"""

import os
import sys
import json
import argparse
import subprocess
from pathlib import Path

root_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.join(os.path.dirname(root_dir), "src")
for p in [os.path.dirname(root_dir), src_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)

from blender_core.config import JobLedger, get_artifacts_dir
from blender_core.spec import validate_spec
from blender_core.nl_router import route_request
from blender_core.wizard import run_wizard
from blender_core.codegen import generate_to_dir
from blender_core.runtime import (
    CommandPolicyError,
    EvidenceProvenance,
    FailureCategory,
    GateResult,
    GateStatus,
    LifecyclePhase,
    TaskRuntime,
    default_command_policy,
    evaluate_task_artifact,
)


WORKSPACE_ROOT = Path(os.path.dirname(root_dir)).resolve()


def get_runtime(task_id):
    """Open the authoritative task state; legacy job.json is not consulted."""
    runtime = TaskRuntime.open(task_id, WORKSPACE_ROOT)
    if not runtime.store.exists():
        print(
            f"[cad] No authoritative state for '{task_id}'. Run 'cad new {task_id}' first.",
            file=sys.stderr,
        )
        sys.exit(1)
    return runtime


def latest_artifact_path(runtime, filename):
    """Locate an artifact by basename from state manifests, newest first."""
    for artifact in reversed(runtime.state.artifacts):
        candidate = WORKSPACE_ROOT / artifact.get("path", "")
        if candidate.name == filename and candidate.is_file():
            return str(candidate)
    return None


def ensure_plan(runtime, actor="cad"):
    if runtime.state.current_phase in {LifecyclePhase.DEFINE, LifecyclePhase.DISCOVER}:
        runtime.transition(LifecyclePhase.PLAN, actor, "scripts/cad.py")


def ensure_build(runtime, actor="cad"):
    ensure_plan(runtime, actor)
    if runtime.state.current_phase == LifecyclePhase.PLAN:
        runtime.transition(LifecyclePhase.BUILD, actor, "scripts/cad.py")


def run_cmd(cmd, check=False):
    """Run a command verified by CommandPolicy and optionally check return code."""
    print("[cad] running:", " ".join(cmd))
    policy = default_command_policy()
    try:
        result = policy.run(cmd, cwd=WORKSPACE_ROOT, capture_output=False)
    except CommandPolicyError as exc:
        print(f"[cad] Command rejected by CommandPolicy: {exc}", file=sys.stderr)
        sys.exit(1)
    if check and result.returncode != 0:
        sys.exit(result.returncode)
    return result.returncode



def cmd_new(args):
    task_id = args.name
    try:
        runtime = TaskRuntime.create(
            task_id, WORKSPACE_ROOT, objective=args.objective or "", actor="cad"
        )
    except FileExistsError:
        print(f"[cad] Task '{task_id}' already exists. Use cad status or continue its lifecycle.", file=sys.stderr)
        sys.exit(1)
    print(
        f"[cad] Created task '{task_id}' in DEFINE with capability snapshot: "
        f"{runtime.store.snapshot_path}"
    )


def cmd_wizard(args):
    spec = run_wizard()
    if args.save:
        with open(args.save, "w", encoding="utf-8") as f:
            json.dump(spec, f, indent=2)
        print(f"[cad] Spec saved to {args.save}")


def cmd_route(args):
    result = route_request(args.text)
    print("[cad] NL Router result:")
    print(json.dumps(result, indent=2))


def cmd_spec(args):
    task_id = args.name
    runtime = get_runtime(task_id)
    ensure_plan(runtime)

    if args.spec_json:
        if os.path.exists(args.spec_json):
            with open(args.spec_json, "r", encoding="utf-8") as f:
                spec = json.load(f)
        else:
            try:
                spec = json.loads(args.spec_json)
            except json.JSONDecodeError as e:
                print(f"[cad] Invalid JSON for --spec-json: {e}", file=sys.stderr)
                sys.exit(1)

        ok, errors = validate_spec(spec)
        if not ok:
            print(f"[cad] Spec validation failed for '{task_id}':", file=sys.stderr)
            for err in errors:
                print(f"  - {err}", file=sys.stderr)
            sys.exit(1)

        runtime.update_task(
            actor="cad",
            command_or_tool="cad spec",
            requirements=[{"requirement_id": "part-spec", "schema": "PartSpec", "value": spec}],
            selected_backend=spec.get("backend"),
        )
        manifest = runtime.write_json_artifact(
            "inputs/part_spec.json", spec, actor="cad", command_or_tool="cad spec"
        )
        print(f"[cad] Spec validated and recorded as {manifest.path} ({manifest.sha256})")

    print(f"[cad] PLAN state ready for '{task_id}': {runtime.store.task_dir}")


def cmd_generate(args):
    task_id = args.name
    runtime = get_runtime(task_id)
    ensure_build(runtime)
    spec_path = latest_artifact_path(runtime, "part_spec.json")
    if not spec_path or not os.path.exists(spec_path):
        print(f"[cad] No authoritative part_spec artifact. Run 'cad spec {task_id} --spec-json ...' first.", file=sys.stderr)
        sys.exit(1)

    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    out_dir = args.out or str(runtime.store.revision_directory(runtime.state.state_revision + 1, create=True) / "src")
    paths = generate_to_dir(spec, out_dir, backend=args.backend, all_backends=args.all, validate=True)
    for path in paths:
        runtime.register_artifact(path, actor="cad", command_or_tool="cad generate")
    print(f"[cad] Generated {len(paths)} files to {out_dir}:")
    for path in paths:
        print(f"  - {path}")


def cmd_export_stl(args):
    task_id = args.name
    runtime = get_runtime(task_id)
    ensure_build(runtime)
    spec_path = latest_artifact_path(runtime, "part_spec.json")
    if not spec_path or not os.path.exists(spec_path):
        print(f"[cad] No authoritative part_spec artifact. Run 'cad spec {task_id} --spec-json ...' first.", file=sys.stderr)
        sys.exit(1)

    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    backend = (args.backend or spec.get("backend") or "openscad").lower()
    out_dir = args.out or str(runtime.store.revision_directory(runtime.state.state_revision + 1, create=True) / "src")
    paths = generate_to_dir(spec, out_dir, backend=backend, all_backends=False, validate=True)
    print(f"[cad] Generated {len(paths)} files to {out_dir}:")
    for path in paths:
        print(f"  - {path}")

    # Find generated source
    src_file = next((p for p in paths if p.endswith({"openscad": ".scad", "build123d": "_build123d.py", "blender": "_blender.py"}[backend])), None)
    if not src_file:
        print(f"[cad] No {backend} source found to compile.", file=sys.stderr)
        sys.exit(1)

    stl_out = str(runtime.store.revision_directory(runtime.state.state_revision + 1, create=True) / (args.stl_name or "model.stl"))

    if backend == "openscad":
        run_cmd([sys.executable, os.path.join(root_dir, "compile_scad_to_stl.py"), "--scad", src_file, "--out", stl_out], check=True)
    elif backend == "build123d":
        run_cmd([sys.executable, os.path.join(root_dir, "run_build123d.py"), "--script", src_file, "--out", stl_out], check=True)
    elif backend == "blender":
        run_cmd([sys.executable, os.path.join(root_dir, "run_blender_to_stl.py"), "--script", src_file, "--out", stl_out], check=True)
    else:
        print(f"[cad] STL export not implemented for backend '{backend}'.", file=sys.stderr)
        sys.exit(1)

    for path in paths + [stl_out]:
        if os.path.isfile(path):
            runtime.register_artifact(path, actor="cad", command_or_tool="cad export-stl")
    print(f"[cad] Exported STL to {stl_out}")


def cmd_plan(args):
    task_id = args.name
    runtime = get_runtime(task_id)
    ensure_plan(runtime)

    profile = args.profile or "functional-structural"
    out_dir = str(runtime.store.task_dir)
    stl_path = args.stl or latest_artifact_path(runtime, "model.stl")
    if not stl_path:
        print("[cad] No model artifact yet; recording a pre-build plan without slicer measurements.")

    runtime.update_task(
        actor="cad",
        command_or_tool="cad plan",
        constraints=[{"print_profile": profile, "stl_path": stl_path, "slicer_preflight": bool(stl_path)}],
    )
    print(f"[cad] Plan stage ready for '{task_id}' with profile '{profile}': {out_dir}")


def cmd_build(args):
    task_id = args.name
    runtime = get_runtime(task_id)
    ensure_build(runtime)
    out_dir = runtime.store.revision_directory(runtime.state.state_revision + 1, create=True)
    output_stl = str(out_dir / "model.stl")
    output_step = str(out_dir / "model.step")
    output_3mf = str(out_dir / "model.3mf")

    cmd = [
        sys.executable,
        os.path.join(root_dir, "paramacraft.py"),
        "build",
        "--template", args.template or "cable_clip",
        "--task-id", task_id,
        "--export-stl", output_stl,
        "--export-step", output_step,
    ]
    if args.params:
        cmd.extend(["--params", args.params])
    if args.print_opt:
        cmd.extend(["--print-opt", "--export-3mf", output_3mf])
    if args.print_profile:
        cmd.extend(["--print-profile", args.print_profile])

    ret = run_cmd(cmd, check=False)
    if ret != 0:
        runtime.record_failure(
            FailureCategory.CAD_BACKEND,
            "Legacy ParamaCraft build command failed with exit code {0}".format(ret),
            cmd, actor="cad", command_or_tool="cad build",
        )
        print(f"[cad] Build failed for '{task_id}' (exit {ret}).", file=sys.stderr)
        sys.exit(ret)
    for path in (output_stl, output_step, output_3mf):
        if os.path.isfile(path):
            runtime.register_artifact(path, actor="cad", command_or_tool="cad build")
    print(f"[cad] Build stage completed for '{task_id}': {out_dir}")


def cmd_test(args):
    task_id = args.name
    runtime = get_runtime(task_id)
    if runtime.state.current_phase in {LifecyclePhase.BUILD, LifecyclePhase.REPAIR}:
        target_phase = (
            LifecyclePhase.REVERIFY
            if runtime.state.current_phase == LifecyclePhase.REPAIR
            else LifecyclePhase.VERIFY
        )
        runtime.transition(target_phase, "cad", "cad test")
    if runtime.state.current_phase not in {LifecyclePhase.VERIFY, LifecyclePhase.REVERIFY}:
        print("[cad] Test requires BUILD, REPAIR, VERIFY, or REVERIFY state.", file=sys.stderr)
        sys.exit(1)

    # Check if this task has a manifested artifact to evaluate
    stl_path = latest_artifact_path(runtime, "model.stl")
    if stl_path and os.path.isfile(stl_path):
        target_dimensions = {}
        spec_path = latest_artifact_path(runtime, "part_spec.json")
        if spec_path and os.path.isfile(spec_path):
            try:
                with open(spec_path, "r", encoding="utf-8") as f:
                    spec_data = json.load(f)
                    target_dimensions = {
                        "length_mm": spec_data.get("length_mm") or spec_data.get("length"),
                        "width_mm": spec_data.get("width_mm") or spec_data.get("width"),
                        "height_mm": spec_data.get("height_mm") or spec_data.get("height"),
                    }
                    target_dimensions = {k: v for k, v in target_dimensions.items() if v is not None}
            except Exception:
                pass

        print(f"[cad] Running independent artifact evaluators on manifested artifact: {stl_path}")
        outcomes = evaluate_task_artifact(
            runtime,
            Path(stl_path),
            target_dimensions=target_dimensions or None,
            actor="cad",
        )
        print(f"[cad] Evaluated {len(outcomes)} gates on {stl_path}:")
        for outcome in outcomes:
            print(f"  - Gate {outcome.gate.gate_id} ({outcome.gate.requirement_id}): {outcome.gate.result.value}")
        return

    cmd = [
        sys.executable,
        os.path.join(root_dir, "paramacraft.py"),
        "qa",
        "--template", args.template or "cable_clip",
    ]
    ret = run_cmd(cmd, check=False)
    # This existing command evaluates a catalog template rather than a task
    # artifact.  Preserve the result, but do not promote it to a passing gate.
    runtime.record_gate(
        GateResult(
            gate_id="G3",
            requirement_id="artifact-specific-topology",
            result=GateStatus.BLOCKED,
            evidence_ids=[],
            evaluator="scripts/paramacraft.py qa",
            measurement_method="catalog-template QA (not task-artifact QA)",
            failure_reason="Legacy QA does not bind its result to this task's manifested artifact.",
        ),
        actor="cad", command_or_tool="cad test",
    )
    if ret != 0:
        runtime.record_failure(
            FailureCategory.MESH,
            "Legacy catalog QA failed with exit code {0}".format(ret),
            cmd, actor="cad", command_or_tool="cad test",
        )
    print(f"[cad] Test result recorded as BLOCKED until artifact-specific QA is supplied: {runtime.store.task_dir}")



def cmd_review(args):
    task_id = args.name
    runtime = get_runtime(task_id)
    if runtime.state.current_phase in {LifecyclePhase.VERIFY, LifecyclePhase.REVERIFY}:
        runtime.transition(LifecyclePhase.REVIEW, "cad", "cad review")
    if runtime.state.current_phase != LifecyclePhase.REVIEW:
        print("[cad] Review requires VERIFY, REVERIFY, or REVIEW state.", file=sys.stderr)
        sys.exit(1)

    if args.print_opt:
        report_path = latest_artifact_path(runtime, "optimization_report.json")
        if not report_path or not os.path.exists(report_path):
            print(f"[cad] No manifested optimization_report.json. Run 'cad build {task_id} --print-opt' first.", file=sys.stderr)
            sys.exit(1)
        with open(report_path, "r") as f:
            report = json.load(f)
        print("[cad] Optimization report summary:")
        if "slicer_metrics" in report:
            m = report["slicer_metrics"]
            print(f"   Baseline time: {m.get('baseline_print_time_str', 'n/a')}")
            print(f"   Optimized time: {m.get('optimized_print_time_str', 'n/a')}")
            print(f"   Filament saved: {m.get('filament_saved_g', 'n/a')} g")

    blockers = runtime.ship_blockers()
    print(f"[cad] Review stage completed for '{task_id}': {runtime.store.task_dir}")
    if blockers:
        print("[cad] Ship blockers:")
        for blocker in blockers:
            print(f"  - {blocker}")


def cmd_ship(args):
    task_id = args.name
    runtime = get_runtime(task_id)
    if args.require_opt and not latest_artifact_path(runtime, "optimization_report.json"):
        print(f"[cad] --require-opt specified but no manifested optimization report found for '{task_id}'.", file=sys.stderr)
        sys.exit(1)
    try:
        runtime.transition(LifecyclePhase.SHIP, "cad", "cad ship")
    except Exception as error:
        print(f"[cad] {error}", file=sys.stderr)
        sys.exit(1)
    print(f"[cad] Task '{task_id}' marked as SHIP. Deliverables in: {runtime.store.task_dir}")


def cmd_discover(args):
    runtime = get_runtime(args.name)
    snapshot = runtime.refresh_capabilities(actor="cad")
    print(json.dumps(snapshot, indent=2))


def cmd_status(args):
    runtime = get_runtime(args.name)
    result = runtime.state.to_dict()
    result["ship_blockers"] = runtime.ship_blockers()
    print(json.dumps(result, indent=2))


def cmd_evidence(args):
    runtime = get_runtime(args.name)
    try:
        measurement = json.loads(args.measurement_json) if args.measurement_json else {}
    except json.JSONDecodeError as error:
        print(f"[cad] Invalid --measurement-json: {error}", file=sys.stderr)
        sys.exit(1)
    evidence = runtime.record_evidence(
        EvidenceProvenance(args.provenance),
        args.summary,
        actor=args.actor,
        command_or_tool="cad evidence",
        artifact_id=args.artifact_id,
        measurement=measurement,
        source=args.source,
    )
    print(json.dumps(evidence.to_dict(), indent=2))


def cmd_gate(args):
    runtime = get_runtime(args.name)
    try:
        tolerances = json.loads(args.tolerances_json) if args.tolerances_json else {}
    except json.JSONDecodeError as error:
        print(f"[cad] Invalid --tolerances-json: {error}", file=sys.stderr)
        sys.exit(1)
    gate = GateResult(
        gate_id=args.gate_id,
        requirement_id=args.requirement_id,
        result=GateStatus(args.result),
        evidence_ids=args.evidence_id or [],
        evaluator=args.evaluator,
        measurement_method=args.measurement_method,
        tolerances=tolerances,
        failure_reason=args.reason,
        required=not args.optional,
    )
    try:
        runtime.record_gate(gate, actor=args.actor, command_or_tool="cad gate")
    except Exception as error:
        print(f"[cad] {error}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(gate.to_dict(), indent=2))


def main():
    parser = argparse.ArgumentParser(description="6-Stage CAD Lifecycle CLI")
    subparsers = parser.add_subparsers(dest="stage", required=True)

    p_new = subparsers.add_parser("new", help="Create a new task (DEFINE)")
    p_new.add_argument("name", help="Task name / ID")
    p_new.add_argument("--objective", help="Task objective recorded in authoritative state")

    p_discover = subparsers.add_parser("discover", help="Refresh local binary/package/service capability snapshot")
    p_discover.add_argument("name", help="Task name / ID")

    p_status = subparsers.add_parser("status", help="Print authoritative state and release blockers")
    p_status.add_argument("name", help="Task name / ID")

    p_evidence = subparsers.add_parser("evidence", help="Record evidence independently from a gate result")
    p_evidence.add_argument("name", help="Task name / ID")
    p_evidence.add_argument("--provenance", choices=[item.value for item in EvidenceProvenance], required=True)
    p_evidence.add_argument("--summary", required=True)
    p_evidence.add_argument("--artifact-id")
    p_evidence.add_argument("--measurement-json", help="Raw measurement JSON")
    p_evidence.add_argument("--source", help="Measurement/source reference")
    p_evidence.add_argument("--actor", default="cad")

    p_gate = subparsers.add_parser("gate", help="Record a requirement-specific verification gate")
    p_gate.add_argument("name", help="Task name / ID")
    p_gate.add_argument("--gate-id", required=True)
    p_gate.add_argument("--requirement-id", required=True)
    p_gate.add_argument("--result", choices=[item.value for item in GateStatus], required=True)
    p_gate.add_argument("--evidence-id", action="append", help="Evidence ID; repeat for multiple evidence records")
    p_gate.add_argument("--evaluator", required=True)
    p_gate.add_argument("--measurement-method", required=True)
    p_gate.add_argument("--tolerances-json", help="Tolerance JSON")
    p_gate.add_argument("--reason", help="Required for FAIL, BLOCKED, and NOT_APPLICABLE")
    p_gate.add_argument("--optional", action="store_true")
    p_gate.add_argument("--actor", default="cad")

    p_wizard = subparsers.add_parser("wizard", help="Interactive spec wizard (O3)")
    p_wizard.add_argument("--save", help="Save generated spec to this JSON file")

    p_route = subparsers.add_parser("route", help="NL router: suggest backend/skills (O9)")
    p_route.add_argument("text", help="Natural language request")

    p_spec = subparsers.add_parser("spec", help="Validate/create spec (SPEC)")
    p_spec.add_argument("name", help="Task name / ID")
    p_spec.add_argument("--spec-json", help="Spec JSON file or string")

    p_generate = subparsers.add_parser("generate", help="Generate CAD source from spec (Phase D)")
    p_generate.add_argument("name", help="Task name / ID")
    p_generate.add_argument("--backend", choices=["openscad", "build123d", "blender", "fusion"], help="Override backend")
    p_generate.add_argument("--all", action="store_true", help="Generate all backends")
    p_generate.add_argument("--out", help="Output directory (default: <task>/src)")

    p_export = subparsers.add_parser("export-stl", help="Generate + compile STL (Phase D)")
    p_export.add_argument("name", help="Task name / ID")
    p_export.add_argument("--backend", choices=["openscad", "build123d", "blender", "fusion"], help="Override backend")
    p_export.add_argument("--out", help="Source output directory (default: <task>/src)")
    p_export.add_argument("--stl-name", default="model.stl", help="STL output name (default: model.stl)")

    p_plan = subparsers.add_parser("plan", help="Run print-opt planning (PLAN)")
    p_plan.add_argument("name", help="Task name / ID")
    p_plan.add_argument("--profile", help="Optimization profile")
    p_plan.add_argument("--stl", help="Optional STL path if not in task dir")

    p_build = subparsers.add_parser("build", help="Build model (BUILD)")
    p_build.add_argument("name", help="Task name / ID")
    p_build.add_argument("--template", help="Template ID (default: cable_clip)")
    p_build.add_argument("--params", help="JSON params for template")
    p_build.add_argument("--print-opt", action="store_true", help="Run adaptive optimization")
    p_build.add_argument("--print-profile", help="Optimization profile")

    p_test = subparsers.add_parser("test", help="Run QA tests (VERIFY)")
    p_test.add_argument("name", help="Task name / ID")
    p_test.add_argument("--template", help="Template ID for QA")

    p_review = subparsers.add_parser("review", help="Review metrics (REVIEW)")
    p_review.add_argument("name", help="Task name / ID")
    p_review.add_argument("--print-opt", action="store_true", help="Show optimization summary")

    p_ship = subparsers.add_parser("ship", help="Mark task as SHIP (SHIP)")
    p_ship.add_argument("name", help="Task name / ID")
    p_ship.add_argument("--require-opt", action="store_true", help="Require optimization_report.json")

    args = parser.parse_args()

    if args.stage == "new":
        cmd_new(args)
    elif args.stage == "discover":
        cmd_discover(args)
    elif args.stage == "status":
        cmd_status(args)
    elif args.stage == "evidence":
        cmd_evidence(args)
    elif args.stage == "gate":
        cmd_gate(args)
    elif args.stage == "wizard":
        cmd_wizard(args)
    elif args.stage == "route":
        cmd_route(args)
    elif args.stage == "spec":
        cmd_spec(args)
    elif args.stage == "generate":
        cmd_generate(args)
    elif args.stage == "export-stl":
        cmd_export_stl(args)
    elif args.stage == "plan":
        cmd_plan(args)
    elif args.stage == "build":
        cmd_build(args)
    elif args.stage == "test":
        cmd_test(args)
    elif args.stage == "review":
        cmd_review(args)
    elif args.stage == "ship":
        cmd_ship(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
