// Cable Organizer — OpenSCAD Template
// A customizable desk cable organizer with variable slot count and sizes.
// Compatible with MakerWorld Parametric Model Maker.

/* [Organizer Size] */
// Number of cable slots
Slot_Count = 4; // [1:1:10]
// Slot diameter in mm (for your thickest cable)
Slot_Diameter = 8; // [4:0.5:20]
// Spacing between slots in mm
Slot_Spacing = 14; // [8:30]
// Body height in mm
Body_Height = 20; // [10:50]
// Base width padding in mm (each side)
Side_Padding = 10; // [5:25]

/* [Mounting] */
// Mount type
Mount_Type = "weighted"; // [weighted:Weighted Base, screw:Screw Mount, adhesive:Adhesive Pad, clip:Desk Clip]
// Base thickness in mm
Base_Thickness = 5; // [3:0.5:10]

/* [Style] */
// Slot entry type
Slot_Entry = "top"; // [top:Top Entry, side:Side Entry]
// Round the body edges
Round_Edges = true;
// Edge radius in mm
Edge_Radius = 3; // [1:0.5:6]

/* [Hidden] */
$fn = 48;

total_width = 2 * Side_Padding + (Slot_Count - 1) * Slot_Spacing;
total_depth = Slot_Diameter + 2 * Side_Padding;

module base_body() {
    if (Round_Edges) {
        hull() {
            for (x = [Edge_Radius, total_width - Edge_Radius])
                for (y = [Edge_Radius, total_depth - Edge_Radius])
                    translate([x, y, 0])
                        cylinder(h = Body_Height + Base_Thickness, r = Edge_Radius);
        }
    } else {
        cube([total_width, total_depth, Body_Height + Base_Thickness]);
    }
}

module cable_slots() {
    for (i = [0 : Slot_Count - 1]) {
        x = Side_Padding + i * Slot_Spacing;
        y = total_depth / 2;

        // Main cable hole
        translate([x, y, Base_Thickness])
            cylinder(h = Body_Height + 1, d = Slot_Diameter);

        // Entry slot
        if (Slot_Entry == "top") {
            // Top entry slit
            translate([x - Slot_Diameter/4, y, Base_Thickness])
                cube([Slot_Diameter/2, total_depth, Body_Height + 1]);
        } else {
            // Side entry slit
            translate([x - Slot_Diameter/4, 0, Base_Thickness + Body_Height/2])
                cube([Slot_Diameter/2, total_depth, Body_Height]);
        }
    }
}

module screw_holes() {
    if (Mount_Type == "screw") {
        hole_inset = 8;
        for (x = [hole_inset, total_width - hole_inset])
            translate([x, total_depth / 2, -1])
                cylinder(h = Base_Thickness + 2, d = 4);
    }
}

module adhesive_recess() {
    if (Mount_Type == "adhesive") {
        translate([Side_Padding, Side_Padding, 0])
            cube([total_width - 2*Side_Padding,
                  total_depth - 2*Side_Padding,
                  1]);
    }
}

// Assemble
difference() {
    base_body();
    cable_slots();
    screw_holes();
    adhesive_recess();
}
