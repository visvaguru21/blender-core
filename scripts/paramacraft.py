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

from blender_core.paramacraft.catalog import TemplateCatalog
from blender_core.paramacraft.engine import ParamacraftEngine
from blender_core.paramacraft.exporter import ParamacraftExporter
from blender_core.paramacraft.slicer_bridge import ParamacraftSlicerBridge
from blender_core.paramacraft.server import start_server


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

    script_path = catalog.get_template_source_path(args.template)
    params = {}
    if args.params:
        try:
            params = json.loads(args.params)
        except json.JSONDecodeError as e:
            print(f"❌ Error parsing --params JSON: {e}", file=sys.stderr)
            sys.exit(1)

    out_stl = args.export_stl or f"artifacts/{args.template}.stl"
    out_step = args.export_step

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
        print(f"❌ Build failed:\n" + "\n".join(result.errors), file=sys.stderr)
        sys.exit(1)

    print(f"✅ Model generated successfully in {result.generation_time_ms} ms!")
    print(f"   STL Output: {result.stl_path}")
    print(f"   Dimensions: {result.dimensions_mm['x']} x {result.dimensions_mm['y']} x {result.dimensions_mm['z']} mm")
    print(f"   Volume:     {result.volume_cm3} cm³")
    print(f"   Triangles:  {result.triangle_count:,}")
    print(f"   Watertight: {'YES (Manifold)' if result.is_watertight else 'NO'}")
    print(f"   Fits P1S:   {'YES' if result.fits_bambu_p1s else 'EXCEEDS BED'}")

    if args.export_3mf:
        exporter = ParamacraftExporter()
        out_3mf = exporter.export_bambu_3mf(
            source_stl=result.stl_path,
            output_3mf_path=args.export_3mf,
            object_name=args.template,
        )
        print(f"📦 Bambu Studio 3MF Exported: {out_3mf}")


def cmd_slice(args):
    """Generate model and run headless slicing verification on Bambu Studio."""
    catalog = TemplateCatalog()
    tmpl = catalog.get_template(args.template)
    if not tmpl:
        print(f"❌ Error: Template '{args.template}' not found.", file=sys.stderr)
        sys.exit(1)

    script_path = catalog.get_template_source_path(args.template)
    params = json.loads(args.params) if args.params else {}

    temp_stl = f"/tmp/paramacraft_{args.template}_slice.stl"
    engine = ParamacraftEngine()
    result = engine.build_model(
        template=tmpl,
        script_path=script_path,
        parameters=params,
        output_stl_path=temp_stl,
    )

    if not result.success:
        print(f"❌ Build failed: {result.errors}", file=sys.stderr)
        sys.exit(1)

    print(f"🖨️  Slicing on Bambu Studio (Bambu Lab P1S 0.4 nozzle)...")
    slicer = ParamacraftSlicerBridge()
    metrics = slicer.slice(temp_stl)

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
    print(f"{'STATUS':<8} | {'TEMPLATE ID':<20} | {'ENGINE':<9} | {'VOL (cm³)':<9} | {'TRIS':<7} | {'MANIFOLD':<8} | TIME")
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

    # list
    p_list = subparsers.add_parser("list", help="List all parametric templates")

    # build
    p_build = subparsers.add_parser("build", help="Build a customized 3D model")
    p_build.add_argument("--template", required=True, help="Template ID (e.g. desk_organizer)")
    p_build.add_argument("--params", help="JSON dictionary of parameter overrides")
    p_build.add_argument("--export-stl", help="Path to export STL")
    p_build.add_argument("--export-step", help="Path to export STEP")
    p_build.add_argument("--export-3mf", help="Path to export Bambu Studio 3MF")

    # slice
    p_slice = subparsers.add_parser("slice", help="Build and slice on Bambu Studio")
    p_slice.add_argument("--template", required=True, help="Template ID (e.g. desk_organizer)")
    p_slice.add_argument("--params", help="JSON dictionary of parameter overrides")

    # qa
    p_qa = subparsers.add_parser("qa", help="Run automated 3D manifold QA gate on models")
    p_qa.add_argument("--template", help="Specific template ID to test (optional)")
    p_qa.add_argument("--all", action="store_true", help="Test all catalog templates")

    # audit
    p_audit = subparsers.add_parser("audit", help="Run manufacturing performance audit on Bambu P1S")
    p_audit.add_argument("--template", required=True, help="Template ID to audit")
    p_audit.add_argument("--params", help="JSON parameter overrides")

    args = parser.parse_args()

    if args.command == "serve":
        cmd_serve(args)
    elif args.command == "bridge":
        cmd_bridge(args)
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
