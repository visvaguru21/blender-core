# Nameplate Generation Workflow Example

This example demonstrates the transition from User Input -> JSON Spec -> Blender Python Execution.

## 1. User Input
"I need a 200x80mm nameplate that says JOHN with rounded borders and mounting holes. Make it out of PLA."

## 2. LLM Generated JSON Specification
```json
{
  "product": "Nameplate",
  "dimensions": {
    "length": 200,
    "width": 80,
    "height": 8
  },
  "material": "PLA",
  "printer_constraints": {
    "type": "FDM",
    "printer": "Bambu A1",
    "supports": false
  },
  "manufacturing_constraints": {
    "print_orientation": "Flat on bed"
  },
  "style": {
    "border": "Rounded",
    "bevel": 1.0,
    "color": "Black"
  },
  "geometry_features": [
    {"type": "base_plate"},
    {"type": "extruded_text"},
    {"type": "mounting_holes", "count": 2}
  ],
  "text": {
    "content": "John",
    "font": "Montserrat"
  }
}
```

## 3. Blender Output Generation (Execution Engine)
The deterministic execution engine reads the above JSON and calls the internal Blender Toolkit tools:
- `create_base_plate(200, 80, 8, border='rounded', bevel=1.0)`
- `create_text("John", font="Montserrat")`
- `add_mounting_holes(count=2)`
- `boolean_union()`
- `validate_geometry()`
- `export_stl("nameplate_John.stl")`
