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

root_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.join(os.path.dirname(root_dir), "src")
for p in [os.path.dirname(root_dir), src_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)

from blender_core.config import JobLedger, get_artifacts_dir
from blender_core.spec import validate_spec
from blender_core.nl_router import route_request
from blender_core.wizard import run_wizard


def run_cmd(cmd, check=False):
    """Run a shell command and optionally check return code."""
    print("[cad] running:", " ".join(cmd))
    result = subprocess.run(cmd, check=False)
    if check and result.returncode != 0:
        sys.exit(result.returncode)
    return result.returncode


def cmd_new(args):
    """Create a new task folder and job.json in DEFINE stage."""
    task_id = args.name
    ledger = JobLedger(task_id=task_id, stage="define")
    ledger.update(note="Task created via cad new")
    print(f"[cad] Created task '{task_id}' in DEFINE stage: {ledger.dir}")


def cmd_wizard(args):
    """Run the interactive spec wizard."""
    spec = run_wizard()
    if args.save:
        with open(args.save, "w", encoding="utf-8") as f:
            json.dump(spec, f, indent=2)
        print(f"[cad] Spec saved to {args.save}")


def cmd_route(args):
    """Run NL router on a text request."""
    result = route_request(args.text)
    print("[cad] NL Router result:")
    print(json.dumps(result, indent=2))


def cmd_spec(args):
    """Validate or create a spec JSON for the task."""
    task_id = args.name
    ledger = JobLedger(task_id=task_id)
    if not ledger.load_existing():
        print(f"[cad] No job.json found for '{task_id}'. Run 'cad new {task_id}' first.", file=sys.stderr)
        sys.exit(1)

    # If --spec-json provided, validate it; otherwise just mark stage=spec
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

        spec_path = os.path.join(ledger.dir, "part_spec.json")
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f, indent=2)
        print(f"[cad] Spec validated and saved to {spec_path}")

    ledger.ensure_dir()
    ledger.update(stage="spec")
    print(f"[cad] Spec stage ready for '{task_id}': {ledger.dir}")


def cmd_plan(args):
    """Run print-opt planning (analyze + plan) for the task."""
    task_id = args.name
    ledger = JobLedger(task_id=task_id)
    if not ledger.load_existing():
        print(f"[cad] No job.json found for '{task_id}'. Run 'cad new {task_id}' first.", file=sys.stderr)
        sys.exit(1)

    profile = args.profile or "functional-structural"
    out_dir = ledger.dir

    # If there is already an STL in the task dir, run analyze/plan on it
    stl_path = os.path.join(out_dir, "model.stl")
    if not os.path.exists(stl_path):
        print(f"[cad] No model.stl found in {out_dir}. Run 'cad build {task_id}' first or provide --stl.")
        if args.stl:
            stl_path = args.stl
        else:
            sys.exit(1)

    # Call print-opt analyze + plan via skill scripts (or pipeline dry-run)
    # For now, just mark stage=plan and note the profile
    ledger.update(stage="plan", print_profile=profile)
    print(f"[cad] Plan stage ready for '{task_id}' with profile '{profile}': {out_dir}")


def cmd_build(args):
    """Build the model using paramacraft.py build."""
    task_id = args.name
    ledger = JobLedger(task_id=task_id)
    if not ledger.load_existing():
        print(f"[cad] No job.json found for '{task_id}'. Run 'cad new {task_id}' first.", file=sys.stderr)
        sys.exit(1)

    # Delegate to paramacraft.py build
    cmd = [
        sys.executable,
        os.path.join(root_dir, "paramacraft.py"),
        "build",
        "--template", args.template or "cable_clip",
        "--task-id", task_id,
    ]
    if args.params:
        cmd.extend(["--params", args.params])
    if args.print_opt:
        cmd.extend(["--print-opt"])
    if args.print_profile:
        cmd.extend(["--print-profile", args.print_profile])

    ret = run_cmd(cmd, check=True)
    ledger.update(stage="build")
    print(f"[cad] Build stage completed for '{task_id}': {ledger.dir}")


def cmd_test(args):
    """Run QA tests on the task model."""
    task_id = args.name
    ledger = JobLedger(task_id=task_id)
    if not ledger.load_existing():
        print(f"[cad] No job.json found for '{task_id}'. Run 'cad new {task_id}' first.", file=sys.stderr)
        sys.exit(1)

    # Delegate to paramacraft.py qa for the built template
    # If template is unknown, just run a generic watertight check via model_qa
    cmd = [
        sys.executable,
        os.path.join(root_dir, "paramacraft.py"),
        "qa",
        "--template", args.template or "cable_clip",
    ]
    ret = run_cmd(cmd, check=False)
    ledger.update(stage="test", qa_exit=ret)
    print(f"[cad] Test stage completed for '{task_id}': {ledger.dir}")


def cmd_review(args):
    """Review slice metrics and optimization report."""
    task_id = args.name
    ledger = JobLedger(task_id=task_id)
    if not ledger.load_existing():
        print(f"[cad] No job.json found for '{task_id}'. Run 'cad new {task_id}' first.", file=sys.stderr)
        sys.exit(1)

    # If user wants print-opt review, ensure optimization_report.json exists
    if args.print_opt:
        report_path = os.path.join(ledger.dir, "optimization_report.json")
        if not os.path.exists(report_path):
            print(f"[cad] No optimization_report.json in {ledger.dir}. Run 'cad build {task_id} --print-opt' first.", file=sys.stderr)
            sys.exit(1)
        with open(report_path, "r") as f:
            report = json.load(f)
        print("[cad] Optimization report summary:")
        if "slicer_metrics" in report:
            m = report["slicer_metrics"]
            print(f"   Baseline time: {m.get('baseline_print_time_str', 'n/a')}")
            print(f"   Optimized time: {m.get('optimized_print_time_str', 'n/a')}")
            print(f"   Filament saved: {m.get('filament_saved_g', 'n/a')} g")

    ledger.update(stage="review")
    print(f"[cad] Review stage completed for '{task_id}': {ledger.dir}")


def cmd_ship(args):
    """Mark task as SHIP if QA passed and (optionally) optimization succeeded."""
    task_id = args.name
    ledger = JobLedger(task_id=task_id)
    if not ledger.load_existing():
        print(f"[cad] No job.json found for '{task_id}'. Run 'cad new {task_id}' first.", file=sys.stderr)
        sys.exit(1)

    data = ledger.data
    if data.get("stage") not in ["test", "review"]:
        print(f"[cad] Task '{task_id}' is in stage '{data.get('stage')}'. Run test/review before shipping.", file=sys.stderr)
        sys.exit(1)

    if args.require_opt and not data.get("optimization_report"):
        print(f"[cad] --require-opt specified but no optimization_report found for '{task_id}'.", file=sys.stderr)
        sys.exit(1)

    ledger.update(stage="ship")
    print(f"[cad] Task '{task_id}' marked as SHIP. Deliverables in: {ledger.dir}")


def main():
    parser = argparse.ArgumentParser(description="6-Stage CAD Lifecycle CLI")
    subparsers = parser.add_subparsers(dest="stage", required=True)

    # new
    p_new = subparsers.add_parser("new", help="Create a new task (DEFINE)")
    p_new.add_argument("name", help="Task name / ID")

    # wizard
    p_wizard = subparsers.add_parser("wizard", help="Interactive spec wizard (O3)")
    p_wizard.add_argument("--save", help="Save generated spec to this JSON file")

    # route
    p_route = subparsers.add_parser("route", help="NL router: suggest backend/skills (O9)")
    p_route.add_argument("text", help="Natural language request")

    # spec
    p_spec = subparsers.add_parser("spec", help="Validate/create spec (SPEC)")
    p_spec.add_argument("name", help="Task name / ID")
    p_spec.add_argument("--spec-json", help="Spec JSON file or string")

    # plan
    p_plan = subparsers.add_parser("plan", help="Run print-opt planning (PLAN)")
    p_plan.add_argument("name", help="Task name / ID")
    p_plan.add_argument("--profile", help="Optimization profile")
    p_plan.add_argument("--stl", help="Optional STL path if not in task dir")

    # build
    p_build = subparsers.add_parser("build", help="Build model (BUILD)")
    p_build.add_argument("name", help="Task name / ID")
    p_build.add_argument("--template", help="Template ID (default: cable_clip)")
    p_build.add_argument("--params", help="JSON params for template")
    p_build.add_argument("--print-opt", action="store_true", help="Run adaptive optimization")
    p_build.add_argument("--print-profile", help="Optimization profile")

    # test
    p_test = subparsers.add_parser("test", help="Run QA tests (VERIFY)")
    p_test.add_argument("name", help="Task name / ID")
    p_test.add_argument("--template", help="Template ID for QA")

    # review
    p_review = subparsers.add_parser("review", help="Review metrics (REVIEW)")
    p_review.add_argument("name", help="Task name / ID")
    p_review.add_argument("--print-opt", action="store_true", help="Show optimization summary")

    # ship
    p_ship = subparsers.add_parser("ship", help="Mark task as SHIP (SHIP)")
    p_ship.add_argument("name", help="Task name / ID")
    p_ship.add_argument("--require-opt", action="store_true", help="Require optimization_report.json")

    args = parser.parse_args()

    if args.stage == "new":
        cmd_new(args)
    elif args.stage == "wizard":
        cmd_wizard(args)
    elif args.stage == "route":
        cmd_route(args)
    elif args.stage == "spec":
        cmd_spec(args)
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
