#!/usr/bin/env python3
"""
ParamaCraft CLI & Headless Pipeline
Command line interface for launching the web customizer, batch generation,
3MF export, and Bambu Studio headless slicing.
"""

import os
import sys
import json
import argparse

# Add workspace root and src/ to python path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_dir = os.path.join(root_dir, "src")
for p in [root_dir, src_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)

from blender_core.config import JobLedger, get_artifacts_dir, get_scratch_dir
from blender_core.paramacraft.catalog import TemplateCatalog
from blender_core.paramacraft.engine import ParamacraftEngine
from blender_core.paramacraft.exporter import ParamacraftExporter
from blender_core.paramacraft.slicer_bridge import ParamacraftSlicerBridge
from blender_core.paramacraft.server import start_server

# Import print optimizer pipeline (used by --print-opt)
from tools.print_opt.pipeline import PrintOptimizerPipeline


def cmd_serve(args):
    """Launch the ParamaCraft Web Studio."""
    start_server(port=args.port, host=args.host)


def cmd_list(args):
    """List all available templates in the catalog."""
    catalog = TemplateCatalog()
    templates = catalog.list_templates()

    print("\n" + "=" * 80)
    print(f"{'ID':<22} | {'ENGINE':<10} | {'PARAMS':<6} | {'CATEGORY':<24} | NAME")
    print("=" * 80)

    for t in templates:
        p_count = len(t.parameters)
        print(f"{t.id:<22} | {t.engine.value:<10} | {p_count:<6} | {t.category:<24} | {t.name}")

    print("=" * 80)
    print(f"Total Templates: {len(templates)}\n")


def cmd_build(args):
    """Build a model from a template with parameters."""
    catalog = TemplateCatalog()
    tmpl = catalog.get_template(args.template)
    if not tmpl:
        print(f"❌ Error: Template '{args.template}' not found.", file=sys.stderr)
        sys.exit(1)

    task_id = args.task_id or f"build-{tmpl.id}"
    ledger = JobLedger(task_id=task_id, stage="build")
    ledger.update(
        template_id=tmpl.id,
        parameters=args.params_dict or {},
        backend=tmpl.engine.value,
    )

    script_path = catalog.get_template_source_path(args.template)
    params = {}
    if args.params:
        try:
            params = json.loads(args.params)
        except json.JSONDecodeError as e:
            print(f"❌ Error parsing --params JSON: {e}", file=sys.stderr)
            sys.exit(1)

    # Use artifacts/<task-id>/ for outputs
    out_dir = get_artifacts_dir(task_id)
    out_stl = args.export_stl or os.path.join(out_dir, "model.stl")
    out_step = args.export_step or os.path.join(out_dir, "model.step")
    out_3mf = args.export_3mf or os.path.join(out_dir, "model.3mf")

    print(f"🛠️  Building template '{tmpl.name}' ({tmpl.engine.value})...")
    engine = ParamacraftEngine()
    result = engine.build_model(
        template=tmpl,
        script_path=script_path,
        parameters=params,
        output_stl_path=out_stl,
        output_step_path=out_step,
    )

    if not result.success:
        ledger.update(stage="build_failed", errors=result.errors)
        print(f"❌ Build failed:\n" + "\n".join(result.errors), file=sys.stderr)
        sys.exit(1)

    ledger.update(
        outputs={"stl": out_stl, "step": out_step},
        qa={"is_watertight": result.is_watertight, "fits_bambu_p1s": result.fits_bambu_p1s},
    )

    print(f"✅ Model generated successfully in {result.generation_time_ms} ms!")
    print(f"   STL Output: {result.stl_path}")
    print(f"   Dimensions: {result.dimensions_mm['x']} x {result.dimensions_mm['y']} x {result.dimensions_mm['z']} mm")
    print(f"   Volume:     {result.volume_cm3} cmⁿ")
    print(f"   Triangles:  {result.triangle_count:,}")
    print(f"   Watertight: {'YES (Manifold)' if result.is_watertight else 'NO'}")
    print(f"   Fits P1S:   {'YES' if result.fits_bambu_p1s else 'EXCEEDS BED'}")

    if args.export_3mf or args.print_opt:
        exporter = ParamacraftExporter()
        try:
            exporter.export_bambu_3mf(
                source_stl=result.stl_path,
                output_3mf_path=out_3mf,
                object_name=args.template,
                allow_nonmanifold=args.allow_nonmanifold,
            )
            print(f"📦 Bambu Studio 3MF Exported: {out_3mf}")
            ledger.update(outputs={"stl": out_stl, "step": out_step, "3mf": out_3mf})
        except ValueError as e:
            print(f"❌ 3MF export failed: {e}", file=sys.stderr)
            ledger.update(warnings=[str(e)])
            if not args.allow_nonmanifold:
                sys.exit(1)

    # ---- Adaptive print optimization (Phase B) ----
    if args.print_opt:
        print("\n[print-opt] Running adaptive print optimization...")
        profile = args.print_profile or "functional-structural"

        pipeline = PrintOptimizerPipeline()
        report_path = os.path.join(out_dir, "optimization_report.json")

        try:
            # Run full pipeline: analyze → plan → build_3mf → verify
            report = pipeline.run(
                mesh_path=out_stl,
                profile=profile,
                outdir=out_dir,
            )
            # report is a dict with baseline_3mf, optimized_3mf, metrics, etc.
            ledger.update(
                stage="optimized",
                optimization_report=report_path,
                outputs={
                    "stl": out_stl,
                    "step": out_step,
                    "uniform_3mf": out_3mf,
                    "baseline_3mf": report.get("baseline_3mf"),
                    "optimized_3mf": report.get("optimized_3mf"),
                },
                slicer_metrics=report.get("slicer_metrics"),
            )
            print(f"[print-opt] Optimization complete. Report: {report_path}")
            if report.get("slicer_metrics"):
                m = report["slicer_metrics"]
                print(f"   Baseline time: {m.get('baseline_print_time_str', 'n/a')}")
                print(f"   Optimized time: {m.get('optimized_print_time_str', 'n/a')}")
                print(f"   Filament saved: {m.get('filament_saved_g', 'n/a')} g")
        except Exception as e:
            print(f"[print-opt] Optimization failed: {e}", file=sys.stderr)
            ledger.update(stage="build_with_print_opt_failed", warnings=[f"print-opt error: {e}"])
            # Do not fail the whole command; user can inspect artifacts

    ledger.update(stage="built")


def cmd_slice(args):
    """Generate model and run headless slicing verification on Bambu Studio."""
    catalog = TemplateCatalog()
    tmpl = catalog.get_template(args.template)
    if not tmpl:
        print(f"❌ Error: Template '{args.template}' not found.", file=sys.stderr)
        sys.exit(1)

    task_id = args.task_id or f"slice-{tmpl.id}"
    ledger = JobLedger(task_id=task_id, stage="slice")
    ledger.update(template_id=tmpl.id, parameters=args.params_dict or {}, backend=tmpl.engine.value)

    script_path = catalog.get_template_source_path(args.template)
    params = json.loads(args.params) if args.params else {}

    out_dir = get_artifacts_dir(task_id)
    temp_stl = os.path.join(out_dir, "model_for_slice.stl")

    engine = ParamacraftEngine()
    result = engine.build_model(
        template=tmpl,
        script_path=script_path,
        parameters=params,
        output_stl_path=temp_stl,
    )

    if not result.success:
        ledger.update(stage="slice_failed", errors=result.errors)
        print(f"❌ Build failed: {result.errors}", file=sys.stderr)
        sys.exit(1)

    print(f"🖨️  Slicing on Bambu Studio (Bambu Lab P1S 0.4 nozzle)...")
    slicer = ParamacraftSlicerBridge()
    if not slicer.is_available():
        print("[slicer] Bambu Studio CLI unavailable; metrics will be unavailable.")
        ledger.update(stage="sliced", slicer_metrics={"status": "unavailable"})
        return

    metrics = slicer.slice(temp_stl)
    ledger.update(stage="sliced", slicer_metrics=metrics.to_dict())

    print("\n" + "=" * 45)
    print("📊 BAMBU LAB P1S SLICING BENCHMARK")
    print("=" * 45)
    print(f"⏱️  Print Time:       {metrics.print_time_str}")
    print(f"🧵 Filament (PLA):    {metrics.filament_weight_g} g ({metrics.filament_used_m} m)")
    print(f"🥞 Total Layers:      {metrics.layer_count}")
    print(f"💰 Estimated Cost:    ${metrics.estimated_cost_usd:.2f}")

    if metrics.warnings:
        print("⚠️  Warnings:")
        for w in metrics.warnings:
            print(f"   • {w}")
    print("=" * 45 + "\n")


def cmd_qa(args):
    """Run automated 3D geometry and manifold QA tests on templates."""
    catalog = TemplateCatalog()
    templates = catalog.list_templates()
    engine = ParamacraftEngine()

    if args.template:
        templates = [t for t in templates if t.id == args.template]
        if not templates:
            print(f"❌ Template '{args.template}' not found.", file=sys.stderr)
            sys.exit(1)

    print("\n" + "=" * 88)
    print(f"{'STATUS':<8} | {'TEMPLATE ID':<20} | {'ENGINE':<9} | {'VOL (cmⁿ)':<9} | {'TRIS':<7} | {'MANIFOLD':<8} | TIME")
    print("=" * 88)

    passed = 0
    failed = 0
    os.makedirs("scratch/qa_runs", exist_ok=True)

    for t in templates:
        src = catalog.get_template_source_path(t.id)
        out_stl = f"scratch/qa_runs/{t.id}.stl"
        try:
            res = engine.build_model(t, src, {}, out_stl)
            if res.success and res.is_watertight and res.fits_bambu_p1s:
                status = "✅ PASS"
                passed += 1
            else:
                status = "❌ FAIL"
                failed += 1
            print(f"{status:<8} | {t.id:<20} | {t.engine.value:<9} | {res.volume_cm3:<9.2f} | {res.triangle_count:<7} | {'YES' if res.is_watertight else 'NO':<8} | {res.generation_time_ms:.1f}ms")
        except Exception as e:
            failed += 1
            print(f"{'❌ ERR':<8} | {t.id:<20} | {t.engine.value:<9} | {'--':<9} | {'--':<7} | {'NO':<8} | {str(e)[:25]}")

    print("=" * 88)
    print(f"QA Summary: {passed}/{len(templates)} Passed | {failed} Failed\n")
    if failed > 0:
        sys.exit(1)


def cmd_audit(args):
    """Run manufacturing performance and slicing audit on Bambu Lab P1S."""
    cmd_slice(args)


def cmd_bridge(args):
    """Start the Antigravity 3D Snip Bridge daemon."""
    from scripts.bridge.antigravity_bridge import run_server
    run_server(port=args.port)


def cmd_doctor(args):
    """Run environment doctor (alias)."""
    import subprocess
    doctor_path = os.path.join(root_dir, "scripts", "doctor.py")
    if os.path.exists(doctor_path):
        subprocess.run([sys.executable, doctor_path] + (sys.argv[3:] if len(sys.argv) > 3 else []))
    else:
        print("[doctor] scripts/doctor.py not found.", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="ParamaCraft Parametric Modeling Pipeline")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # serve
    p_serve = subparsers.add_parser("serve", help="Start the ParamaCraft Web Studio")
    p_serve.add_argument("--port", type=int, default=8766, help="Port to listen on (default 8766)")
    p_serve.add_argument("--host", type=str, default="0.0.0.0", help="Host address (default 0.0.0.0)")

    # bridge
    p_bridge = subparsers.add_parser("bridge", help="Start the Antigravity 3D Snip Bridge daemon")
    p_bridge.add_argument("--port", type=int, default=8765, help="Port to listen on (default 8765)")

    # doctor
    p_doctor = subparsers.add_parser("doctor", help="Run environment doctor")
    p_doctor.add_argument("--json", action="store_true", help="Output JSON")
    p_doctor.add_argument("--ports", type=int, nargs="*", default=[8765, 8766], help="Ports to check")

    # list
    p_list = subparsers.add_parser("list", help="List all parametric templates")

    # build
    p_build = subparsers.add_parser("build", help="Build a customized 3D model")
    p_build.add_argument("--template", required=True, help="Template ID (e.g. desk_organizer)")
    p_build.add_argument("--params", help="JSON dictionary of parameter overrides")
    p_build.add_argument("--export-stl", help="Path to export STL")
    p_build.add_argument("--export-step", help="Path to export STEP")
    p_build.add_argument("--export-3mf", help="Path to export Bambu Studio 3MF")
    p_build.add_argument("--task-id", help="Task ID for artifacts/<task-id>/ and job.json")
    p_build.add_argument("--print-opt", action="store_true", help="Run adaptive print optimization")
    p_build.add_argument("--print-profile", help="Optimization profile (e.g. functional-structural, decorative)")
    p_build.add_argument("--allow-nonmanifold", action="store_true", help="Allow 3MF export even if mesh is non-manifold")

    # slice
    p_slice = subparsers.add_parser("slice", help="Build and slice on Bambu Studio")
    p_slice.add_argument("--template", required=True, help="Template ID (e.g. desk_organizer)")
    p_slice.add_argument("--params", help="JSON dictionary of parameter overrides")
    p_slice.add_argument("--task-id", help="Task ID for artifacts/<task-id>/")

    # qa
    p_qa = subparsers.add_parser("qa", help="Run automated 3D manifold QA gate on models")
    p_qa.add_argument("--template", help="Specific template ID to test (optional)")
    p_qa.add_argument("--all", action="store_true", help="Test all catalog templates")

    # audit
    p_audit = subparsers.add_parser("audit", help="Run manufacturing performance audit on Bambu P1S")
    p_audit.add_argument("--template", required=True, help="Template ID to audit")
    p_audit.add_argument("--params", help="JSON parameter overrides")
    p_audit.add_argument("--task-id", help="Task ID for artifacts/<task-id>/")

    args = parser.parse_args()

    # Pre-parse params into dict for ledger convenience
    if hasattr(args, "params") and args.params:
        try:
            args.params_dict = json.loads(args.params)
        except json.JSONDecodeError:
            args.params_dict = {}
    else:
        args.params_dict = getattr(args, "params_dict", None)

    if args.command == "serve":
        cmd_serve(args)
    elif args.command == "bridge":
        cmd_bridge(args)
    elif args.command == "doctor":
        cmd_doctor(args)
    elif args.command == "list":
        cmd_list(args)
    elif args.command == "build":
        cmd_build(args)
    elif args.command == "slice":
        cmd_slice(args)
    elif args.command == "qa":
        cmd_qa(args)
    elif args.command == "audit":
        cmd_audit(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
