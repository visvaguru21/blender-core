# Phase D – Multi-Backend Code Generation

Phase D turns a Phase C `PartSpec` into CAD source for four backends and can export STL.

```text
PartSpec -> validate_spec -> NormalizedPart IR -> backend emitter -> source artifact -> (optional) STL
```

## Backends

- **OpenSCAD**: `.scad` modules with parametric dimensions and boolean features.
- **build123d**: Python `BuildPart` script.
- **Blender**: Python `bpy` script with primitive and boolean operations.
- **Fusion 360**: Python script for Scripts and Add-Ins.

## Getting Started

```bash
# 1. Create a task
python scripts/cad.py new my-part

# 2. Create or copy a spec
python scripts/cad.py wizard --save specs/my-part.json
# or
# cp examples/desk-bin-001.json artifacts/my-part/part_spec.json

# 3. Validate spec
python scripts/cad.py spec my-part --spec-json artifacts/my-part/part_spec.json

# 4. Generate all backends
python scripts/cad.py generate my-part --all

# 5. Export STL (OpenSCAD, build123d, or Blender)
python scripts/cad.py export-stl my-part --backend openscad

# 6. Package sources + STL
python scripts/zip_artifacts.py --task-dir artifacts/my-part --out artifacts/my-part.zip
```

## API

```python
from blender_core.codegen import generate, generate_to_dir

artifact = generate(spec, backend="openscad")
paths = generate_to_dir(spec, "artifacts/part/src", all_backends=True)
```

## CLI

```bash
python -m blender_core.codegen --spec part.json --backend openscad
python -m blender_core.codegen --spec part.json --all --out artifacts/part/src
python scripts/compile_scad_to_stl.py --scad artifacts/part/src/part.scad --out artifacts/part/model.stl
python scripts/run_build123d.py --script artifacts/part/src/part_build123d.py --out artifacts/part/model.stl
python scripts/run_blender_to_stl.py --script artifacts/part/src/part_blender.py --out artifacts/part/model.stl
python scripts/zip_artifacts.py --task-dir artifacts/part --out artifacts/part.zip
python -m pytest tests/test_codegen.py -q
```

The generator normalizes dimensions, printer settings, FDM clearances, and feature definitions. It recognizes `solid`, `bin`, and `cable_clip` shape families and handles holes, bosses, slots, ribs/gussets/snap-fit placeholders, and thread clearances.

## Example

```bash
python scripts/cad.py new desk-bin-001
cp examples/desk-bin-001.json artifacts/desk-bin-001/part_spec.json
python scripts/cad.py spec desk-bin-001 --spec-json artifacts/desk-bin-001/part_spec.json
python scripts/cad.py generate desk-bin-001 --all
python scripts/cad.py export-stl desk-bin-001 --backend openscad
python scripts/zip_artifacts.py --task-dir artifacts/desk-bin-001 --out artifacts/desk-bin-001.zip
```
