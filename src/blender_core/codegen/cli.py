"""CLI: python -m blender_core.codegen --spec part.json --all --out out/"""
import argparse
import json
from .registry import generate, generate_to_dir, list_backends

def main(argv=None):
    parser=argparse.ArgumentParser(description="Phase D multi-backend CAD generator")
    parser.add_argument("--spec",required=True); parser.add_argument("--backend",choices=list_backends()); parser.add_argument("--all",action="store_true"); parser.add_argument("--out"); parser.add_argument("--no-validate",action="store_true")
    args=parser.parse_args(argv)
    with open(args.spec,encoding="utf-8") as f: spec=json.load(f)
    if args.out:
        print("\n".join(generate_to_dir(spec,args.out,args.backend,args.all,not args.no_validate))); return 0
    if args.all:
        for backend in list_backends(): print(generate(spec,backend,not args.no_validate).source)
    else: print(generate(spec,args.backend,not args.no_validate).source)
    return 0
