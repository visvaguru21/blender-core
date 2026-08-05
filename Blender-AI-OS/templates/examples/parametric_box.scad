// Parametric Box — OpenSCAD Template
// A customizable box with optional lid and label text.
// Compatible with MakerWorld Parametric Model Maker.

/* [Box Dimensions] */
// Width of the box in mm
Box_Width = 60; // [20:200]
// Depth of the box in mm
Box_Depth = 40; // [20:200]
// Height of the box in mm
Box_Height = 30; // [10:150]
// Wall thickness in mm
Wall_Thickness = 2; // [1:0.5:5]
// Corner radius in mm
Corner_Radius = 3; // [0:0.5:10]

/* [Lid] */
// Enable snap-fit lid
Enable_Lid = true;
// Lid height in mm
Lid_Height = 8; // [5:30]
// Lid clearance gap in mm
Lid_Clearance = 0.3; // [0.1:0.05:0.5]

/* [Label] */
// Text to engrave on the lid
Label_Text = "MAKER";
// Font size in mm
Label_Font_Size = 10; // [4:30]
// Engrave depth in mm
Label_Depth = 0.8; // [0.2:0.1:2]

/* [Hidden] */
$fn = 40;

module rounded_box(w, d, h, r) {
    hull() {
        for (x = [r, w-r])
            for (y = [r, d-r])
                translate([x, y, 0])
                    cylinder(h=h, r=r);
    }
}

module box_body() {
    difference() {
        rounded_box(Box_Width, Box_Depth, Box_Height, Corner_Radius);
        translate([Wall_Thickness, Wall_Thickness, Wall_Thickness])
            rounded_box(
                Box_Width - 2*Wall_Thickness,
                Box_Depth - 2*Wall_Thickness,
                Box_Height,
                max(Corner_Radius - Wall_Thickness, 0.5)
            );
    }
}

module lid() {
    inner_w = Box_Width - 2*Wall_Thickness - 2*Lid_Clearance;
    inner_d = Box_Depth - 2*Wall_Thickness - 2*Lid_Clearance;
    lip_h = 4;

    // Lid top
    translate([0, Box_Depth + 5, 0]) {
        difference() {
            rounded_box(Box_Width, Box_Depth, Wall_Thickness, Corner_Radius);
            // Label engrave
            if (Label_Text != "") {
                translate([Box_Width/2, Box_Depth/2, Wall_Thickness - Label_Depth])
                    linear_extrude(Label_Depth + 0.1)
                        text(Label_Text, size=Label_Font_Size,
                             halign="center", valign="center");
            }
        }
        // Inner lip
        translate([Wall_Thickness + Lid_Clearance,
                   Wall_Thickness + Lid_Clearance, Wall_Thickness])
            rounded_box(inner_w, inner_d, lip_h,
                        max(Corner_Radius - Wall_Thickness, 0.5));
    }
}

// Render
box_body();
if (Enable_Lid) lid();
