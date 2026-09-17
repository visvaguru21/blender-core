import argparse
import json
import sys
import os

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.orchestrator import ReconstructionOrchestrator

def main():
    parser = argparse.ArgumentParser(description="AI CAD Reconstruction Workflow CLI")
    parser.add_argument("--spec", required=True, help="Path to ReconstructionSpec JSON")
    parser.add_argument("--work-dir", default="scratch/cli_reconstruction", help="Output directory")
    parser.add_argument("--views", default="front,top,right", help="Comma-separated views to render")

    args = parser.parse_args()

    if not os.path.exists(args.spec):
        sys.stderr.write(f"Error: Specification file not found: {args.spec}\n")
        sys.exit(1)

    spec = ReconstructionSpec.from_json(args.spec)
    views = [v.strip() for v in args.views.split(",") if v.strip()]

    orchestrator = ReconstructionOrchestrator(work_dir=args.work_dir)
    report = orchestrator.run_reconstruction(spec, views=views)

    report_path = os.path.join(args.work_dir, f"{spec.spec_id}_reconstruction_report.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    print("\n=======================================================")
    print(f"RECONSTRUCTION EXECUTION COMPLETE")
    print(f"STATUS: {report['status']}")
    print(f"REPORT SAVED TO: {report_path}")
    print("=======================================================\n")

    if report["status"] not in ["accepted_against_supplied_constraints"]:
        sys.exit(2)

if __name__ == "__main__":
    main()
