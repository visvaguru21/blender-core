# Parametric CAD Guide (`build123d`)

This document provides authoring patterns, dimension binding rules, export recipes, drawing generation, and mesh-to-CAD workflows using `build123d`.

---

## 1. Setup & Fundamentals

`build123d` is an open-source, OpenCASCADE-backed (OCCT) Python library for parametric 3D CAD modeling. It operates natively in millimetres (`Unit.MM`) and outputs genuine BREP STEP geometry.

```bash
pip install build123d
```

### Authoring Rules
- **Algebra / Builder Mode:** Prefer explicit parameterized functions (`Box`, `Cylinder`, `extrude`, `revolve`, `fillet`, `chamfer`).
- **Dimension Binding:** Every dimension in `build_spec.json` MUST map to a named Python variable. Never hardcode numeric literals in geometric operations.

```python
# Dimension Binding Example
wall_thickness = spec["dimensions"]["wall_thickness"]  # 3.0 mm
inner_radius = spec["dimensions"]["inner_radius"]      # 12.5 mm
height = spec["dimensions"]["height"]                  # 45.0 mm

outer_radius = inner_radius + wall_thickness
with BuildPart() as part:
    Cylinder(radius=outer_radius, height=height)
    Cylinder(radius=inner_radius, height=height, mode=Mode.SUBTRACT)
```

---

## 2. Export Recipes (STEP, 3MF, STL)

### STEP Export (BREP)
```python
from build123d import export_step, Unit

export_step(part.part, "artifacts/output/part.step", unit=Unit.MM)
```

### 3MF Export (Print Metadata + Mesh Check)
```python
from build123d import Mesher

mesher = Mesher()
mesher.add_shape(part.part)
mesher.write("artifacts/output/part.3mf")
# Mesher automatically raises warnings if non-manifold topology is detected.
```

### STL Export
```python
from build123d import export_stl

export_stl(part.part, "artifacts/output/part.stl", linear_deflection=0.01, angular_deflection=0.1)
```

---

## 3. Automated 2D Drawing Generation (G5 Gate)

`build123d` can project 3D CAD models to 2D viewports and export vector drawings (SVG/DXF) with visible and hidden edge layers.

```python
from build123d import project_to_viewport, ExportSVG, LineType, Vector

# Define camera projection angle (Top/Front/Right view)
visible_edges, hidden_edges = project_to_viewport(
    part.part,
    viewport_origin=(100, 100, 100),
    viewport_up=(0, 0, 1)
)

exporter = ExportSVG(scale=1.0)
exporter.add_layer("Visible", line_color="black", line_width=0.35, line_type=LineType.SOLID)
exporter.add_layer("Hidden", line_color="gray", line_width=0.25, line_type=LineType.DASHED)

exporter.add_shape(visible_edges, layer="Visible")
exporter.add_shape(hidden_edges, layer="Hidden")
exporter.write("artifacts/output/drawing.svg")
```

---

## 4. Advanced Operations

### Cross-Section Inspection (`section`)
```python
from build123d import Plane, section

# Slice part along XZ plane at Y=0 to inspect internal walls and cavities
sec_shape = section(part.part, plane=Plane.XZ)
```

### Multi-Part Build Plate Packing (`pack`)
```python
from build123d import pack

# Arrange multiple components onto the Bambu Lab P1S build plate (256x256 mm)
packed_parts, bounding_box = pack([part1.part, part2.part, part3.part], padding=5.0)
```

### Primitive Detection (`detect_primitives`)
When starting from an AI-generated or organic mesh asset:
1. Load mesh into `trimesh`.
2. Segment planes, cylinders, and spheres.
3. Emit parameterized `build123d` code reconstructive primitives to rebuild a genuine BREP STEP file.
