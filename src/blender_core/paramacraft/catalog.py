"""
Template Catalog Manager for ParamaCraft.
Maintains built-in and user-defined parametric templates and their parameter schemas.
"""

import os
import re
from typing import Dict, List, Optional
from blender_core.paramacraft.models import (
    TemplateMetadata,
    TemplateEngine,
    ParameterDefinition,
    ParameterType,
)
from blender_core.openscad.openscad_parser import parse_scad

BUILTIN_TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")
USER_TEMPLATES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "assets",
    "paramacraft_templates",
)


class TemplateCatalog:
    """Catalog of all built-in and custom parametric templates."""

    def __init__(self, user_dir: Optional[str] = None):
        self.builtin_dir = BUILTIN_TEMPLATES_DIR
        self.user_dir = user_dir or USER_TEMPLATES_DIR
        os.makedirs(self.user_dir, exist_ok=True)
        self._cache: Dict[str, TemplateMetadata] = {}
        self.refresh()

    def refresh(self):
        """Scans directories and rebuilds template catalog."""
        self._cache = {}
        self._load_builtins()
        self._load_user_templates()

    def list_templates(self) -> List[TemplateMetadata]:
        """Returns all registered templates."""
        return list(self._cache.values())

    def get_template(self, template_id: str) -> Optional[TemplateMetadata]:
        """Finds template by ID."""
        return self._cache.get(template_id)

    def get_template_source_path(self, template_id: str) -> Optional[str]:
        """Returns absolute path to template script file."""
        tmpl = self.get_template(template_id)
        if not tmpl:
            return None

        # Check builtin
        p = os.path.join(self.builtin_dir, tmpl.filename)
        if os.path.exists(p):
            return p

        # Check user dir
        p = os.path.join(self.user_dir, tmpl.filename)
        if os.path.exists(p):
            return p

        return None

    def save_template(
        self,
        template_id: str,
        name: str,
        engine: str,
        code: str,
        description: str = "",
        category: str = "Custom",
        tags: Optional[List[str]] = None,
    ) -> TemplateMetadata:
        """Saves a new or modified template to the user catalog."""
        tags = tags or ["custom", "paramacraft"]
        ext = ".scad" if engine.lower() == "openscad" else ".py"
        filename = f"{template_id}{ext}"
        filepath = os.path.join(self.user_dir, filename)

        with open(filepath, "w") as f:
            f.write(code)

        # Parse parameters
        if engine.lower() == "openscad":
            meta = self._parse_scad_template(
                template_id, name, filename, code, description, category, tags
            )
        else:
            meta = self._parse_python_template(
                template_id, name, filename, code, description, category, tags
            )

        self._cache[template_id] = meta
        return meta

    def _load_builtins(self):
        """Registers built-in templates."""
        # 1. Desk Organizer (OpenSCAD)
        org_path = os.path.join(self.builtin_dir, "desk_organizer.scad")
        if os.path.exists(org_path):
            with open(org_path, "r") as f:
                code = f.read()
            self._cache["desk_organizer"] = self._parse_scad_template(
                template_id="desk_organizer",
                name="Modular Grid Desk Organizer",
                filename="desk_organizer.scad",
                code=code,
                description="Customizable modular drawer & desk organizer tray with stackable rim.",
                category="Organizers & Storage",
                tags=["desk", "organizer", "grid", "storage", "stackable"],
            )

        # 2. Parametric Vase (build123d)
        vase_path = os.path.join(self.builtin_dir, "parametric_vase.py")
        if os.path.exists(vase_path):
            with open(vase_path, "r") as f:
                code = f.read()
            self._cache["parametric_vase"] = TemplateMetadata(
                id="parametric_vase",
                name="Parametric Twist Vase & Planter",
                description="Organic twisting vase with customizable ribs, top flare, and wall thickness.",
                category="Home & Decor",
                tags=["vase", "planter", "twist", "organic", "decor"],
                author="Paramacraft Studio",
                engine=TemplateEngine.BUILD123D,
                filename="parametric_vase.py",
                sections=["Dimensions", "Twist & Ribs", "Shell & Walls"],
                parameters=[
                    ParameterDefinition(
                        name="height",
                        type=ParameterType.SLIDER,
                        default=90.0,
                        min_value=30.0,
                        max_value=220.0,
                        step=1.0,
                        unit="mm",
                        description="Total height of vase",
                        section="Dimensions",
                    ),
                    ParameterDefinition(
                        name="base_radius",
                        type=ParameterType.SLIDER,
                        default=30.0,
                        min_value=15.0,
                        max_value=80.0,
                        step=1.0,
                        unit="mm",
                        description="Bottom base radius",
                        section="Dimensions",
                    ),
                    ParameterDefinition(
                        name="top_radius",
                        type=ParameterType.SLIDER,
                        default=40.0,
                        min_value=15.0,
                        max_value=90.0,
                        step=1.0,
                        unit="mm",
                        description="Top mouth radius",
                        section="Dimensions",
                    ),
                    ParameterDefinition(
                        name="twist_angle",
                        type=ParameterType.SLIDER,
                        default=45.0,
                        min_value=0.0,
                        max_value=360.0,
                        step=5.0,
                        unit="deg",
                        description="Total spiral twist angle",
                        section="Twist & Ribs",
                    ),
                    ParameterDefinition(
                        name="rib_count",
                        type=ParameterType.SLIDER,
                        default=8,
                        min_value=3,
                        max_value=20,
                        step=1,
                        unit="",
                        description="Number of vertical wave ribs",
                        section="Twist & Ribs",
                    ),
                    ParameterDefinition(
                        name="rib_depth",
                        type=ParameterType.SLIDER,
                        default=3.5,
                        min_value=0.0,
                        max_value=12.0,
                        step=0.5,
                        unit="mm",
                        description="Depth of wave crests",
                        section="Twist & Ribs",
                    ),
                    ParameterDefinition(
                        name="wall_thickness",
                        type=ParameterType.SLIDER,
                        default=2.4,
                        min_value=1.2,
                        max_value=5.0,
                        step=0.2,
                        unit="mm",
                        description="Side shell wall thickness",
                        section="Shell & Walls",
                    ),
                    ParameterDefinition(
                        name="bottom_thickness",
                        type=ParameterType.SLIDER,
                        default=3.0,
                        min_value=1.6,
                        max_value=6.0,
                        step=0.2,
                        unit="mm",
                        description="Solid floor thickness",
                        section="Shell & Walls",
                    ),
                ],
            )

        # 3. Phone Stand (OpenSCAD)
        stand_path = os.path.join(self.builtin_dir, "phone_stand.scad")
        if os.path.exists(stand_path):
            with open(stand_path, "r") as f:
                code = f.read()
            self._cache["phone_stand"] = self._parse_scad_template(
                template_id="phone_stand",
                name="Ergonomic Phone & Tablet Stand",
                filename="phone_stand.scad",
                code=code,
                description="Desk stand with adjustable viewing angle and charging cable pass-through.",
                category="Gadgets & Accessories",
                tags=["phone", "stand", "tablet", "desk", "charging"],
            )

        # 4. Snap Box (build123d)
        box_path = os.path.join(self.builtin_dir, "snap_box.py")
        if os.path.exists(box_path):
            self._cache["snap_box"] = TemplateMetadata(
                id="snap_box",
                name="Precision Snap-Fit Enclosure",
                description="Watertight container with rounded corners and friction-fit lid rim.",
                category="Organizers & Storage",
                tags=["box", "enclosure", "snap-fit", "container"],
                author="Paramacraft Studio",
                engine=TemplateEngine.BUILD123D,
                filename="snap_box.py",
                sections=["Dimensions", "Wall & Tolerance"],
                parameters=[
                    ParameterDefinition(
                        name="inner_length",
                        type=ParameterType.SLIDER,
                        default=60.0,
                        min_value=20.0,
                        max_value=180.0,
                        step=1.0,
                        unit="mm",
                        description="Inner compartment length",
                        section="Dimensions",
                    ),
                    ParameterDefinition(
                        name="inner_width",
                        type=ParameterType.SLIDER,
                        default=40.0,
                        min_value=20.0,
                        max_value=180.0,
                        step=1.0,
                        unit="mm",
                        description="Inner compartment width",
                        section="Dimensions",
                    ),
                    ParameterDefinition(
                        name="inner_height",
                        type=ParameterType.SLIDER,
                        default=25.0,
                        min_value=10.0,
                        max_value=120.0,
                        step=1.0,
                        unit="mm",
                        description="Inner height depth",
                        section="Dimensions",
                    ),
                    ParameterDefinition(
                        name="wall_thickness",
                        type=ParameterType.SLIDER,
                        default=2.0,
                        min_value=1.2,
                        max_value=5.0,
                        step=0.2,
                        unit="mm",
                        description="Perimeter wall thickness",
                        section="Wall & Tolerance",
                    ),
                    ParameterDefinition(
                        name="corner_radius",
                        type=ParameterType.SLIDER,
                        default=3.0,
                        min_value=0.0,
                        max_value=10.0,
                        step=0.5,
                        unit="mm",
                        description="Outer corner rounding",
                        section="Wall & Tolerance",
                    ),
                    ParameterDefinition(
                        name="lip_height",
                        type=ParameterType.SLIDER,
                        default=3.0,
                        min_value=1.5,
                        max_value=8.0,
                        step=0.5,
                        unit="mm",
                        description="Lid mating rim height",
                        section="Wall & Tolerance",
                    ),
                ],
            )

        # 5. Custom Keychain (OpenSCAD)
        kc_path = os.path.join(self.builtin_dir, "custom_keychain.scad")
        if os.path.exists(kc_path):
            with open(kc_path, "r") as f:
                code = f.read()
            self._cache["custom_keychain"] = self._parse_scad_template(
                template_id="custom_keychain",
                name="Personalized Name Keychain & Bag Tag",
                filename="custom_keychain.scad",
                code=code,
                description="Custom name tag with 3D embossed typography and keyring attachment.",
                category="Personalized & Gifts",
                tags=["keychain", "tag", "name", "text", "gift"],
            )

        # 6. Threaded Container (build123d)
        tc_path = os.path.join(self.builtin_dir, "threaded_container.py")
        if os.path.exists(tc_path):
            self._cache["threaded_container"] = TemplateMetadata(
                id="threaded_container",
                name="Knurled Threaded Container / Pill Jar",
                description="Cylindrical container with textured knurled grip and threaded neck.",
                category="Organizers & Storage",
                tags=["jar", "container", "threaded", "knurled", "storage"],
                author="Paramacraft Studio",
                engine=TemplateEngine.BUILD123D,
                filename="threaded_container.py",
                sections=["Dimensions", "Grip & Thread"],
                parameters=[
                    ParameterDefinition(
                        name="outer_radius",
                        type=ParameterType.SLIDER,
                        default=24.0,
                        min_value=10.0,
                        max_value=70.0,
                        step=1.0,
                        unit="mm",
                        description="Outer body radius",
                        section="Dimensions",
                    ),
                    ParameterDefinition(
                        name="container_height",
                        type=ParameterType.SLIDER,
                        default=35.0,
                        min_value=15.0,
                        max_value=120.0,
                        step=1.0,
                        unit="mm",
                        description="Total jar body height",
                        section="Dimensions",
                    ),
                    ParameterDefinition(
                        name="wall_thickness",
                        type=ParameterType.SLIDER,
                        default=2.2,
                        min_value=1.4,
                        max_value=5.0,
                        step=0.2,
                        unit="mm",
                        description="Container wall thickness",
                        section="Dimensions",
                    ),
                    ParameterDefinition(
                        name="knurl_grip",
                        type=ParameterType.BOOLEAN,
                        default=True,
                        description="Add textured knurled grip ridges",
                        section="Grip & Thread",
                    ),
                ],
            )

        # 7. Reinforced L-Bracket (build123d)
        brk_path = os.path.join(self.builtin_dir, "mechanical_bracket.py")
        if os.path.exists(brk_path):
            self._cache["mechanical_bracket"] = TemplateMetadata(
                id="mechanical_bracket",
                name="Reinforced 90° Mechanical L-Bracket",
                description="Structural angle bracket with center reinforcement gusset and screw holes.",
                category="Functional & Mechanical",
                tags=["bracket", "mechanical", "structural", "gusset", "hardware"],
                author="Paramacraft Studio",
                engine=TemplateEngine.BUILD123D,
                filename="mechanical_bracket.py",
                sections=["Arm Dimensions", "Mounting & Gusset"],
                parameters=[
                    ParameterDefinition(
                        name="arm_length_a",
                        type=ParameterType.SLIDER,
                        default=45.0,
                        min_value=20.0,
                        max_value=120.0,
                        step=1.0,
                        unit="mm",
                        description="Length of Arm A",
                        section="Arm Dimensions",
                    ),
                    ParameterDefinition(
                        name="arm_length_b",
                        type=ParameterType.SLIDER,
                        default=45.0,
                        min_value=20.0,
                        max_value=120.0,
                        step=1.0,
                        unit="mm",
                        description="Length of Arm B",
                        section="Arm Dimensions",
                    ),
                    ParameterDefinition(
                        name="bracket_width",
                        type=ParameterType.SLIDER,
                        default=28.0,
                        min_value=15.0,
                        max_value=80.0,
                        step=1.0,
                        unit="mm",
                        description="Total bracket extrusion width",
                        section="Arm Dimensions",
                    ),
                    ParameterDefinition(
                        name="thickness",
                        type=ParameterType.SLIDER,
                        default=4.0,
                        min_value=2.0,
                        max_value=8.0,
                        step=0.5,
                        unit="mm",
                        description="Solid plate thickness",
                        section="Arm Dimensions",
                    ),
                    ParameterDefinition(
                        name="hole_diameter",
                        type=ParameterType.SLIDER,
                        default=4.5,
                        min_value=2.5,
                        max_value=8.0,
                        step=0.5,
                        unit="mm",
                        description="Screw hole diameter (M3=3.5, M4=4.5, M5=5.5)",
                        section="Mounting & Gusset",
                    ),
                    ParameterDefinition(
                        name="has_gusset",
                        type=ParameterType.BOOLEAN,
                        default=True,
                        description="Add central 45° reinforcing triangular rib",
                        section="Mounting & Gusset",
                    ),
                ],
            )

        # 8. Gridfinity Modular Storage Bin (OpenSCAD)
        gf_path = os.path.join(self.builtin_dir, "gridfinity_bin.scad")
        if os.path.exists(gf_path):
            with open(gf_path, "r") as f:
                code = f.read()
            self._cache["gridfinity_bin"] = self._parse_scad_template(
                template_id="gridfinity_bin",
                name="Gridfinity Modular Storage Bin",
                filename="gridfinity_bin.scad",
                code=code,
                description="Standard 42mm modular grid storage system with stacking lip, compartments, and magnet holes.",
                category="Organizers & Storage",
                tags=["gridfinity", "storage", "modular", "bin", "tray", "magnets"],
            )

        # 9. Involute Spur Gear (build123d)
        gear_path = os.path.join(self.builtin_dir, "spur_gear.py")
        if os.path.exists(gear_path):
            self._cache["spur_gear"] = TemplateMetadata(
                id="spur_gear",
                name="Parametric Involute Spur Gear & Pinion",
                description="Precision mechanical gear with customizable tooth count, module pitch, bore, keyway, and spokes.",
                category="Functional & Mechanical",
                tags=[
                    "gear",
                    "pinion",
                    "spur",
                    "mechanical",
                    "transmission",
                    "robotics",
                ],
                author="Paramacraft Studio",
                engine=TemplateEngine.BUILD123D,
                filename="spur_gear.py",
                sections=["Gear Teeth", "Bore & Hub", "Lightening Spokes"],
                parameters=[
                    ParameterDefinition(
                        name="teeth_count",
                        type=ParameterType.SLIDER,
                        default=24,
                        min_value=8,
                        max_value=60,
                        step=1,
                        unit="teeth",
                        description="Number of gear teeth",
                        section="Gear Teeth",
                    ),
                    ParameterDefinition(
                        name="module_pitch",
                        type=ParameterType.SLIDER,
                        default=2.0,
                        min_value=1.0,
                        max_value=5.0,
                        step=0.25,
                        unit="mm",
                        description="Tooth module pitch (size)",
                        section="Gear Teeth",
                    ),
                    ParameterDefinition(
                        name="gear_thickness",
                        type=ParameterType.SLIDER,
                        default=8.0,
                        min_value=3.0,
                        max_value=25.0,
                        step=1.0,
                        unit="mm",
                        description="Gear face width / thickness",
                        section="Gear Teeth",
                    ),
                    ParameterDefinition(
                        name="bore_diameter",
                        type=ParameterType.SLIDER,
                        default=8.0,
                        min_value=3.0,
                        max_value=20.0,
                        step=0.5,
                        unit="mm",
                        description="Center shaft bore diameter",
                        section="Bore & Hub",
                    ),
                    ParameterDefinition(
                        name="has_keyway",
                        type=ParameterType.BOOLEAN,
                        default=True,
                        description="Include shaft keyway notch",
                        section="Bore & Hub",
                    ),
                    ParameterDefinition(
                        name="has_spokes",
                        type=ParameterType.BOOLEAN,
                        default=True,
                        description="Add circular lightening spoke cutouts",
                        section="Lightening Spokes",
                    ),
                ],
            )

        # 10. Cable Clip & Organizer (OpenSCAD)
        cc_path = os.path.join(self.builtin_dir, "cable_clip.scad")
        if os.path.exists(cc_path):
            with open(cc_path, "r") as f:
                code = f.read()
            self._cache["cable_clip"] = self._parse_scad_template(
                template_id="cable_clip",
                name="Desk Cable Clip & Wire Organizer",
                filename="cable_clip.scad",
                code=code,
                description="Flexible snap-fit desk cable organizer with multiple slots and screw/adhesive mounting options.",
                category="Gadgets & Accessories",
                tags=["cable", "clip", "wire", "desk", "cord", "management"],
            )

        # 11. Battery Storage Caddy (OpenSCAD)
        bat_path = os.path.join(self.builtin_dir, "battery_dispenser.scad")
        if os.path.exists(bat_path):
            with open(bat_path, "r") as f:
                code = f.read()
            self._cache["battery_dispenser"] = self._parse_scad_template(
                template_id="battery_dispenser",
                name="Parametric Battery Caddy (AA / AAA / 18650)",
                filename="battery_dispenser.scad",
                code=code,
                description="Compact battery organizer tray with finger extraction notches for AA, AAA, 18650, or coin cells.",
                category="Organizers & Storage",
                tags=["battery", "caddy", "dispenser", "storage", "18650", "aa"],
            )

        # 12. Parametric Precision Funnel (build123d)
        fun_path = os.path.join(self.builtin_dir, "parametric_funnel.py")
        if os.path.exists(fun_path):
            self._cache["parametric_funnel"] = TemplateMetadata(
                id="parametric_funnel",
                name="Precision Lab & Kitchen Funnel with Air Vents",
                description="Customizable cone funnel with exterior anti-airlock vent ribs and hanging loop.",
                category="Tools & Utilities",
                tags=["funnel", "kitchen", "workshop", "lab", "utility"],
                author="Paramacraft Studio",
                engine=TemplateEngine.BUILD123D,
                filename="parametric_funnel.py",
                sections=["Funnel Cone", "Spout & Vents"],
                parameters=[
                    ParameterDefinition(
                        name="top_diameter",
                        type=ParameterType.SLIDER,
                        default=75.0,
                        min_value=30.0,
                        max_value=160.0,
                        step=5.0,
                        unit="mm",
                        description="Top mouth outer diameter",
                        section="Funnel Cone",
                    ),
                    ParameterDefinition(
                        name="spout_diameter",
                        type=ParameterType.SLIDER,
                        default=12.0,
                        min_value=5.0,
                        max_value=35.0,
                        step=1.0,
                        unit="mm",
                        description="Bottom spout outer diameter",
                        section="Spout & Vents",
                    ),
                    ParameterDefinition(
                        name="cone_height",
                        type=ParameterType.SLIDER,
                        default=50.0,
                        min_value=25.0,
                        max_value=120.0,
                        step=2.0,
                        unit="mm",
                        description="Conical funnel section height",
                        section="Funnel Cone",
                    ),
                    ParameterDefinition(
                        name="spout_length",
                        type=ParameterType.SLIDER,
                        default=30.0,
                        min_value=10.0,
                        max_value=80.0,
                        step=2.0,
                        unit="mm",
                        description="Straight spout tube length",
                        section="Spout & Vents",
                    ),
                    ParameterDefinition(
                        name="wall_thickness",
                        type=ParameterType.SLIDER,
                        default=2.0,
                        min_value=1.2,
                        max_value=4.5,
                        step=0.2,
                        unit="mm",
                        description="Shell wall thickness",
                        section="Funnel Cone",
                    ),
                    ParameterDefinition(
                        name="has_vent_ribs",
                        type=ParameterType.BOOLEAN,
                        default=True,
                        description="Add exterior anti-airlock vent ridges",
                        section="Spout & Vents",
                    ),
                    ParameterDefinition(
                        name="has_hang_loop",
                        type=ParameterType.BOOLEAN,
                        default=True,
                        description="Add hanging loop to top rim",
                        section="Funnel Cone",
                    ),
                ],
            )

        # 13. Honeycomb Wall Storage Tile (build123d)
        hex_path = os.path.join(self.builtin_dir, "honeycomb_tile.py")
        if os.path.exists(hex_path):
            self._cache["honeycomb_tile"] = TemplateMetadata(
                id="honeycomb_tile",
                name="Modular Honeycomb Wall Peg Tile",
                description="Hexagonal pegboard wall tile with screw mounting holes for workshop & tool storage.",
                category="Organizers & Storage",
                tags=["honeycomb", "wall", "storage", "pegboard", "multiboard", "tile"],
                author="Paramacraft Studio",
                engine=TemplateEngine.BUILD123D,
                filename="honeycomb_tile.py",
                sections=["Hex Geometry", "Grid Array & Mounts"],
                parameters=[
                    ParameterDefinition(
                        name="hex_radius",
                        type=ParameterType.SLIDER,
                        default=14.0,
                        min_value=8.0,
                        max_value=25.0,
                        step=1.0,
                        unit="mm",
                        description="Radius of hexagonal openings",
                        section="Hex Geometry",
                    ),
                    ParameterDefinition(
                        name="wall_thickness",
                        type=ParameterType.SLIDER,
                        default=2.8,
                        min_value=1.6,
                        max_value=5.0,
                        step=0.2,
                        unit="mm",
                        description="Rib thickness between cells",
                        section="Hex Geometry",
                    ),
                    ParameterDefinition(
                        name="grid_rows",
                        type=ParameterType.SLIDER,
                        default=3,
                        min_value=2,
                        max_value=6,
                        step=1,
                        unit="rows",
                        description="Number of vertical hex rows",
                        section="Grid Array & Mounts",
                    ),
                    ParameterDefinition(
                        name="grid_cols",
                        type=ParameterType.SLIDER,
                        default=3,
                        min_value=2,
                        max_value=6,
                        step=1,
                        unit="cols",
                        description="Number of horizontal hex columns",
                        section="Grid Array & Mounts",
                    ),
                    ParameterDefinition(
                        name="tile_depth",
                        type=ParameterType.SLIDER,
                        default=8.0,
                        min_value=4.0,
                        max_value=20.0,
                        step=1.0,
                        unit="mm",
                        description="Tile depth / thickness",
                        section="Hex Geometry",
                    ),
                    ParameterDefinition(
                        name="has_mount_holes",
                        type=ParameterType.BOOLEAN,
                        default=True,
                        description="Include M4 corner mounting screw holes",
                        section="Grid Array & Mounts",
                    ),
                ],
            )

        # 14. Geometric Coaster with Spill Rim (OpenSCAD)
        coast_path = os.path.join(self.builtin_dir, "geometric_coaster.scad")
        if os.path.exists(coast_path):
            with open(coast_path, "r") as f:
                code = f.read()
            self._cache["geometric_coaster"] = self._parse_scad_template(
                template_id="geometric_coaster",
                name="Geometric Drink Coaster & Spill Trap",
                filename="geometric_coaster.scad",
                code=code,
                description="Elegant condensation coaster with raised perimeter spill rim and drainage groove patterns.",
                category="Home & Decor",
                tags=["coaster", "drink", "decor", "geometric", "hex", "spill"],
            )

        # 15. Filament Spool Hub Adapter (build123d)
        spool_path = os.path.join(self.builtin_dir, "spool_adapter.py")
        if os.path.exists(spool_path):
            self._cache["spool_adapter"] = TemplateMetadata(
                id="spool_adapter",
                name="Filament Spool Core Hub Adapter",
                description="Reducer bushing for non-standard spool inner diameters on Bambu AMS & roller holders.",
                category="3D Printer Accessories",
                tags=["spool", "adapter", "bushing", "ams", "hub", "3dprinting"],
                author="Paramacraft Studio",
                engine=TemplateEngine.BUILD123D,
                filename="spool_adapter.py",
                sections=["Spool & Spindle Dimensions", "Flange & Ribs"],
                parameters=[
                    ParameterDefinition(
                        name="spool_inner_dia",
                        type=ParameterType.SLIDER,
                        default=54.0,
                        min_value=45.0,
                        max_value=85.0,
                        step=1.0,
                        unit="mm",
                        description="Inner diameter of filament spool core",
                        section="Spool & Spindle Dimensions",
                    ),
                    ParameterDefinition(
                        name="holder_outer_dia",
                        type=ParameterType.SLIDER,
                        default=32.0,
                        min_value=20.0,
                        max_value=45.0,
                        step=1.0,
                        unit="mm",
                        description="Outer diameter of holder shaft/spindle",
                        section="Spool & Spindle Dimensions",
                    ),
                    ParameterDefinition(
                        name="adapter_width",
                        type=ParameterType.SLIDER,
                        default=25.0,
                        min_value=12.0,
                        max_value=55.0,
                        step=1.0,
                        unit="mm",
                        description="Insert width into spool",
                        section="Spool & Spindle Dimensions",
                    ),
                    ParameterDefinition(
                        name="flange_dia",
                        type=ParameterType.SLIDER,
                        default=68.0,
                        min_value=50.0,
                        max_value=95.0,
                        step=1.0,
                        unit="mm",
                        description="Outer retaining lip flange diameter",
                        section="Flange & Ribs",
                    ),
                    ParameterDefinition(
                        name="flange_thickness",
                        type=ParameterType.SLIDER,
                        default=3.0,
                        min_value=1.5,
                        max_value=6.0,
                        step=0.5,
                        unit="mm",
                        description="Flange lip thickness",
                        section="Flange & Ribs",
                    ),
                    ParameterDefinition(
                        name="rib_count",
                        type=ParameterType.SLIDER,
                        default=6,
                        min_value=3,
                        max_value=10,
                        step=1,
                        unit="ribs",
                        description="Number of material-saving radial ribs",
                        section="Flange & Ribs",
                    ),
                ],
            )

        # 16. Rugged Storage Box with Latches (OpenSCAD)
        rug_path = os.path.join(self.builtin_dir, "rugged_box.scad")
        if os.path.exists(rug_path):
            with open(rug_path, "r") as f:
                code = f.read()
            self._cache["rugged_box"] = self._parse_scad_template(
                template_id="rugged_box",
                name="Parametric Rugged Storage Box & Latch Case",
                filename="rugged_box.scad",
                code=code,
                description="Heavy-duty organizer box with snap latches, hinge pins, gasket seal channel, and internal grid dividers.",
                category="Organizers & Storage",
                tags=[
                    "rugged",
                    "box",
                    "case",
                    "latch",
                    "hinge",
                    "storage",
                    "waterproof",
                    "tool",
                ],
            )

        # 17. Hex Bit Holder Tray (OpenSCAD)
        bit_path = os.path.join(self.builtin_dir, "hex_bit_holder.scad")
        if os.path.exists(bit_path):
            with open(bit_path, "r") as f:
                code = f.read()
            self._cache["hex_bit_holder"] = self._parse_scad_template(
                template_id="hex_bit_holder",
                name='Modular 1/4" Hex Bit Holder Tray',
                filename="hex_bit_holder.scad",
                code=code,
                description="Desktop screwdriver bit caddy with customizable rows, tilt angle, and base magnet pockets.",
                category="Tools & Utilities",
                tags=[
                    "hex",
                    "bit",
                    "holder",
                    "screwdriver",
                    "tool",
                    "workshop",
                    "magnet",
                ],
            )

        # 18. Digital Caliper Stand (OpenSCAD)
        cal_path = os.path.join(self.builtin_dir, "caliper_stand.scad")
        if os.path.exists(cal_path):
            with open(cal_path, "r") as f:
                code = f.read()
            self._cache["caliper_stand"] = self._parse_scad_template(
                template_id="caliper_stand",
                name="Precision Digital Caliper Desk Stand",
                filename="caliper_stand.scad",
                code=code,
                description="Ergonomic caliper caddy with angled slot, thumbwheel clearance, and spare battery/ruler holders.",
                category="Tools & Utilities",
                tags=["caliper", "stand", "measurement", "metrology", "desk", "tool"],
            )

        # 19. Calibrated Measuring Scoop (OpenSCAD)
        scoop_path = os.path.join(self.builtin_dir, "measuring_scoop.scad")
        if os.path.exists(scoop_path):
            with open(scoop_path, "r") as f:
                code = f.read()
            self._cache["measuring_scoop"] = self._parse_scad_template(
                template_id="measuring_scoop",
                name="Calibrated Kitchen & Coffee Measuring Scoop",
                filename="measuring_scoop.scad",
                code=code,
                description="Volume-calibrated measuring scoop (in ml/tablespoons) with ergonomic angled handle and pour spout.",
                category="Home & Decor",
                tags=["scoop", "measuring", "kitchen", "coffee", "baking", "volume"],
            )

        # 20. Pocket SD & MicroSD Card Case (OpenSCAD)
        sd_path = os.path.join(self.builtin_dir, "sd_card_case.scad")
        if os.path.exists(sd_path):
            with open(sd_path, "r") as f:
                code = f.read()
            self._cache["sd_card_case"] = self._parse_scad_template(
                template_id="sd_card_case",
                name="Pocket SD & MicroSD Memory Card Wallet",
                filename="sd_card_case.scad",
                code=code,
                description="Credit-card size organizer for camera SD and drone MicroSD cards with push-out notches and lanyard hole.",
                category="Gadgets & Accessories",
                tags=["sd", "microsd", "memory", "card", "wallet", "camera", "drone"],
            )

        # 21. Slotted Cable Duct & Wire Raceway (OpenSCAD)
        duct_path = os.path.join(self.builtin_dir, "wire_duct.scad")
        if os.path.exists(duct_path):
            with open(duct_path, "r") as f:
                code = f.read()
            self._cache["wire_duct"] = self._parse_scad_template(
                template_id="wire_duct",
                name="Slotted Cable Duct & Wire Raceway with Snap Lid",
                filename="wire_duct.scad",
                code=code,
                description="Desk and electronics cable management channel with cable breakout fingers and snap-fit cover.",
                category="Gadgets & Accessories",
                tags=[
                    "cable",
                    "wire",
                    "duct",
                    "raceway",
                    "management",
                    "desk",
                    "electronics",
                ],
            )

    def _load_user_templates(self):
        """Loads custom user-saved templates."""
        if not os.path.exists(self.user_dir):
            return

        for fname in sorted(os.listdir(self.user_dir)):
            fpath = os.path.join(self.user_dir, fname)
            if not os.path.isfile(fpath):
                continue

            tmpl_id = os.path.splitext(fname)[0]
            if tmpl_id in self._cache:
                continue

            try:
                with open(fpath, "r") as f:
                    code = f.read()

                if fname.endswith(".scad"):
                    meta = self._parse_scad_template(
                        template_id=tmpl_id,
                        name=tmpl_id.replace("_", " ").title(),
                        filename=fname,
                        code=code,
                        description="Custom user OpenSCAD parametric model.",
                        category="User Templates",
                        tags=["user", "custom"],
                    )
                    self._cache[tmpl_id] = meta
                elif fname.endswith(".py"):
                    meta = self._parse_python_template(
                        template_id=tmpl_id,
                        name=tmpl_id.replace("_", " ").title(),
                        filename=fname,
                        code=code,
                        description="Custom user build123d parametric model.",
                        category="User Templates",
                        tags=["user", "custom"],
                    )
                    self._cache[tmpl_id] = meta
            except Exception as e:
                print(f"[Paramacraft] Failed to parse user template {fname}: {e}")

    def _parse_scad_template(
        self,
        template_id: str,
        name: str,
        filename: str,
        code: str,
        description: str,
        category: str,
        tags: List[str],
    ) -> TemplateMetadata:
        """Parses OpenSCAD customizer annotations into TemplateMetadata."""
        schema = parse_scad(code, is_file=False)
        params = []

        for p_raw in schema.get("parameters", []):
            ptype_str = p_raw.get("type", "number")
            if ptype_str == "slider" or (
                ptype_str in ["number", "float", "int"]
                and p_raw.get("min_value") is not None
            ):
                ptype = ParameterType.SLIDER
            elif ptype_str in ["bool", "boolean"]:
                ptype = ParameterType.BOOLEAN
            elif ptype_str in ["choice", "select", "enum"]:
                ptype = ParameterType.CHOICE
            elif ptype_str in ["string", "str"]:
                ptype = ParameterType.STRING
            else:
                ptype = ParameterType.SLIDER

            params.append(
                ParameterDefinition(
                    name=p_raw.get("name"),
                    type=ptype,
                    default=p_raw.get("default"),
                    min_value=p_raw.get("min_value"),
                    max_value=p_raw.get("max_value"),
                    step=p_raw.get("step") or 1.0,
                    unit=p_raw.get("unit"),
                    description=p_raw.get("description", ""),
                    choices=p_raw.get("options") or p_raw.get("choices"),
                    section=p_raw.get("section", "General"),
                )
            )

        return TemplateMetadata(
            id=template_id,
            name=name,
            description=description,
            category=category,
            tags=tags,
            author="MakerLab / Paramacraft",
            engine=TemplateEngine.OPENSCAD,
            filename=filename,
            sections=schema.get("sections", ["General"]),
            parameters=params,
        )

    def _extract_python_parameters(self, code: str) -> List[ParameterDefinition]:
        """Extracts parameters from python `params.get('key', default)` lines."""
        params = []
        pattern = re.compile(r'params\.get\(\s*["\'](\w+)["\']\s*,\s*([^\)]+)\)')

        for match in pattern.finditer(code):
            pname = match.group(1)
            raw_val = match.group(2).strip()

            try:
                default_val = eval(raw_val)
            except Exception:
                default_val = raw_val.strip("\"'")

            if isinstance(default_val, bool):
                ptype = ParameterType.BOOLEAN
                pdef = ParameterDefinition(name=pname, type=ptype, default=default_val)
            elif isinstance(default_val, (int, float)):
                ptype = ParameterType.SLIDER
                pdef = ParameterDefinition(
                    name=pname,
                    type=ptype,
                    default=default_val,
                    min_value=max(1.0, float(default_val) * 0.2),
                    max_value=float(default_val) * 3.0,
                    step=1.0 if isinstance(default_val, int) else 0.5,
                )
            else:
                ptype = ParameterType.STRING
                pdef = ParameterDefinition(
                    name=pname, type=ptype, default=str(default_val)
                )

            params.append(pdef)
        return params

    def _parse_python_template(
        self,
        template_id: str,
        name: str,
        filename: str,
        code: str,
        description: str,
        category: str,
        tags: List[str],
    ) -> TemplateMetadata:
        """Parses a Python template to extract parameters and return TemplateMetadata."""
        params = self._extract_python_parameters(code)

        return TemplateMetadata(
            id=template_id,
            name=name,
            description=description,
            category=category,
            tags=tags,
            author="Paramacraft Studio",
            engine=TemplateEngine.BUILD123D,
            filename=filename,
            sections=["Parameters"],
            parameters=params,
        )
