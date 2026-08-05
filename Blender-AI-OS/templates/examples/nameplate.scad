// Nameplate — OpenSCAD Template
// A customizable desk nameplate with text, font size, and stand options.
// Compatible with MakerWorld Parametric Model Maker.

/* [Plate Dimensions] */
// Total width of the nameplate in mm
Plate_Width = 120; // [60:250]
// Total height of the nameplate in mm
Plate_Height = 30; // [15:80]
// Thickness of the plate in mm
Plate_Thickness = 3; // [2:0.5:6]
// Corner rounding radius in mm
Plate_Radius = 2; // [0:0.5:8]

/* [Text] */
// Your name or text to display
Display_Text = "YOUR NAME";
// Font size in mm
Text_Size = 14; // [6:40]
// Text style
Text_Style = "bold"; // [bold, regular, italic]
// Text extrusion height in mm (raised above plate)
Text_Height = 1.5; // [0.5:0.1:4]

/* [Stand] */
// Stand type
Stand_Type = "angled"; // [angled:Angled Stand, flat:Flat (no stand), easel:Easel Back]
// Stand angle in degrees (for angled type)
Stand_Angle = 70; // [45:5:85]
// Stand depth in mm
Stand_Depth = 40; // [20:80]

/* [Hidden] */
$fn = 32;

module plate() {
    if (Plate_Radius > 0) {
        hull() {
            for (x = [Plate_Radius, Plate_Width - Plate_Radius])
                for (y = [Plate_Radius, Plate_Height - Plate_Radius])
                    translate([x, y, 0])
                        cylinder(h = Plate_Thickness, r = Plate_Radius);
        }
    } else {
        cube([Plate_Width, Plate_Height, Plate_Thickness]);
    }
}

module display_text() {
    translate([Plate_Width / 2, Plate_Height / 2, Plate_Thickness])
        linear_extrude(Text_Height)
            text(Display_Text,
                 size = Text_Size,
                 halign = "center",
                 valign = "center");
}

module angled_stand() {
    translate([0, 0, 0])
    rotate([90 - Stand_Angle, 0, 0])
    translate([0, -Plate_Height, 0]) {
        plate();
        display_text();
    }

    // Base foot
    translate([0, -Stand_Depth * cos(90 - Stand_Angle), 0])
        cube([Plate_Width, Stand_Depth * cos(90 - Stand_Angle), Plate_Thickness]);
}

module easel_stand() {
    plate();
    display_text();

    // Easel back leg
    translate([Plate_Width / 2 - 5, -2, 0])
        rotate([-Stand_Angle, 0, 0])
            cube([10, Plate_Thickness, Plate_Height * 0.8]);
}

module flat_plate() {
    plate();
    display_text();
}

// Render based on stand type
if (Stand_Type == "angled") {
    angled_stand();
} else if (Stand_Type == "easel") {
    easel_stand();
} else {
    flat_plate();
}
