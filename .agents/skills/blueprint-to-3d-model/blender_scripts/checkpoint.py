"""Save a unique copy without overwriting or changing the active project path."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from uuid import uuid4

import bpy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = outdir / f"checkpoint-{stamp}-{uuid4().hex[:8]}.blend"
    original = bpy.data.filepath
    result = bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True)
    if "FINISHED" not in result or not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError("Checkpoint did not produce a nonempty blend file")
    if bpy.data.filepath != original:
        raise RuntimeError("Checkpoint unexpectedly changed the active project path")
    print(json.dumps({"status": "PASS", "checkpoint": str(path), "source": original}))


if __name__ == "__main__":
    main()
