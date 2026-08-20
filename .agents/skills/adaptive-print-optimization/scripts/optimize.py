import argparse
import json
import os
import sys

# Ensure repository root is in sys.path
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from tools.print_opt.pipeline import PrintOptimizerPipeline


def main():
    parser = argparse.ArgumentParser(description="End-to-end adaptive print optimizer for Bambu Lab P1S.")
    parser.add_argument("mesh_path", help="Path to input STL or 3MF file")
    parser.add_argument("--outdir", "-o", required=True, help="Directory to store task artifacts")
    parser.add_argument("--profile", "-p", help="Optimization profile (functional-structural, decorative-display, etc.)")
    parser.add_argument("--max-time", type=float, help="Max print time constraint in seconds")
    parser.add_argument("--max-filament", type=float, help="Max filament weight constraint in grams")
    args = parser.parse_args()

    if not os.path.exists(args.mesh_path):
        print(f"Error: Input mesh not found: {args.mesh_path}", file=sys.stderr)
        sys.exit(1)

    budget = {}
    if args.max_time:
        budget["max_time_s"] = args.max_time
    if args.max_filament:
        budget["max_filament_g"] = args.max_filament

    pipeline = PrintOptimizerPipeline()
    report = pipeline.run_optimization(
        input_mesh_path=args.mesh_path,
        output_dir=args.outdir,
        intent_override=args.profile,
        budget=budget
    )

    print(json.dumps(report, indent=2, default=str))
    sys.exit(0 if report.get("status") == "PASS" else 1)


if __name__ == "__main__":
    main()
