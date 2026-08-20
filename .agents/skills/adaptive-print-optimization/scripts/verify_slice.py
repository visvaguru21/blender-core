import argparse
import json
import os
import sys

# Ensure repository root is in sys.path
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from tools.print_opt.verify.slice_cli import run_headless_slice
from tools.print_opt.verify.compare import compare_slice_runs


def main():
    parser = argparse.ArgumentParser(description="Headless BambuStudio slice verification and delta comparison.")
    parser.add_argument("baseline_3mf", help="Path to baseline.3mf")
    parser.add_argument("optimized_3mf", help="Path to optimized.3mf")
    parser.add_argument("--outdir", "-o", help="Optional output directory for slice data")
    parser.add_argument("--max-time", type=float, help="Max allowed time constraint in seconds")
    parser.add_argument("--max-filament", type=float, help="Max allowed filament constraint in grams")
    args = parser.parse_args()

    outdir = args.outdir or os.path.dirname(os.path.abspath(args.optimized_3mf))
    slice_base_dir = os.path.join(outdir, "slice_baseline")
    slice_opt_dir = os.path.join(outdir, "slice_optimized")

    base_res = run_headless_slice(args.baseline_3mf, output_dir=slice_base_dir)
    opt_res = run_headless_slice(args.optimized_3mf, output_dir=slice_opt_dir)

    if base_res.get("status") != "PASS":
        # Fallback with default profiles
        base_res = run_headless_slice(args.baseline_3mf, output_dir=slice_base_dir, load_defaults=True)
        opt_res = run_headless_slice(args.optimized_3mf, output_dir=slice_opt_dir, load_defaults=True)

    budget = {}
    if args.max_time:
        budget["max_time_s"] = args.max_time
    if args.max_filament:
        budget["max_filament_g"] = args.max_filament

    delta_report = compare_slice_runs(base_res, opt_res, budget=budget)
    print(json.dumps(delta_report, indent=2))


if __name__ == "__main__":
    main()
