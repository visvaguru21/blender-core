"""Run with python -m blender_core.print_assembly --help."""

import argparse
import json
from pathlib import Path

from .workflow import prepare, export_approved, evaluate_slices
from .search import search, coupon
from .threemf import read_solids
from .profiles import resolve_profile


def main():
    parser = argparse.ArgumentParser(description="Preview-first printable assembly planning")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "search", "coupon"):
        p = sub.add_parser(command)
        p.add_argument("spec", type=Path)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--blender", default="/Applications/Blender.app/Contents/MacOS/Blender")
        if command == "search":
            p.add_argument("--profiles", type=Path)
            p.add_argument("--max-candidates", type=int, default=3)
    p = sub.add_parser("inspect-3mf")
    p.add_argument("source", type=Path)
    p = sub.add_parser("slice")
    p.add_argument("review", type=Path)
    p.add_argument("--profiles", type=Path, required=True)
    p = sub.add_parser("export")
    p.add_argument("review", type=Path)
    p.add_argument("--approve", required=True, help="Current approval_id from the reviewed manifest")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("profiles", help="Resolve installed P1S/PLA profiles for local comparison")
    p.add_argument("--root", type=Path, default=Path("/Applications/BambuStudio.app/Contents/Resources/profiles/BBL"))
    p.add_argument("--machine", default="Bambu Lab P1S 0.4 nozzle")
    p.add_argument("--process", default="0.20mm Standard @BBL X1C")
    p.add_argument("--filament", default="Bambu PLA Basic @BBL P1S 0.4 nozzle")
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command in {"prepare", "search", "coupon"}:
            raw = json.loads(args.spec.read_text())
            kwargs = dict(base_dir=args.spec.resolve().parent, blender_executable=args.blender)
            if args.command == "search":
                kwargs.update(profiles=json.loads(args.profiles.read_text()) if args.profiles else None, max_candidates=args.max_candidates)
            result = {"prepare": prepare, "search": search, "coupon": coupon}[args.command](raw, args.out, **kwargs)
            print(json.dumps({k: result[k] for k in ("status", "approval_id", "preview_path", "selected_review_path", "decision") if k in result}, indent=2))
        elif args.command == "inspect-3mf":
            result = [dict(index=i, name=s["name"], color=s["color"], dimensions_mm=s["mesh"].extents.tolist()) for i, s in enumerate(read_solids(args.source), 1)]
            print(json.dumps(result, indent=2))
        elif args.command == "slice":
            result = evaluate_slices(args.review, json.loads(args.profiles.read_text()))
            print(json.dumps(dict(approval_id=result["approval_id"], comparison=result["slicer_comparison"]), indent=2))
        elif args.command == "profiles":
            profiles = {kind: resolve_profile(args.root, kind, getattr(args, kind)) for kind in ("machine", "process", "filament")}
            profiles["process"]["enable_support"] = "1"
            with args.out.open("x") as stream:
                json.dump(profiles, stream, indent=2)
            print(json.dumps(dict(path=str(args.out.resolve()), note="Review bed, support and quality settings before comparison")))
        else:
            result = export_approved(args.review, args.approve, args.out)
            print(json.dumps(dict(status=result["status"], output_dir=str(args.out.resolve())), indent=2))
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
