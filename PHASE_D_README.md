# Phase D – Multi-Backend Code Generation

Phase D turns a Phase C `PartSpec` into CAD source for four backends.

```text
PartSpec -> validate_spec -> NormalizedPart IR -> backend emitter -> source artifact
```

## Backends

- OpenSCAD: `.scad` modules with parametric dimensions and boolean features.
- build123d: Python `BuildPart` script.
- Blender: Python `bpy` script with primitive and boolean operations.
- Fusion 360: Python script for Scripts and Add-Ins.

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
python -m pytest tests/test_codegen.py -q
```

The generator normalizes dimensions, printer settings, FDM clearances, and feature definitions. It recognizes `solid`, `bin`, and `cable_clip` shape families and handles holes, bosses, slots, ribs/gussets/snap-fit placeholders, and thread clearances.
