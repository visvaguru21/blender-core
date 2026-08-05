# OpenSCAD Template Library

Parametric `.scad` templates that can be customized via natural language prompts and rendered to STL for 3D printing.

## Directory Structure

```
templates/
├── catalog.json          # Template registry with metadata
├── examples/             # Bundled starter templates
│   ├── parametric_box.scad
│   ├── nameplate.scad
│   ├── phone_stand.scad
│   └── cable_organizer.scad
└── user/                 # User-saved templates (from MakerWorld, etc.)
```

## Adding Templates

### From MakerWorld
1. Find a parametric model on [MakerWorld](https://makerworld.com)
2. Copy the `.scad` code
3. Save it using the template manager:
   ```python
   from blender_core.openscad.template_manager import save_template
   save_template(code, "my_template", description="...", source_url="https://makerworld.com/...")
   ```

### Manually
1. Place your `.scad` file in `templates/user/`
2. Ensure it uses standard OpenSCAD Customizer syntax (magic comments)

## Customizer Syntax Reference

```openscad
/* [Section Name] */        // Groups params into UI sections
param = 10;                 // Plain number
param = 10; // [5:100]      // Slider with range
param = 10; // [0:5:100]    // Slider with step
param = "text";             // Text input
param = true;               // Checkbox
param = "a"; // [a, b, c]   // Dropdown
param = 1; // [1:Small, 2:Medium, 3:Large]  // Labeled dropdown
/* [Hidden] */              // Hides following params from UI
```
