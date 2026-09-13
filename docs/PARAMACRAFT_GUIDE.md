# 🎨 ParamaCraft Studio: MakerLab Parametric Customizer & Slicer Suite

> **Out of scope:** ParamaCraft is retained as historical/experimental code and
> is not a supported product workflow. The active path is Blender MCP; see
> [Supported Scope](SCOPE.md).

> **MakerWorld MakerLab ParamaCraft Workflow for `blender-core`**  
> An interactive visual 3D design environment that brings the power of **MakerWorld MakerLab ParamaCraft** into a high-performance local studio. Customize models with sliders, preview in real-time WebGL 3D, verify manifold quality, export print-ready Bambu Studio 3MF packages, and run headless slicing benchmarks on your **Bambu Lab P1S**.

---

## 🌟 Key Capabilities

1. **Interactive Web Studio (`http://localhost:8766`)**:
   - Dynamic parameter sidebar automatically constructed from OpenSCAD comments and build123d schemas.
   - Real-time Three.js WebGL 3D viewport with OrbitControls, Bambu Lab P1S 256×256 mm build plate, and studio lighting.
   - Dual Modes: **Customizer Mode** (visual slider interface) and **Editor Mode (`/edit`)** (in-browser script editor & catalog manager).

2. **Unified Generative CAD Engine**:
   - Executes both **OpenSCAD** (`.scad`) and **Python build123d** (`.py`) parametric models.
   - Automatic debounced background regeneration (<250ms for OpenSCAD, ~1.5s for complex build123d BREP lofts).

3. **Automated Manifold QA Gate**:
   - Verifies watertightness, non-manifold edges, volume in $cm^3$, triangle count, and dimensions against the **Bambu Lab P1S 256×256×256 mm envelope**.

4. **1-Click Bambu Lab P1S 3MF Project Exporter**:
   - Packages meshes directly into compliant Bambu Studio 3MF archives pre-configured with 0.4mm nozzle profiles, layer heights, and gyroid infill.

5. **Headless Bambu Studio Slicing Verification**:
   - Invokes Bambu Studio in the background to calculate exact **print time (hours/minutes)**, **filament weight (grams)**, **meters**, **layer count**, **cost estimate**, and **overhang warnings**.

---

## 🚀 Quickstart

### 1. Launching the Web Studio
```bash
python3 scripts/paramacraft.py serve --port 8766
```
Open your browser to:
👉 **`http://localhost:8766`**

---

### 2. Command Line Interface (CLI)

#### List all registered templates:
```bash
python3 scripts/paramacraft.py list
```

#### Build a customized model headlessly:
```bash
python3 scripts/paramacraft.py build \
  --template desk_organizer \
  --params '{"compartments_x": 3, "compartments_y": 2, "height": 45.0}' \
  --export-stl artifacts/organizer.stl \
  --export-3mf artifacts/organizer.3mf
```

#### Run headless slicing benchmark on Bambu Lab P1S:
```bash
python3 scripts/paramacraft.py slice \
  --template desk_organizer \
  --params '{"compartments_x": 2, "compartments_y": 2, "height": 35.0}'
```

---

## 📚 Built-in Template Catalog (21 Models Across 7 Categories)

| Category | Template ID | Name | Engine | Key Parameters |
| :--- | :--- | :--- | :--- | :--- |
| **Organizers & Storage** | `gridfinity_bin` | Gridfinity Modular Storage Bin | OpenSCAD | `grid_x`, `grid_y`, `grid_z`, `compartments_x`, `has_scoop`, `magnet_holes` |
| | `desk_organizer` | Modular Grid Desk Organizer | OpenSCAD | `compartments_x`, `compartments_y`, `comp_width`, `height`, `wall_thickness`, `stackable_lip` |
| | `rugged_box` | Parametric Rugged Storage Box | OpenSCAD | `inner_length`, `inner_width`, `base_depth`, `dividers_x`, `has_gasket_channel`, `latch_count` |
| | `snap_box` | Precision Snap-Fit Enclosure | build123d | `inner_length`, `inner_width`, `inner_height`, `wall_thickness`, `corner_radius`, `lip_height` |
| | `threaded_container`| Knurled Threaded Container / Jar | build123d | `outer_radius`, `container_height`, `wall_thickness`, `knurl_grip` |
| | `battery_dispenser` | Parametric Battery Caddy | OpenSCAD | `battery_type` (AA/AAA/18650), `rows`, `cols`, `wall_thickness`, `finger_notches` |
| | `honeycomb_tile` | Modular Honeycomb Peg Tile | build123d | `hex_radius`, `wall_thickness`, `grid_rows`, `grid_cols`, `tile_depth`, `has_mount_holes` |
| **Functional & Mechanical** | `spur_gear` | Involute Spur Gear & Pinion | build123d | `teeth_count`, `module_pitch`, `gear_thickness`, `bore_diameter`, `has_keyway`, `has_spokes` |
| | `mechanical_bracket`| Reinforced 90° L-Bracket | build123d | `arm_length_a`, `arm_length_b`, `bracket_width`, `thickness`, `hole_diameter`, `has_gusset` |
| **Tools & Utilities** | `hex_bit_holder` | Modular 1/4" Hex Bit Holder Tray | OpenSCAD | `rows`, `cols`, `bit_spacing`, `tilt_angle`, `magnet_dia`, `socket_depth` |
| | `caliper_stand` | Precision Digital Caliper Desk Stand | OpenSCAD | `beam_width`, `beam_thickness`, `slot_depth`, `lean_angle`, `has_battery_slots` |
| | `parametric_funnel` | Precision Funnel with Air Vents | build123d | `top_diameter`, `spout_diameter`, `cone_height`, `spout_length`, `wall_thickness`, `has_vent_ribs` |
| **Gadgets & Accessories** | `phone_stand` | Ergonomic Phone & Tablet Stand | OpenSCAD | `stand_width`, `stand_height`, `tilt_angle`, `slot_depth`, `cable_cutout`, `cable_width` |
| | `cable_clip` | Desk Cable Clip & Organizer | OpenSCAD | `cable_diameter`, `clip_count`, `snap_gap`, `mounting_type` (screw/adhesive), `clip_depth` |
| | `sd_card_case` | Pocket SD & MicroSD Card Wallet | OpenSCAD | `sd_slots`, `micro_sd_slots`, `case_thickness`, `has_lanyard_loop` |
| | `wire_duct` | Slotted Cable Duct & Wire Raceway | OpenSCAD | `duct_length`, `duct_width`, `duct_height`, `slot_width`, `slot_pitch`, `part` |
| **Home & Decor** | `measuring_scoop` | Calibrated Measuring Scoop | OpenSCAD | `scoop_volume_ml`, `bowl_shape`, `handle_length`, `handle_angle`, `has_pour_spout` |
| | `parametric_vase` | Parametric Twist Vase & Planter | build123d | `height`, `base_radius`, `top_radius`, `twist_angle`, `rib_count`, `rib_depth`, `wall_thickness` |
| | `geometric_coaster` | Geometric Drink Coaster & Spill Trap | OpenSCAD | `coaster_diameter`, `rim_width`, `pattern_type` (hex/rings/rays), `groove_depth`, `base_thickness` |
| **Personalized & Gifts** | `custom_keychain` | Personalized Name Keychain & Tag | OpenSCAD | `tag_text`, `font_size`, `text_height`, `base_thickness`, `hole_diameter`, `hole_position` |
| **3D Printer Accessories**| `spool_adapter` | Filament Spool Hub Adapter | build123d | `spool_inner_dia`, `holder_outer_dia`, `adapter_width`, `flange_dia`, `flange_thickness`, `rib_count` |

---

## ✍️ Creating & Authoring New Templates

You can write new templates directly in the Web UI by clicking **Editor (`/edit`)** or placing `.scad` / `.py` files in `assets/paramacraft_templates/`.

### Writing OpenSCAD Templates
Follow the standard MakerWorld Customizer comment conventions:
```openscad
// Section Header
/* [Dimensions] */
// Width of the box in mm
box_width = 50.0; // [20:150]
// Add rounded corners
has_fillet = true;

/* [Hidden] */
$fn = 36;

cube([box_width, 40, 20]);
```

### Writing build123d Python Templates
Use `params.get('param_name', default_value)` to declare parameters and assign the final solid to `part`:
```python
from build123d import *

# Injected parameters
width = float(params.get("width", 50.0))
length = float(params.get("length", 80.0))
height = float(params.get("height", 30.0))

with BuildPart() as model:
    Box(width, length, height)

part = model.part
```

---

## 🛡️ Testing & Validation

Run the automated test suite:
```bash
python3 tests/test_paramacraft.py
```
